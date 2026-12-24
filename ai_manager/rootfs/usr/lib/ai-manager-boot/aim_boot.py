"""The app's boot step: it prepares /data and hands over to AI Manager's own `app boot`.

It runs as root, once per container start, as the init-ai-manager oneshot. It looks first whether the system under Home
Assistant is open to the app: without that the app does not start. AI Manager itself, the engine, is a git
checkout in /data/app/ai-manager that updates itself from GitHub. The image only seeds that checkout from the bundle
it carries, keeps it from being older than the image or newer than the image can serve, and gives it what only root
can: the folders and their owners, the certificate of the LAN ports, and what the Supervisor says about this app.

Every step is idempotent and a step that fails is logged and does not stop the next. Two things end in an exit code: a
system that is closed, because Protection mode is on, and a wrong command line.
"""

from __future__ import annotations

import ipaddress
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

AGENT = "agent"
SERVICE_URL = "https://github.com/Vecchete/ai-manager-service.git"
BRANCH = "main"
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
    """The notification's text, in Markdown. Without the app's slug its page cannot be linked."""
    where = f"[AI Manager in Settings, Apps](/config/app/{slug}/info)" if slug else "**Settings > Apps > AI Manager**"
    return ("**Protection mode** is on, and AI Manager does not start with it: its agents need the operating system "
            "under Home Assistant. Only you can turn it off:\n\n"
            f"1. Open {where}.\n"
            "2. Under **Controls**, turn **Protection mode** off.\n"
            "3. Press **Start**.\n\n"
            "The **Documentation** tab there says what this gives the agents, under **Root access**.")


def say(message: str) -> None:
    print(f"[ai-manager boot] {message}", flush=True)


def show(page: str) -> None:
    """A text of several lines that a person has to read, without the prefix."""
    print(page, flush=True)


@dataclass
class Boot:
    """Everything the boot reads and writes sits under these paths, so a test runs it in a temporary folder."""

    data: Path = Path("/data")
    bundle: Path = Path("/usr/lib/ai-manager/service.bundle")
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

    def bundle_commit(self) -> str:
        """The commit of main in the image's bundle, or an empty string."""
        if not self.bundle.is_file():
            return ""
        result = subprocess.run(["git", "bundle", "list-heads", str(self.bundle)], capture_output=True, text=True,
                                timeout=60, check=False)
        for line in result.stdout.splitlines():
            commit, _space, ref = line.partition(" ")
            if ref.strip() == f"refs/heads/{BRANCH}":
                return commit
        return ""

    def seed(self, commit: str) -> bool:
        """Clone the bundle into the checkout, as the agent user, through a folder that only a whole clone replaces."""
        staging = self.app / ".ai-manager.new"
        if staging.exists():
            shutil.rmtree(staging)
        self.git("clone", "--quiet", "--branch", BRANCH, str(self.bundle), str(staging), check=True)
        self.git("remote", "set-url", "origin", SERVICE_URL, cwd=staging, check=True)
        if self.checkout.exists() or self.checkout.is_symlink():
            aside = self.app / f"ai-manager.broken-{time.strftime('%Y%m%d-%H%M%S')}"
            self.checkout.rename(aside)
            self.log(f"the checkout was not usable, kept as {aside}")
        staging.rename(self.checkout)
        self.chown(self.checkout, recursive=True)
        self.log(f"seeded the checkout from the image at {commit[:12]}")
        return True

    def has_commit(self, commit: str) -> bool:
        return self.git("cat-file", "-e", f"{commit}^{{commit}}", cwd=self.checkout).returncode == 0

    def checkout_contract(self) -> int | None:
        try:
            text = (self.checkout / "container-contract").read_text(encoding="utf-8").strip()
        except OSError:
            return None
        return int(text) if text.isdigit() else None

    def prepare_checkout(self) -> str:
        """Seed, fast-forward or reset the checkout. Returns what happened, for the tests and the log."""
        commit = self.bundle_commit()
        if not commit:
            raise RuntimeError(f"{self.bundle} has no {BRANCH} branch")
        if not (self.checkout / ".git").exists() or self.git("rev-parse", "--verify", "HEAD",
                                                              cwd=self.checkout).returncode != 0:
            self.seed(commit)
            return "seeded"
        if not self.has_commit(commit):
            # The bundle's commits come in without the network. A reference of its own keeps them off main.
            self.git("fetch", "--quiet", str(self.bundle), f"+refs/heads/{BRANCH}:refs/aim-image/{BRANCH}",
                     cwd=self.checkout, check=True)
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

    def notification(self, service: str, token: str, **data: str) -> None:
        self.supervisor(f"/core/api/services/persistent_notification/{service}", token,
                        {"notification_id": NOTICE_ID, **data})

    def refuse(self, token: str) -> None:
        """Say why the app does not start, in the log first, then in Home Assistant."""
        self.show(REFUSAL)
        if not token:
            return
        message = notice(str(self.own_info(token).get("slug") or ""))
        end = time.monotonic() + self.notice_for
        while True:
            try:
                self.notification("create", token, title=NOTICE_TITLE, message=message)
                return
            except Exception as err:  # noqa: BLE001 - Home Assistant starts after the app when the machine starts
                if time.monotonic() >= end:
                    self.log(f"Home Assistant could not be told: {err.__class__.__name__}: {err}")
                    return
            time.sleep(self.notice_every)

    def take_back_notice(self, token: str) -> None:
        if not token:
            return
        try:
            self.notification("dismiss", token)
        except Exception:  # noqa: BLE001 - Home Assistant is often not up yet, and a restart of it drops the notice
            pass

    # the whole boot ------------------------------------------------------------------------------------------

    def run(self, token: str = "") -> int:
        # Before anything in /data is read or written.
        if not self.system_open(token):
            self.refuse(token)
            return 1
        self.take_back_notice(token)
        self.step("the /data layout", self.layout)
        self.step("the old files", self.forget_old)
        self.step("the checkout", self.prepare_checkout)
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
