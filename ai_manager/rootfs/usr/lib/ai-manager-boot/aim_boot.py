"""The app's boot step: it prepares /data and hands over to AI Manager's own `app boot`.

It runs as root, once per container start, as the init-ai-manager oneshot. It looks first whether the system under Home
Assistant is open to the app: without that the app does not start. A new install then asks GitHub what the person's
token may do, and does not start with one that GitHub refuses or that lacks a right. AI Manager itself, the engine, is a
git checkout in /data/app/ai-manager that updates itself from GitHub. The image holds no copy of it, only the name of the
commit it was tested with. The boot clones the checkout at the first start, puts back what a power cut took from it,
keeps it from being older than the image or newer than the image can serve, and gives it what only root can: the folders
and their owners, the key that reads the engine's repository, the certificate of the LAN ports, and what the Supervisor
says about this app.

Every step is idempotent and a step that fails is logged and does not stop the next. Four things end in an exit code:
a system that is closed, because Protection mode is on, a new install with a GitHub token that does not do, a new
install that cannot fetch the engine, and a wrong command line.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import ipaddress
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import textwrap
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

AGENT = "agent"
SERVICE_HTTPS = "https://github.com/Vecchete/ai-manager-service.git"
# Port 443, which home networks let through.
SERVICE_SSH = "ssh://git@ssh.github.com:443/Vecchete/ai-manager-service.git"
BRANCH = "main"
# The AI Manager key: "aim_" and the 32 bytes of an ed25519 private key in base64url.
SERVICE_KEY = re.compile(r"aim_[A-Za-z0-9_-]{43}")
# What stands before those 32 bytes in a PKCS#8 file, which ssh reads as it is.
PKCS8_ED25519 = bytes.fromhex("302e020100300506032b657004220420")
# GitHub's published host keys: https://api.github.com/meta
GITHUB_HOST_KEYS = (
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl",
    "ecdsa-sha2-nistp256 AAAAE2VjZHNhLXNoYTItbmlzdHAyNTYAAAAIbmlzdHAyNTYAAABBBEmKSENjQEezOmxkZMy7opKgwFB9nkt5YRrYMjNuG5"
    "N87uRgg6CLrbo5wAdT/y6v0mKV0U2w0WZ2YB/++Tpockg=",
    "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQCj7ndNxQowgcQnjshcLrqPEiiphnt+VTTvDP6mHBL9j1aNUkY4Ue1gvwnGLVlOhGeYrnZaMgRK"
    "6+PKCUXaDbC7qtbW8gIkhL7aGCsOr/C56SJMy/BCZfxd1nWzAOxSDPgVsmerOBYfNqltV9/hWCqBywINIR+5dIg6JTJ72pcEpEjcYgXkE2YEFXV"
    "1JHnsKgbLWNlhScqb2UmyRkQyytRLtL+38TGxkxCflmO+5Z8CSSNY7GidjMIZ7Q4zMjA2n1nGrlTDkzwDCsw+wqFPGQA179cnfGWOWRVruj16z6"
    "XyvxvjJwbz0wQZ75XK5tKSb7FNyeIEs4TT4jk+S4dhPeAUC5y+bDYirYgM4GC7uEnztnZyaVWQ7B381AK4Qdrwt51ZqExKbQpTUNn+EjqoTwvqN"
    "j4kqx5QUCI0ThS/YkOxJCXmPUWZbhjpCg56i+2aB6CmK2JGhn57K5mj0MNdBXA4/WnwH6XoPWJzK5Nyu2zB3nAZp+S5hpQs+p1vN1/wsjk=",
)
# What git says when GitHub answered and said no. Anything else is the network's.
REFUSED_BY_GITHUB = ("Permission denied (publickey)", "Repository not found", "could not read Username",
                     "Authentication failed")
# What git says when it can't read a checkout for a reason that a new one would not change.
NOT_DAMAGED = ("dubious ownership", "ermission denied", "No space left")
# Lines git adds to every failure over ssh, which say nothing about this one.
GIT_ADDS = ("fatal: Could not read from remote repository.", "Please make sure you have the correct access rights",
            "and the repository exists.")
PATH = "/data/home/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# `app boot` connects my-house and clones the extra skills over the network. s6 has no timeout of its own here (Home
# Assistant's base images set S6_CMD_WAIT_FOR_SERVICES_MAXTIME=0), so this is the only guard: far longer than a cold
# start needs, short enough that a hung clone cannot keep the services waiting for ever.
APP_BOOT_TIMEOUT = 15 * 60
GIT_TIMEOUT = 300

# What AI Manager 0.4 and 0.3 kept in /data and the engine of 0.5 does not use, relative to /data. Never /data/home,
# /data/claude, /data/workspace, /data/options.json or /data/tls: they hold the agents' sign-ins and work.
OLD_PATHS = (
    "app/releases", "app/current", "app/previous", "app/state.json", "app/.current.tmp", "app/.previous.tmp",
    # 0.4's own clone of the service repository, which its update fetched into.
    "app/repo",
    "tools", "servers", "logs", "state",
    # 0.4's copy of the terminal's environment, the Supervisor token among it. Its .bashrc line is guarded.
    "home/.config/ai-manager/env.sh",
)
# Folders 0.3 made, taken away only when empty.
OLD_IF_EMPTY = ("sources", "agents")
OWNER_MARK = "app/.owner"
# The engine's watcher of an update (its src/scripts/lib/self-update.sh) with the libraries it reads, and the page it
# looks at.
WATCHER = ("log.sh", "ops-lock.sh", "self-update.sh")
PAGE = "http://127.0.0.1:8766"
# A host name as the engine's exposure module accepts one, after lowercasing.
HOST_NAME = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?")

# What a person reads when the app refuses to start: in the app's log, and in Home Assistant's notifications.
NOTICE_ID = "ai_manager_protection_mode"
NOTICE_TITLE = "AI Manager did not start"
REFUSAL = """\
------------------------------------------------------------------------
AI Manager does not start: Protection mode is on.

Its agents need the operating system under Home Assistant, and Home
Assistant keeps that closed while Protection mode is on for this app.
Only you can turn it off:

  1. In Home Assistant, open Settings > Apps > AI Manager.
  2. On the Info tab, under Controls, turn Protection mode off.
  3. Press Start.

What this gives the agents is in the Documentation tab, under "Root
access".
------------------------------------------------------------------------"""


def notice(slug: str) -> str:
    """The notification's text, in Markdown."""
    where = app_link(slug)
    return ("**Protection mode** is on, and AI Manager does not start with it: its agents need the operating system "
            "under Home Assistant. Only you can turn it off:\n\n"
            f"1. Open {where}.\n"
            "2. Under **Controls**, turn **Protection mode** off.\n"
            "3. Press **Start**.\n\n"
            "The **Documentation** tab there says what this gives the agents, under **Root access**.")


# What a person reads about the AI Manager key: in Home Assistant's notifications, and in the app's log. {configuration}
# and {info} are the app's tabs.
NO_SERVICE_NOTICE_ID = "ai_manager_service_key"
# The engine uses the same one, so that either says it once.
UPDATES_NOTICE_ID = "ai_manager_updates_key"
UPDATES_TITLE = "AI Manager can't update itself"
ABOUT_KEY = "https://github.com/Vecchete/ha-ai-manager/blob/main/ai_manager/DOCS.md#the-ai-manager-key"
ABOUT_WORDS = "About the key"
# Why a new install has no program and does not start.
NO_SERVICE = ("no key", "wrong shape", "refused", "not reached")
OPEN_CONFIGURATION = "Open the {configuration}."
PASTE = "Paste your key into **AI Manager key**, the whole line from aim_ on, and press **Save**."
PASTE_AGAIN = "Clear **AI Manager key**, copy your key again, the whole line, paste it and press **Save**."
START = "On the **Info** tab, press **Start**. The first start takes about ten minutes."
RESTART = "Press **Restart** when no agent is working. AI Manager then updates itself again."
STAYS = "AI Manager itself stays at this version: no fixes, nothing new."
GOES_ON = "Everything keeps working and your AI tools still update"
NEW_ONE = "If it still does not work, ask the person who sent it to you for a new one."
PERSONAL = "Keys are personal and can't be requested."
WITHOUT_ONE = f"{PERSONAL} Without one, uninstall the app."


def key_message(why: str, key: str = "") -> tuple[str, list[str], str, bool]:
    """What is wrong, the steps, a last sentence, and whether the text ends with the link about the key. *key* is what
    the field holds, of which only the number of characters is ever said."""
    if why == "no key":
        return ("The app downloads AI Manager with your **AI Manager key**, and there is none yet.",
                [OPEN_CONFIGURATION, PASTE, START], WITHOUT_ONE, True)
    if why == "wrong shape":
        differs = not key.startswith("aim_")
        this = (" This one starts differently: a GitHub token goes into the field below it." if differs else
                f" This one has {len(key)}." if len(key) != 47 else "")
        # Something else than a key in the field: there may be none yet.
        return ("What is in **AI Manager key** is not a whole key. A key is one line that starts with aim_ and has 47 "
                "characters." + this, [OPEN_CONFIGURATION, PASTE_AGAIN, START], PERSONAL if differs else "", differs)
    if why == "refused":
        return ("Your **AI Manager key** does not work. A character of it is wrong, or it is no longer valid.",
                [OPEN_CONFIGURATION, PASTE_AGAIN, START], NEW_ONE, True)
    if why == "not reached":
        return ("The first start downloads AI Manager from GitHub, and GitHub did not answer.",
                ["Check this machine's internet connection.", "On the {info}, press **Start**."], "", False)
    if why == "updates no key":
        return ("AI Manager now needs an **AI Manager key** to update itself, and this install has none. "
                f"{GOES_ON}, but {STAYS}",
                [OPEN_CONFIGURATION, "Paste your key into **AI Manager key** and press **Save**.", RESTART], PERSONAL,
                True)
    # One text for a key that never worked and for one that stopped working.
    return (f"The **AI Manager key** of this install does not work, so {STAYS} {GOES_ON}.",
            [OPEN_CONFIGURATION, "Clear **AI Manager key**, paste your key, the whole line, and press **Save**.",
             RESTART], NEW_ONE, True)


# What a person reads about the GitHub token, when a new install does not start with it.
GITHUB_NOTICE_ID = "ai_manager_github_rights"
ABOUT_TOKEN = "https://github.com/Vecchete/ha-ai-manager/blob/main/docs/step-by-step.md#make-the-github-token"
ABOUT_TOKEN_WORDS = "The token, step by step with pictures"
# GitHub's page for a new token, with the name, the rights and "No expiration" filled in.
NEW_TOKEN = ("https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key"
             "&default_expires_at=none")
TOKENS = "https://github.com/settings/tokens"
FINE_GRAINED_TOKENS = "https://github.com/settings/personal-access-tokens"
TOKEN_REFUSED = "GitHub does not accept your **GitHub token**. It is mistyped, has ended or was deleted."
TOKEN_IS_THE_KEY = ("What is in **GitHub token** is an AI Manager key. That one goes into **AI Manager key**, the field "
                    "above it.")
MAKE_ONE = (f"[this page of GitHub]({NEW_TOKEN}) has everything filled in. Press **Generate token** at its end and "
            "copy the token.")
SAME_TOKEN = "The token stays the same, so you don't have to paste it again."
# After steps on GitHub's pages, so with the way back.
START_THERE = "On the {info}, press **Start**. The first start takes about ten minutes."
# The two rights the first start needs, as a classic and as a fine-grained token call them, and what each is for.
RIGHT_NAMES = {"classic": {"repository": "repo", "ssh key": "admin:public_key"},
               "fine-grained": {"repository": "Administration", "ssh key": "Git SSH keys"}}
RIGHT_USES = {"repository": "to make your private repository my-house",
              "ssh key": "to put the agents' SSH key on your account"}
PROTECTION_OFF = "On the {info}, under **Controls**, turn **Protection mode** off."
# A Markdown link to a page of the web, which the log shows as its words with the address below them.
WEB_LINK = re.compile(r"\[([^\]]+)\]\((https://[^)]+)\)")


def token_message(why: str, missing: tuple[str, ...]) -> tuple[str, str, list[str], list[str]]:
    """What is wrong with the GitHub token, what AI Manager needs instead, what to do on GitHub's pages and what in the
    app's Configuration tab. *why* is "refused", "key in the field", or the kind of the token that lacks the rights
    *missing*."""
    if why == "refused":
        return (TOKEN_REFUSED, "a **GitHub token** that GitHub accepts",
                [f"Copy your token again, the whole line. If you no longer have it, make a new one: {MAKE_ONE}"],
                ["Clear **GitHub token** and paste the token."])
    if why == "key in the field":
        # For every such case, the two fields swapped too.
        return (TOKEN_IS_THE_KEY, "your **GitHub token** in its own field",
                [f"If you have no GitHub token yet, make one: {MAKE_ONE}"],
                ["Clear **AI Manager key** and **GitHub token**.", "Paste the key, the whole line from aim_ on, into "
                 "**AI Manager key**, and your GitHub token into **GitHub token**."])
    names = " and ".join(f"**{RIGHT_NAMES[why][right]}**" for right in missing)
    count, right, them = ("a right", "right", "it") if len(missing) == 1 else ("two rights", "rights", "them")
    opening = (f"Your **GitHub token** lacks {count}: {names}. AI Manager needs {them} "
               f"{' and '.join(RIGHT_USES[one] for one in missing)}.")
    if why == "classic":
        steps = [f"Open [your tokens on GitHub]({TOKENS}) and choose the one you gave to AI Manager.",
                 f"Tick {names} and press **Update token** at the end of the page. {SAME_TOKEN}"]
    else:
        steps = [f"Open [your fine-grained tokens on GitHub]({FINE_GRAINED_TOKENS}) and edit the one you gave to AI "
                 "Manager."]
        if "repository" in missing:
            keys = ", and under the account permissions **Git SSH keys** too" if "ssh key" in missing else ""
            steps += ["Under **Repository access**, choose **All repositories**.",
                      f"Set **Administration** and **Contents** to **Read and write**{keys}."]
        else:
            steps.append("Under the account permissions, set **Git SSH keys** to **Read and write**.")
        steps.append(f"Save it. {SAME_TOKEN}")
    return opening, f"the {right} {names} for your **GitHub token**", steps, []


def start_message(key: str | None, token: tuple[str, tuple[str, ...]] | None,
                  protected: bool) -> tuple[str, list[str], str, list[tuple[str, str]]]:
    """Why a new install does not start, all of it at once, so that it is not refused once for each: what is wrong, the
    steps, a last sentence and the links. *key* is what the field of the AI Manager key holds when that is no whole key,
    else None. *token* is what token_rights says, or None. *protected* is whether Protection mode is on."""
    opening, last = "", ""
    things: list[str] = []
    steps: list[str] = []
    fields: list[str] = []
    links: list[tuple[str, str]] = []
    if key is not None and not (token and token[0] == "key in the field"):  # those steps are about both fields
        things.append("your **AI Manager key**")
        fields.append("Clear **AI Manager key**, copy your key again, the whole line, and paste it." if key else
                      "Paste your key into **AI Manager key**, the whole line from aim_ on.")
        last = WITHOUT_ONE if not key else "" if key.startswith("aim_") else PERSONAL
        links.append((ABOUT_WORDS, ABOUT_KEY))
    if token:
        opening, thing, steps, in_the_tab = token_message(*token)
        things.append(thing)
        fields += in_the_tab
        links.append((ABOUT_TOKEN_WORDS, ABOUT_TOKEN))
    if protected:
        things.append("**Protection mode** off")
    if len(things) > 1:
        opening = (f"AI Manager needs {'two' if len(things) == 2 else 'three'} things before its first start: "
                   f"{', '.join(things[:-1])}, and {things[-1]}.")
    if fields:
        steps = [*steps, f"Open the {{configuration}}. {fields[0]}", *fields[1:]]
        steps[-1] += " Press **Save**."
    if protected:
        steps = [*steps, PROTECTION_OFF, "Press **Start**. The first start takes about ten minutes."]
    else:
        steps = [*steps, START if fields else START_THERE]
    return opening, steps, last, links


def start_notification(key: str | None, token: tuple[str, tuple[str, ...]] | None, protected: bool, slug: str) -> str:
    opening, steps, last, links = start_message(key, token, protected)
    return in_markdown(slug, opening, steps, last, " ".join(f"[{words}]({address})" for words, address in links))


def start_page(key: str | None, token: tuple[str, tuple[str, ...]] | None, protected: bool) -> str:
    opening, steps, last, links = start_message(key, token, protected)
    return in_the_log(opening, steps, last, [line for words, address in links for line in (f"{words}:", address)])


def key_notification(why: str, slug: str, key: str = "") -> str:
    """The notification's text, in Markdown."""
    opening, steps, last, how = key_message(why, key)
    return in_markdown(slug, opening, steps, last, f"[{ABOUT_WORDS}]({ABOUT_KEY})" if how else "")


def key_page(why: str, key: str = "") -> str:
    """The same words for the app's log, when the app does not start."""
    opening, steps, last, how = key_message(why, key)
    return in_the_log(opening, steps, last, [f"{ABOUT_WORDS}:", ABOUT_KEY] if how else [])


def in_markdown(slug: str, opening: str, steps: list[str], last: str, about: str) -> str:
    """A notification's text. Without the app's slug its tabs cannot be linked."""
    tabs = {name: f"[{words}](/config/app/{slug}/{page})" if slug else words for name, page, words in (
        ("configuration", "config", "Configuration tab of AI Manager"), ("info", "info", "Info tab of AI Manager"))}
    listed = [f"{number}. {step.format(**tabs)}" for number, step in enumerate(steps, 1)]
    end = " ".join(part for part in (last.format(**tabs), about) if part)
    return "\n".join([opening, "", *listed, *(["", end] if end else [])])


def in_the_log(opening: str, steps: list[str], last: str, about: list[str]) -> str:
    """The same as plain text. An address is never broken over two lines, so that it can be copied."""
    plain = {"configuration": "Configuration tab of AI Manager", "info": "Info tab of AI Manager"}
    def fill(text: str, **indent: str) -> str:
        return textwrap.fill(text.replace("**", ""), 72, break_on_hyphens=False, **indent)

    listed: list[str] = []
    for number, step in enumerate(steps, 1):
        listed.append(fill(WEB_LINK.sub(r"\1", step).format(**plain), initial_indent=f"  {number}. ",
                           subsequent_indent="     "))
        listed += [f"     {address}" for _words, address in WEB_LINK.findall(step)]
    end = [*([fill(last.format(**plain))] if last else []), *about]
    rule = "-" * 72
    return "\n".join([rule, NOTICE_TITLE, "", fill(opening), "", *listed,
                      *(["", *end] if end else []), rule])


def key_files(folder: Path, key: str) -> dict[str, tuple[str, int]]:
    """What the key folder holds for *key*: each file's text and mode."""
    pem = base64.b64encode(PKCS8_ED25519 + base64.urlsafe_b64decode(key.removeprefix("aim_") + "=")).decode("ascii")
    hosts = "".join(f"[ssh.github.com]:443 {host_key}\n" for host_key in GITHUB_HOST_KEYS)
    # git takes OpenSSH's options from a command by its name, so the file is called ssh.
    ssh = (f"#!/bin/sh\nexec ssh -F /dev/null -i {folder}/key -o IdentitiesOnly=yes -o IdentityAgent=none "
           "-o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 "
           f'-o StrictHostKeyChecking=yes -o UserKnownHostsFile={folder}/known_hosts "$@"\n')
    return {"key": (f"-----BEGIN PRIVATE KEY-----\n{pem}\n-----END PRIVATE KEY-----\n", 0o600),
            "known_hosts": (hosts, 0o644), "ssh": (ssh, 0o755)}


def write_key_folder(folder: Path, key: str) -> bool:
    """Write the folder through which git reads the engine's repository with *key*. It is missing while *key* is empty,
    and empty while *key* is no key: the engine tells the two apart by that. Only what differs is written. The result says
    whether the folder is there."""
    if not key:
        if folder.is_dir():
            shutil.rmtree(folder)
        return False
    folder.mkdir(parents=True, exist_ok=True)
    if folder.stat().st_mode & 0o777 != 0o700:
        folder.chmod(0o700)
    if not SERVICE_KEY.fullmatch(key):
        for name in ("key", "known_hosts", "ssh"):
            (folder / name).unlink(missing_ok=True)
        return True
    for name, (text, mode) in key_files(folder, key).items():
        path = folder / name
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            path.touch(mode=0o600)
            path.write_text(text, encoding="utf-8")
        if path.stat().st_mode & 0o777 != mode:
            path.chmod(mode)
    return True


def git_line(said: str) -> str:
    """The line of git's complaint that says what is wrong."""
    lines = [line.strip() for line in said.splitlines() if line.strip()]
    return ([line for line in lines if line not in GIT_ADDS] or lines or ["git said nothing"])[-1]


def app_link(slug: str) -> str:
    """The app's page in Markdown. Without the app's slug it cannot be linked."""
    return f"[AI Manager in Settings, Apps](/config/app/{slug}/info)" if slug else "**Settings > Apps > AI Manager**"


def say(message: str) -> None:
    print(f"[ai-manager boot] {message}", flush=True)


def show(page: str) -> None:
    """A text of several lines that a person has to read, without the prefix."""
    print(page, flush=True)


@dataclass
class Boot:
    """Everything the boot reads and writes sits under these paths, so a test runs it in a temporary folder."""

    data: Path = Path("/data")
    service_commit: Path = Path("/usr/lib/ai-manager/service.commit")
    service_https: str = SERVICE_HTTPS
    service_ssh: str = SERVICE_SSH
    # Where a new install asks what the person's GitHub token may do.
    github_api: str = "https://api.github.com"
    # A new install that cannot reach GitHub tries again: how often, and for how long.
    retry_every: float = 10
    retry_for: float = 120
    # What this start's fetch of the image's commit came to: "fetched", "refused", or nothing.
    image_fetch: str = ""
    container_file: Path = Path("/etc/ai-manager/container.json")
    skel: Path = Path("/etc/skel")
    supervisor_url: str = "http://supervisor"
    # The Supervisor mounts Docker's socket here only while a person has turned Protection mode off.
    docker_socket: Path = Path("/run/docker.sock")
    # Home Assistant may still be starting when the app is refused: how often it is told again, and for how long.
    notice_every: float = 10
    notice_for: float = 600
    # Run as root with the agent user present: owners are changed and the engine runs as it. Off in tests.
    agent_ids: tuple[int, int] | None = None
    log: Callable[[str], None] = field(default=say)
    show: Callable[[str], None] = field(default=show)
    problems: list[str] = field(default_factory=list)

    # paths ---------------------------------------------------------------------------------------------------

    @property
    def home(self) -> Path:
        return self.data / "home"

    @property
    def claude(self) -> Path:
        return self.data / "claude"

    @property
    def workspace(self) -> Path:
        return self.data / "workspace"

    @property
    def app(self) -> Path:
        return self.data / "app"

    @property
    def checkout(self) -> Path:
        return self.app / "ai-manager"

    @property
    def key_folder(self) -> Path:
        return self.app / "service-key"

    @property
    def engine_state(self) -> Path:
        """Where the engine keeps its records, those of its updates among them."""
        return self.home / ".local" / "share" / "ai-manager" / "state"

    @property
    def genieacs(self) -> Path:
        """GenieACS's data, which the engine runs as the agent user and keeps here as the old add-on did."""
        return self.data / "genieacs"

    # helpers -------------------------------------------------------------------------------------------------

    def step(self, name: str, work: Callable[[], Any]) -> Any:
        try:
            return work()
        except Exception as err:  # noqa: BLE001 - a step that fails must not stop the others
            self.problems.append(f"{name}: {err.__class__.__name__}: {err}")
            self.log(f"{name} failed: {err.__class__.__name__}: {err}")
            return None

    def as_agent(self) -> list[str]:
        return ["runuser", "-u", AGENT, "--"] if self.agent_ids else []

    def env(self) -> dict[str, str]:
        """The environment the engine's commands run in: no Supervisor token, nothing of the container's."""
        zone = os.environ.get("TZ", "")
        return {"HOME": str(self.home), "USER": AGENT, "LOGNAME": AGENT, "SHELL": "/bin/bash", "PATH": PATH,
                "LANG": "C.UTF-8", "GIT_TERMINAL_PROMPT": "0", **({"TZ": zone} if zone else {})}

    def git(self, *args: str, cwd: Path | None = None, check: bool = False, timeout: int = GIT_TIMEOUT
            ) -> subprocess.CompletedProcess[str]:
        command = [*self.as_agent(), "git", *(["-C", str(cwd)] if cwd else []), *args]
        env = self.env() if self.agent_ids else {**os.environ, "HOME": str(self.home), "GIT_TERMINAL_PROMPT": "0"}
        # Never a repository around the checkout, when git doesn't take the damaged one for one.
        env["GIT_CEILING_DIRECTORIES"] = str(self.app)
        return subprocess.run(command, capture_output=True, text=True, env=env, timeout=timeout, check=check)

    def chown(self, path: Path, recursive: bool = False) -> None:
        if not self.agent_ids:
            return
        uid, gid = self.agent_ids
        try:
            if not path.is_symlink() and not path.exists():
                return
            os.lchown(path, uid, gid)
            if recursive and path.is_dir() and not path.is_symlink():
                for base, dirs, files in os.walk(path):
                    for name in dirs + files:
                        os.lchown(os.path.join(base, name), uid, gid)
        except OSError as err:
            self.log(f"could not change the owner of {path}: {err.strerror or err}")

    def owned(self, path: Path) -> bool:
        return not self.agent_ids or path.stat().st_uid == self.agent_ids[0]

    # the person's GitHub token -------------------------------------------------------------------------------

    def new_install(self) -> bool:
        """Whether no AI Manager ran here before. A checkout that is damaged does not say so, it is fetched again: the
        engine's record of the token does, and from then on the option holds a sentence instead of the token."""
        return not (self.engine_state / "app" / "github.json").exists() and not self.usable_checkout()

    def ask_github(self, path: str, token: str, body: bytes | None = None) -> tuple[int, Any, bytes]:
        """The status, the headers and the text of GitHub's answer. No answer at all is an exception."""
        request = urllib.request.Request(self.github_api + path, data=body, headers={
            "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
            "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "ai-manager"})
        try:
            with urllib.request.urlopen(request, timeout=15) as answer:
                return answer.status, answer.headers, answer.read()
        except urllib.error.HTTPError as err:
            with err:
                return err.code, err.headers, err.read()

    def token_rights(self, token: str) -> tuple[str, tuple[str, ...]] | None:
        """What GitHub says is wrong with *token*, as token_message takes it, or None."""
        status, headers, account = self.ask_github("/user", token)
        if status == 401:
            return "refused", ()
        if status != 200:
            return None
        scopes = headers.get("X-OAuth-Scopes")
        if scopes is not None:  # a classic token says its rights
            held = {scope.strip() for scope in scopes.split(",")}
            kind = "classic"
            missing = [right for right, enough in (("repository", {"repo"}),
                                                   ("ssh key", {"admin:public_key", "write:public_key"}))
                       if not held & enough]
        else:
            # A fine-grained token does not. GitHub refuses an empty body either way, so nothing is made: it looks at
            # the right first.
            kind = "fine-grained"
            missing = [right for right, path in (("repository", "/user/repos"), ("ssh key", "/user/keys"))
                       if self.lacks(self.ask_github(path, token, b"{}"))]
            # Somebody who installs again has the repository already, and nothing has to be made.
            if "repository" in missing and self.reaches_my_house(account, token):
                missing.remove("repository")
        return (kind, tuple(missing)) if missing else None

    @staticmethod
    def lacks(answer: tuple[int, Any, bytes]) -> bool:
        """Whether an answer says that the right is missing, in the words GitHub documents for it. It says 403 for too
        many requests too."""
        status, _headers, text = answer
        return status == 403 and b"resource not accessible" in text.lower()

    def reaches_my_house(self, account: bytes, token: str) -> bool:
        """Whether *token* reaches the repository my-house of its account, which *account* describes."""
        try:
            login = str(json.loads(account)["login"])
        except (ValueError, KeyError, TypeError):
            return False
        return self.ask_github(f"/repos/{urllib.parse.quote(login)}/my-house", token)[0] == 200

    def check_token(self, wait: bool = True) -> tuple[str, tuple[str, ...]] | None:
        """Why a new install must not start with the GitHub token of the options, or None. Nothing of the token is
        ever logged. *wait* asks again for a while when GitHub does not answer."""
        token = str(self.options().get("github_token") or "").strip()
        if not token:
            return None
        if token.startswith("aim_"):
            return "key in the field", ()
        # Nothing else can be a token, and the error about such a header would repeat it.
        if not re.fullmatch(r"[!-~]+", token):
            return "refused", ()
        end = time.monotonic() + (self.retry_for if wait else 0)
        while True:
            try:
                return self.token_rights(token)
            except (OSError, http.client.HTTPException):
                if time.monotonic() >= end:
                    return None  # the clone says that GitHub was not reached
            time.sleep(self.retry_every)

    # the /data layout ----------------------------------------------------------------------------------------

    def layout(self) -> None:
        for folder in (self.home, self.claude, self.workspace, self.app, self.genieacs):
            folder.mkdir(parents=True, exist_ok=True)
            if not self.owned(folder):
                self.chown(folder)
        self.claude_link()
        # Once per owner: what 0.4 made as root. Afterwards only the top folders are looked at, never the trees.
        mark = self.data / OWNER_MARK
        wanted = str(self.agent_ids[0]) if self.agent_ids else ""
        if wanted and (not mark.is_file() or mark.read_text(encoding="utf-8").strip() != wanted):
            self.log("giving the agent user its folders, once")
            for folder in (self.home, self.claude, self.workspace, self.checkout):
                self.chown(folder, recursive=True)
            mark.write_text(wanted + "\n", encoding="utf-8")
            self.chown(mark)

    def claude_link(self) -> None:
        """~/.claude is a link to /data/claude. 0.4 kept Claude Code's home as a real folder there: what it holds
        moves across, and what could not is set aside next to it."""
        link = self.home / ".claude"
        if link.is_symlink():
            if os.readlink(link) == str(self.claude):
                return
            link.unlink()
        elif link.exists():
            for entry in sorted(link.iterdir()):
                target = self.claude / entry.name
                if not target.exists() and not target.is_symlink():
                    entry.rename(target)
            if any(link.iterdir()):
                # Never deleted: a name of its own each time, so a second set-aside cannot meet the first.
                aside = self.home / ".claude.from-0.4"
                if aside.exists() or aside.is_symlink():
                    aside = self.home / f".claude.from-0.4.{time.strftime('%Y%m%d-%H%M%S')}"
                link.rename(aside)
                self.log(f"what {link} held and /data/claude already had is in {aside}")
            else:
                link.rmdir()
        link.symlink_to(self.claude)
        self.chown(link)

    def forget_old(self) -> list[str]:
        gone: list[str] = []
        for rel in OLD_PATHS:
            path = self.data / rel
            try:
                if path.is_symlink() or path.is_file():
                    path.unlink()
                elif path.is_dir():
                    shutil.rmtree(path)
                else:
                    continue
                gone.append(rel)
            except OSError as err:
                self.log(f"could not remove {path}: {err.strerror or err}")
        for rel in OLD_IF_EMPTY:
            try:
                (self.data / rel).rmdir()
                gone.append(rel)
            except OSError:
                pass
        if gone:
            self.log("removed what 0.4 left and 0.5 does not use: " + ", ".join(gone))
        return gone

    # the engine's checkout -----------------------------------------------------------------------------------

    def image(self) -> dict[str, Any]:
        try:
            data = json.loads(self.container_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        contract = data.get("contract")
        fronted: dict[str, int] = {}
        listed = data.get("fronted")
        for port, loopback in (listed.items() if isinstance(listed, dict) else ()):
            if (isinstance(port, str) and port.isascii() and port.isdigit()
                    and isinstance(loopback, int) and not isinstance(loopback, bool) and 1 <= loopback <= 65535):
                fronted[port] = loopback
        return {"version": str(data.get("version") or ""),
                "contract": contract if isinstance(contract, int) and not isinstance(contract, bool) else 0,
                "fronted": fronted}

    def image_commit(self) -> str:
        """The engine's commit the image was tested with, or an empty string."""
        try:
            text = self.service_commit.read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            return ""
        return text if re.fullmatch(r"[0-9a-f]{40}", text) else ""

    def key_text(self) -> str:
        """The option without white space, inside it too: a mail program breaks long lines."""
        return "".join(str(self.options().get("ai_manager_key") or "").split())

    def service_key(self) -> None:
        """Write or remove the key folder, as the option says, for the agent user."""
        if write_key_folder(self.key_folder, self.key_text()):
            for path in (self.key_folder, *self.key_folder.iterdir()):
                if not self.owned(path):
                    self.chown(path)

    def source(self) -> tuple[str, list[str]]:
        """Where the engine's commits come from, and what git needs to get them."""
        ssh = self.key_folder / "ssh"
        if ssh.is_file():
            return self.service_ssh, ["-c", f"core.sshCommand={ssh}"]
        # Else git asks the person's credential helper, which hands out their GitHub token. The empty value makes git
        # forget every helper: only the AI Manager key opens the engine.
        return self.service_https, ["-c", "credential.helper="]

    def reach(self, *args: str, cwd: Path | None = None) -> str | None:
        """A git command that talks to GitHub: None when it worked, else what git said."""
        try:
            done = self.git(*args, cwd=cwd)
        except subprocess.TimeoutExpired:
            return f"git did not finish in {GIT_TIMEOUT} seconds"
        return None if done.returncode == 0 else done.stderr

    def clone(self, staging: Path) -> str:
        """Clone the engine into *staging*. Returns why it could not, a key of NO_SERVICE, or an empty string."""
        key = self.key_text()
        if key and not SERVICE_KEY.fullmatch(key):
            return "wrong shape"
        url, config = self.source()
        end = time.monotonic() + self.retry_for
        while True:
            if staging.exists():
                shutil.rmtree(staging)
            # --config of a clone stays in the clone, so later fetches use the key too.
            said = self.reach("clone", "--quiet", "--no-checkout", "--branch", BRANCH, *config, url, str(staging))
            if said is None:
                return ""
            refused = any(words in said for words in REFUSED_BY_GITHUB)
            if refused or time.monotonic() >= end:
                self.log(f"git: {git_line(said)}")
                return ("refused" if key else "no key") if refused else "not reached"
            time.sleep(self.retry_every)

    def seed(self, commit: str) -> str:
        """Clone the engine into the checkout, as the agent user, through a folder that only a whole clone replaces.
        The checkout starts at the image's *commit*, else at the tested branch, else at main."""
        staging = self.app / ".ai-manager.new"
        why = self.clone(staging)
        if why:
            return why
        start = next((rev for rev in (commit, "origin/stable")
                      if rev and self.git("cat-file", "-e", f"{rev}^{{commit}}", cwd=staging).returncode == 0),
                     f"origin/{BRANCH}")
        self.git("reset", "--quiet", "--hard", start, cwd=staging, check=True)
        if self.checkout.exists() or self.checkout.is_symlink():
            aside = self.app / f"ai-manager.broken-{time.strftime('%Y%m%d-%H%M%S')}"
            self.checkout.rename(aside)
            self.log(f"the checkout was not usable, kept as {aside}")
        staging.rename(self.checkout)
        self.chown(self.checkout, recursive=True)
        head = self.git("rev-parse", "HEAD", cwd=self.checkout).stdout.strip()
        self.log(f"fetched AI Manager from GitHub, at {head[:12]}")
        return "seeded"

    def has_commit(self, commit: str) -> bool:
        return self.git("cat-file", "-e", f"{commit}^{{commit}}", cwd=self.checkout).returncode == 0

    def fetch_commit(self, commit: str) -> bool:
        """Get the image's *commit* into a checkout that does not have it. A reference of its own keeps it off main."""
        url, config = self.source()
        said = self.reach(*config, "fetch", "--quiet", url, f"+refs/heads/{BRANCH}:refs/aim-image/{BRANCH}",
                          cwd=self.checkout)
        if said is None and self.has_commit(commit):
            self.image_fetch = "fetched"
            return True
        if said is not None and any(words in said for words in REFUSED_BY_GITHUB):
            self.image_fetch = "refused"
        why = f"{BRANCH} does not have it" if said is None else git_line(said)
        self.log(f"the image's {commit[:12]} could not be fetched, the checkout stays as it is: {why}")
        return False

    def checkout_contract(self) -> int | None:
        try:
            text = (self.checkout / "container-contract").read_text(encoding="utf-8").strip()
        except OSError:
            return None
        return int(text) if text.isdigit() else None

    def usable_checkout(self) -> bool:
        """Whether git can work with the checkout: it reads its commit, the folders of it and the index."""
        if not (self.checkout / ".git").exists():
            return False
        for command in (("status", "--porcelain"), ("rev-parse", "--verify", "HEAD^{commit}")):
            done = self.git(*command, cwd=self.checkout)
            if done.returncode:
                return any(words in done.stderr for words in NOT_DAMAGED)
        return True

    def index_whole(self) -> bool:
        """Whether the checkout's index ends with its own checksum, or with none. git does not look, and reads names that
        are nowhere from an index that was cut."""
        try:
            data = (self.checkout / ".git" / "index").read_bytes()
        except OSError:
            return False
        return len(data) > 20 and data[-20:] in (hashlib.sha1(data[:-20]).digest(), bytes(20))

    def lost_files(self) -> list[str]:
        """The checkout's files that are gone or have no byte, although git knows a content of them."""
        listed = self.git("ls-files", "-z", "--modified", cwd=self.checkout).stdout.split("\0")
        return [name for name in dict.fromkeys(listed) if name and not (self.checkout / name).is_symlink()
                and not ((self.checkout / name).exists() and (self.checkout / name).stat().st_size)]

    def mend_checkout(self) -> None:
        """Put back what a power cut took from the checkout, from its own history and without the network. Linux writes
        the last half a minute to the disk late, so the files an update had just written are left without a byte, the
        command that starts the engine among them. The engine can't repair itself then: this runs before it. A file
        with another content is somebody's change and stays."""
        if not (self.checkout / ".git").is_dir() or (self.checkout / ".developer").exists():
            return
        if not self.index_whole() or not self.usable_checkout():
            # Made again from the history there is, the files stay as they are. Where the history is what is damaged,
            # the index goes back: it still knows which files are whole.
            index = self.checkout / ".git" / "index"
            aside = index.with_name("index.damaged")
            if index.exists():
                index.replace(aside)
            if self.git("reset", "--quiet", cwd=self.checkout).returncode == 0:
                aside.unlink(missing_ok=True)
            elif aside.exists():
                aside.replace(index)
        lost = self.lost_files()
        if lost and self.git("checkout", "--quiet", "--", *lost, cwd=self.checkout).returncode == 0:
            self.log(f"{len(lost)} files of AI Manager had no content any more, as a power cut leaves them. They are back")

    def whole_files(self) -> bool:
        """Whether the engine can start from the files there are, whatever its history looks like."""
        command = self.checkout / "ai-manager"
        return command.is_file() and command.stat().st_size > 0 and not self.lost_files()

    def prepare_checkout(self) -> str:
        """Seed, fast-forward or reset the checkout. Returns what happened, for the tests and the log, or a key of
        NO_SERVICE when there is no checkout and none could be made."""
        commit = self.image_commit()
        self.step("the files of the checkout", self.mend_checkout)
        if not self.usable_checkout():
            done = self.seed(commit)
            if done in NO_SERVICE and self.whole_files():
                # After a power cut the router is often not back yet. The next start asks for a new history again.
                self.log("git can't read the history of the checkout. AI Manager starts with the files it has")
                return "left"
            return done
        if not commit:
            return "current"  # an image built by hand names no commit
        if not self.has_commit(commit) and not self.fetch_commit(commit):
            return "not fetched"
        wanted = self.image()["contract"]
        needs = self.checkout_contract()
        if needs is not None and needs > wanted:
            return self.reset_to(commit, f"it needs contract {needs} and this image offers {wanted}")
        head = self.git("rev-parse", "HEAD", cwd=self.checkout).stdout.strip()
        if head == commit or self.git("merge-base", "--is-ancestor", commit, "HEAD", cwd=self.checkout).returncode == 0:
            return "current"  # the checkout already has the image's commit, and is at it or ahead
        branch = self.git("symbolic-ref", "--short", "-q", "HEAD", cwd=self.checkout).stdout.strip()
        dirty = self.git("status", "--porcelain", "--untracked-files=no", cwd=self.checkout).stdout.strip()
        behind = self.git("merge-base", "--is-ancestor", "HEAD", commit, cwd=self.checkout).returncode == 0
        if branch == BRANCH and not dirty and behind:
            if self.taken_back(commit):
                self.log(f"the image's {commit[:12]} did not work here before, the checkout stays at {head[:12]}")
                return "taken back before"
            watched = self.step("the watcher of the update", self.keep_watcher)
            self.git("merge", "--quiet", "--ff-only", commit, cwd=self.checkout, check=True)
            if watched:
                self.step("the trial of the update", lambda: self.put_on_trial(head, commit))
            self.log(f"the checkout moved forward to the image's {commit[:12]}")
            return "fast-forwarded"
        self.log(f"the checkout is not behind the image's commit in a way it can follow ({'unsaved changes' if dirty else 'its own history'}), left as it is")
        return "left"

    def taken_back(self, commit: str) -> bool:
        """Whether the engine went back from *commit* once, because it did not work here."""
        try:
            return commit in (self.engine_state / "update-bad").read_text(encoding="utf-8").split()
        except OSError:
            return False

    def keep_watcher(self) -> bool:
        """Copy the engine's watcher as it is before the image moves the checkout, as the engine does before its own
        updates. The service's run script starts the copy, which judges the move and takes it back when the engine does
        not work after it. False for an engine from before the watcher."""
        library, watch = self.checkout / "src" / "scripts" / "lib", self.engine_state / "update-watch"
        if not self.engine_state.is_dir() or not all((library / name).is_file() for name in WATCHER):
            return False
        if '= "watch"' not in (library / "self-update.sh").read_text(encoding="utf-8"):
            return False
        if not (self.engine_state / "update-trial").is_file():
            # With an earlier move still on trial, its copy is the one that worked.
            watch.mkdir(exist_ok=True)
            for name in WATCHER:
                shutil.copyfile(library / name, watch / name)
            self.chown(watch, recursive=True)
        return True

    def put_on_trial(self, head: str, commit: str) -> None:
        """Record the move for the watcher: from where, to where, and that the supervisor and the page have to run. The
        way back leads to the last commit that worked, also over an earlier move that was never judged."""
        trial = self.engine_state / "update-trial"
        earlier = trial.read_text(encoding="utf-8").split() if trial.is_file() else []
        trial.write_text(f"{earlier[0] if earlier else head} {commit} 1 {PAGE}\n", encoding="utf-8")
        self.chown(trial)

    def reset_to(self, commit: str, why: str) -> str:
        """Keep the checkout's state on a branch, and put main back on the image's commit."""
        stamp = time.strftime("%Y%m%d-%H%M%S")
        saved = f"saved/{stamp}"
        env = ["-c", "user.name=AI Manager", "-c", "user.email=ai-manager@localhost"]
        if self.git("status", "--porcelain", cwd=self.checkout).stdout.strip():
            self.git(*env, "stash", "push", "--include-untracked", "--quiet", "-m", f"before the reset of {stamp}",
                     cwd=self.checkout)
        self.git("branch", saved, "HEAD", cwd=self.checkout, check=True)
        self.git("checkout", "--quiet", "--force", "-B", BRANCH, commit, cwd=self.checkout, check=True)
        self.log(f"the checkout was reset to the image's {commit[:12]}: {why}. What it held is on the branch {saved}")
        return "reset"

    # the LAN port's certificate and the shell's files ---------------------------------------------------------

    @staticmethod
    def tls_names(host_name: str = "", address: str = "") -> list[str]:
        """The subject alternative names of the certificate, in order and without duplicates: the host's own name
        and its .local, the names Home Assistant answers to, the loopback, and the host's IPv4 address."""
        names: list[str] = []
        name = host_name.strip().lower()
        if HOST_NAME.fullmatch(name):
            names += [f"DNS:{name}", f"DNS:{name}.local"]
        names += ["DNS:homeassistant", "DNS:homeassistant.local", "DNS:localhost", "IP:127.0.0.1"]
        try:
            names.append(f"IP:{ipaddress.IPv4Address(address.strip())}")
        except ValueError:
            pass
        return list(dict.fromkeys(names))

    def tls(self, host_name: str = "", address: str = "") -> None:
        """Make the certificate of the LAN ports once, naming the host as the Supervisor says it. A certificate whose
        names are the wanted ones stays, and so does any certificate when the Supervisor said neither a name nor an
        address, since the names would then be the fixed ones and the certificate may hold better ones."""
        folder = self.data / "tls"
        cert, key, names_file = folder / "cert.pem", folder / "key.pem", folder / "names"
        names = self.tls_names(host_name, address)
        exists = cert.is_file() and cert.stat().st_size and key.is_file() and key.stat().st_size
        if exists:
            if not host_name.strip() and not address.strip():
                return
            try:
                if names_file.read_text(encoding="utf-8").split() == names:
                    return
            except OSError:
                pass
        folder.mkdir(parents=True, exist_ok=True)
        folder.chmod(0o700)
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
             "-days", "3650", "-subj", "/CN=AI Manager", "-addext", "subjectAltName=" + ",".join(names),
             "-keyout", str(key), "-out", str(cert)], capture_output=True, timeout=60, check=True)
        key.chmod(0o600)
        names_file.write_text("\n".join(names) + "\n", encoding="utf-8")
        names_file.chmod(0o600)
        self.log("made the certificate of the LAN ports for " + ", ".join(n.split(":", 1)[1] for n in names))

    def bashrc(self) -> None:
        """Debian's coloured prompt for the agent's shells. A .bashrc without it gets Debian's file in front, so the
        lines the engine added stay where they are, after it."""
        for name in (".profile", ".bashrc"):
            source, target = self.skel / name, self.home / name
            if not source.is_file():
                continue
            if name == ".profile":
                if not target.exists():
                    shutil.copyfile(source, target)
                    self.chown(target)
                continue
            current = target.read_text(encoding="utf-8") if target.is_file() else ""
            if "color_prompt" in current:
                continue
            mode = target.stat().st_mode & 0o777 if target.is_file() else 0o644
            target.write_text(source.read_text(encoding="utf-8") + ("\n" + current if current else ""),
                              encoding="utf-8")
            target.chmod(mode)
            self.chown(target)
            self.log("put Debian's coloured prompt in .bashrc")

    # what the Supervisor says --------------------------------------------------------------------------------

    def supervisor(self, path: str, token: str, post: dict[str, Any] | None = None) -> dict[str, Any]:
        """The data of the Supervisor's answer. It reads, or with *post* sends that."""
        request = urllib.request.Request(
            self.supervisor_url + path, data=None if post is None else json.dumps(post).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=15) as answer:
            body = json.loads(answer.read() or b"{}")
        data = body.get("data") if isinstance(body, dict) else None
        return data if isinstance(data, dict) else {}

    def app_info(self, token: str) -> tuple[dict[str, Any], str, str]:
        """The app's published ports and slug, the host's LAN address and the host's name, from the Supervisor."""
        info: dict[str, Any] = {}
        address = ""
        if not token:
            self.problems.append("the Supervisor token is missing")
            return info, address, ""
        info = self.step("the app's ports", lambda: self.supervisor("/addons/self/info", token)) or {}
        net = self.step("the host's address", lambda: self.supervisor("/network/info", token)) or {}
        interfaces = [i for i in net.get("interfaces") or [] if isinstance(i, dict)]
        for entry in sorted(interfaces, key=lambda i: not i.get("primary")):
            ipv4 = entry.get("ipv4") or {}
            found = next((a.split("/")[0] for a in ipv4.get("address") or [] if isinstance(a, str)), "")
            if found:
                address = found
                break
        host = self.step("the host's name", lambda: self.supervisor("/host/info", token)) or {}
        return info, address, str(host.get("hostname") or "").strip()

    def forget_old_options(self, info: dict[str, Any], token: str) -> list[str]:
        """Take saved options that this version does not have any more out of the app's configuration. The Supervisor
        keeps them, and writes a warning into its log each time somebody looks at the app."""
        saved, schema = info.get("options"), info.get("schema")
        if not isinstance(saved, dict) or not isinstance(schema, list) or not schema:
            return []
        known = {entry.get("name") for entry in schema if isinstance(entry, dict)}
        old = sorted(set(saved) - known)
        if not old:
            return []
        # The call replaces every option, the GitHub token too. So it is made only with values that are the real ones: as
        # in options.json, or a reference to Home Assistant's secrets.yaml, which options.json holds resolved.
        stay, real = {k: v for k, v in saved.items() if k in known}, self.options()
        if any(v != real.get(k) and not str(v).startswith("!secret ") for k, v in stay.items()):
            return []
        self.supervisor("/addons/self/options", token, {"options": stay})
        self.log("took out options that this version does not have: " + ", ".join(old))
        return old

    def options(self) -> dict[str, Any]:
        try:
            data = json.loads((self.data / "options.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def handover(self, options: dict[str, Any], token: str,
                 supervisor: tuple[dict[str, Any], str, str] | None = None) -> dict[str, Any]:
        """The payload of `app boot`. *supervisor* is what app_info already returned, so it is asked once."""
        info, address, hostname = supervisor if supervisor is not None else self.app_info(token)
        network = info.get("network") if isinstance(info.get("network"), dict) else {}
        exposed = {k: (v if isinstance(v, int) and not isinstance(v, bool) else None) for k, v in network.items()}
        image = self.image()
        return {
            "github_token": str(options.get("github_token") or ""),
            "supervisor_token": token,
            "log_level": str(options.get("log_level") or "info"),
            "exposed_ports": exposed,
            "fronted_ports": image["fronted"],
            "host_ip": address,
            "host_name": hostname,
            "app": {"version": image["version"], "contract": image["contract"],
                    "slug": str(info.get("slug") or "local_ai_manager")},
        }

    def app_boot(self, payload: dict[str, Any]) -> int:
        command = self.checkout / "ai-manager"
        if not command.is_file():
            self.log(f"{command} is missing: the engine cannot start until the checkout is seeded")
            return 1
        try:
            done = subprocess.run([*self.as_agent(), str(command), "app", "boot"], input=json.dumps(payload),
                                  text=True, env=self.env() if self.agent_ids else None, timeout=APP_BOOT_TIMEOUT,
                                  check=False)
        except subprocess.TimeoutExpired:
            self.log(f"`app boot` did not finish in {APP_BOOT_TIMEOUT // 60} minutes and was stopped")
            return 1
        if done.returncode:
            self.log(f"`app boot` ended with {done.returncode}: the container starts anyway, the page shows what is wrong")
        return done.returncode

    # Protection mode -----------------------------------------------------------------------------------------

    def system_open(self, token: str) -> bool:
        """Whether the system under Home Assistant is open to the app. Without the socket only the Supervisor's word
        that the switch is off counts: somebody who did the step is never stopped. Without that word the answer is no."""
        if self.docker_socket.exists():
            return True
        if self.own_info(token).get("protected") is not False:
            return False
        self.log(f"Protection mode is off, but {self.docker_socket} is missing: the app starts anyway")
        return True

    def own_info(self, token: str) -> dict[str, Any]:
        """What the Supervisor says about this app, or nothing when it cannot be asked."""
        try:
            return self.supervisor("/addons/self/info", token) if token else {}
        except Exception as err:  # noqa: BLE001 - whatever is wrong, there is no answer
            self.log(f"the Supervisor could not be asked about the app: {err.__class__.__name__}: {err}")
            return {}

    def notification(self, service: str, token: str, notice_id: str, **data: str) -> None:
        self.supervisor(f"/core/api/services/persistent_notification/{service}", token,
                        {"notification_id": notice_id, **data})

    def refuse(self, token: str, page: str, notice_id: str, message: Callable[[str], str]) -> None:
        """Say why the app does not start, in the log first, then in Home Assistant. *message* makes the
        notification's text from the app's slug."""
        self.show(page)
        if not token:
            return
        text = message(str(self.own_info(token).get("slug") or ""))
        end = time.monotonic() + self.notice_for
        while True:
            try:
                self.notification("create", token, notice_id, title=NOTICE_TITLE, message=text)
                return
            except Exception as err:  # noqa: BLE001 - Home Assistant starts after the app when the machine starts
                if time.monotonic() >= end:
                    self.log(f"Home Assistant could not be told: {err.__class__.__name__}: {err}")
                    return
            time.sleep(self.notice_every)

    def take_back_notice(self, token: str, notice_id: str) -> None:
        if not token:
            return
        try:
            self.notification("dismiss", token, notice_id)
        except Exception:  # noqa: BLE001 - Home Assistant is often not up yet, and a restart of it drops the notice
            pass

    def tell_no_updates(self, token: str) -> None:
        """Say in Home Assistant that AI Manager cannot update itself. An engine from before the key says nothing about
        it, so the image does, once: the start does not wait for Home Assistant."""
        if not token:
            return
        why = "updates refused" if self.key_text() else "updates no key"
        message = key_notification(why, str(self.own_info(token).get("slug") or ""))
        try:
            self.notification("create", token, UPDATES_NOTICE_ID, title=UPDATES_TITLE, message=message)
        except Exception as err:  # noqa: BLE001 - Home Assistant starts after the app when the machine starts
            self.log(f"Home Assistant could not be told: {err.__class__.__name__}: {err}")

    # the whole boot ------------------------------------------------------------------------------------------

    def run(self, token: str = "") -> int:
        # Before anything in /data is written.
        protected = not self.system_open(token)
        # Only a new install is asked for its token: one that ran before is never stopped for it.
        new = self.step("the last start", self.new_install)
        wrong = self.step("the GitHub token", lambda: self.check_token(wait=not protected)) if new else None
        if protected or wrong:
            key = self.key_text()
            no_key = None if SERVICE_KEY.fullmatch(key) or self.usable_checkout() else key
            if wrong or no_key is not None:
                self.refuse(token, start_page(no_key, wrong, protected), NOTICE_ID if protected else GITHUB_NOTICE_ID,
                            lambda slug: start_notification(no_key, wrong, protected, slug))
            else:
                self.refuse(token, REFUSAL, NOTICE_ID, notice)
            return 1
        self.take_back_notice(token, NOTICE_ID)
        if new:
            self.take_back_notice(token, GITHUB_NOTICE_ID)
        self.step("the /data layout", self.layout)
        self.step("the old files", self.forget_old)
        self.step("the AI Manager key", self.service_key)
        done = self.step("the checkout", self.prepare_checkout)
        if done in NO_SERVICE:
            key = self.key_text()
            self.refuse(token, key_page(done, key), NO_SERVICE_NOTICE_ID,
                        lambda slug: key_notification(done, slug, key))
            return 1
        self.take_back_notice(token, NO_SERVICE_NOTICE_ID)
        if self.image_fetch == "fetched":
            self.take_back_notice(token, UPDATES_NOTICE_ID)
        elif self.image_fetch == "refused":
            self.tell_no_updates(token)
        supervisor = self.step("the Supervisor", lambda: self.app_info(token)) or ({}, "", "")
        self.step("the old options", lambda: self.forget_old_options(supervisor[0], token))
        self.step("the certificate", lambda: self.tls(supervisor[2], supervisor[1]))
        self.step("the shell's files", self.bashrc)
        payload = self.step("the hand-over", lambda: self.handover(self.options(), token, supervisor))
        if payload is not None:
            self.step("`app boot`", lambda: self.app_boot(payload))
        if self.problems:
            self.log("problems: " + "; ".join(self.problems))
        return 0


def from_environment() -> Boot:
    ids = None
    if os.geteuid() == 0:
        try:
            entry = pwd.getpwnam(AGENT)
            ids = (entry.pw_uid, entry.pw_gid)
        except KeyError:
            ids = None
    return Boot(agent_ids=ids)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv:
        print("usage: aim_boot.py", file=sys.stderr)
        return 2
    token = os.environ.get("SUPERVISOR_TOKEN") or os.environ.get("HASSIO_TOKEN") or ""
    return from_environment().run(token)


if __name__ == "__main__":
    sys.exit(main())
