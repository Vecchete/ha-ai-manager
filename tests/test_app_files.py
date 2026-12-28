"""The app folder: config.yaml, translations, versions, scripts, nginx, and what the repository must never hold."""

import fcntl
import json
import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pytest
import yaml

from conftest import APP, ROOT, build_arg

CONFIG = yaml.safe_load((APP / "config.yaml").read_text(encoding="utf-8"))
CONTAINER = json.loads((APP / "rootfs" / "etc" / "ai-manager" / "container.json").read_text(encoding="utf-8"))
NGINX = (APP / "rootfs" / "etc" / "nginx" / "nginx.conf").read_text(encoding="utf-8")

# Zero-width and joiner characters, bidirectional controls, word joiners, the byte order mark
# and the tag block. Built from code points so this file holds none of them itself.
INVISIBLE_RANGES = [(0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x2064), (0x2066, 0x2069),
                    (0xFEFF, 0xFEFF), (0xE0000, 0xE007F)]
INVISIBLE = re.compile("[" + "".join(f"{re.escape(chr(a))}-{re.escape(chr(b))}" for a, b in INVISIBLE_RANGES) + "]")


def test_required_keys_and_versions():
    for key in ("name", "version", "slug", "description", "arch"):
        assert CONFIG[key]
    assert CONFIG["init"] is False
    assert CONFIG["image"] == "ghcr.io/vecchete/ai-manager"
    changelog = (APP / "CHANGELOG.md").read_text(encoding="utf-8")
    # the newest entry, on top, is this version's
    assert re.search(r"^## (\S+)$", changelog, re.M).group(1) == CONFIG["version"]
    assert build_arg("BUILD_VERSION") == CONFIG["version"]
    assert CONTAINER["version"] == CONFIG["version"]
    assert CONTAINER["contract"] == 4


def test_the_rights_of_the_container():
    assert CONFIG["hassio_api"] and CONFIG["hassio_role"] == "manager"
    assert CONFIG["homeassistant_api"] and CONFIG["auth_api"]
    # Said, not left to the Supervisor's default, which Home Assistant plans to turn round: the app would lose its key.
    assert CONFIG["supervisor_api_tcp"] is True
    assert CONFIG["host_network"] is False
    assert CONFIG["homeassistant"] == "2026.12.0"
    maps = {entry["type"]: entry["read_only"] for entry in CONFIG["map"]}
    assert maps == {"homeassistant_config": False, "app_config": False, "all_app_configs": False, "share": False,
                    "media": False, "backup": False, "local_apps": False, "ssl": True}


def test_the_system_is_closed_until_a_person_opens_it():
    """docker_api makes Home Assistant show the Protection mode switch, and gives nothing while that is on."""
    assert CONFIG["docker_api"] is True
    # Rights that Protection mode does not hold back, or that the shell does not need. host_pid would stop S6.
    for right in ("privileged", "kernel_modules", "host_uts", "full_access", "host_pid"):
        assert right not in CONFIG, right
    docs = (APP / "DOCS.md").read_text(encoding="utf-8")
    section = docs.split("## Root access: the system's shell\n")[1].split("\n## ")[0]
    # The way in, that there is no way back with the app running, and the screens' own words
    for words in ("turning **Protection mode** off", "no way to keep AI Manager and close the system to it",
                  "\"Protection mode disabled!\""):
        assert words in " ".join(section.split()), words


def test_the_app_has_both_ways_to_the_machine():
    """The system's bus and Docker's socket, so that one works when Docker itself hangs. systemd-run and busctl speak to
    the bus and come with systemd, which the image asks for by name."""
    assert CONFIG["host_dbus"] is True and CONFIG["docker_api"] is True
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    base = dockerfile.split("# The base, the shell and the services\n")[1].split("\n\n")[0]
    assert " systemd " in base


def test_nothing_in_the_image_uses_the_machines_bus_by_itself():
    """pam_systemd asks the bus for a login session, and apt holds back a shutdown while it installs. The bus here is the
    machine's. The build stops when a file still names the module, and no package comes after this step."""
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    after = dockerfile.split("RUN pam-auth-update --disable systemd")[1]
    step = after.split("\n\n")[0]
    assert "&& ! grep -rq pam_systemd /etc/pam.d" in step
    assert 'DPkg::Inhibit-Shutdown "false";' in step and "/etc/apt/apt.conf.d/" in step
    assert "apt-get install" not in after


def test_the_documentation_names_the_folders_as_they_are_mounted():
    """Where the Supervisor mounts each kind of folder (its reference of config.yaml, 2026.12)."""
    mounted = {"homeassistant_config": "/homeassistant", "app_config": "/config", "all_app_configs": "/app_configs",
               "share": "/share", "media": "/media", "backup": "/backup", "local_apps": "/local_apps", "ssl": "/ssl"}
    docs = (APP / "DOCS.md").read_text(encoding="utf-8")
    for entry in CONFIG["map"]:
        assert f"`{mounted[entry['type']]}`" in docs, entry["type"]


#: The ports a new install opens besides the page and Yep Anywhere: the tools an agent on another computer can use,
#: and GenieACS. The other servers work on the files of this machine or keep notes for it alone.
TOOL_PORTS = (8090, 8110, 8120, 8160, 8170, 8180, 8190, 8220, 8270, 8320, 8370, 8380, 8390, 8898, 8899)
GENIEACS_PORTS = (3000, 7547, 7567)
OPEN = {"8443/tcp": 8765, "3400/tcp": 3401, **{f"{port}/tcp": port for port in (*TOOL_PORTS, *GENIEACS_PORTS)}}


def test_a_new_install_opens_the_page_yep_anywhere_the_tools_and_genieacs():
    ports = CONFIG["ports"]
    assert {name: host for name, host in ports.items() if host is not None} == OPEN
    assert len(OPEN) == 20
    assert set(CONFIG["ports_description"]) == set(ports)


#: What somebody could do through a port, where there is something to say.
COULD = {"8443": "read your saved keys", "3400": "change anything", "8380": "change anything in your Home Assistant",
         "8898": "send mail as you", "8899": "use your Spotify account", "8170": "what your agents noted",
         "8370": "what your agents noted", "8090": "use up your key",
         "8190": "use up your key and open web pages through this machine",
         "8270": "use up your key", "8390": "use up your key", "8110": "open web pages through this machine",
         "8120": "open web pages through this machine", "8180": "open web pages through this machine",
         "8220": "open web pages through this machine",
         "3000": "manage your devices"}


@pytest.mark.parametrize("port", sorted(OPEN))
def test_an_open_port_says_who_can_use_it_what_they_could_do_and_how_to_close_it(port):
    text = CONFIG["ports_description"][port]
    for words in ("It is open", "anyone on your network", COULD.get(port[:-4], ""), "clear the field", "restart"):
        assert words in text, words
    # GenieACS's web page has a sign-in, a known one.
    assert ("admin / admin" if port == "3000/tcp" else "without a password") in text
    assert ("for agents on another computer" in text) == (int(port[:-4]) in TOOL_PORTS)
    portuguese = yaml.safe_load((APP / "translations" / "pt-BR.yaml").read_text(encoding="utf-8"))["network"][port]
    for words in ("qualquer pessoa na sua rede", "apague o campo", "reinicie o app"):
        assert words in portuguese, words


def test_a_closed_port_does_not_say_that_it_is_open():
    closed = [name for name in CONFIG["ports"] if name not in OPEN]
    assert len(closed) == 10
    for name in closed:
        assert "It is open" not in CONFIG["ports_description"][name], name


def test_the_app_takes_standard_input_and_says_so():
    assert CONFIG["stdin"] is True and CONTAINER["stdin"] is True
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    assert '\nCMD ["/usr/bin/python3", "/usr/lib/ai-manager-boot/aim_stdin.py"]\n' in dockerfile


def test_the_options_are_the_ones_the_engine_reads():
    assert CONFIG["options"] == {"ai_manager_key": "", "log_level": "info"}
    # "password?": neither hidden among the optional fields nor in the way of a start
    assert CONFIG["schema"] == {"ai_manager_key": "password?", "github_token": "password",
                                "log_level": "list(debug|info|warning|error)"}


@pytest.mark.parametrize("language, name, words", [
    ("en", "AI Manager key",
     "The key you were sent for AI Manager: one line that starts with aim_. The app downloads AI Manager and its "
     "updates with it, so a new install does not start without it. It gives no access to your GitHub account or to your "
     "Home Assistant. It was made for you, so keep it to yourself. Keys can't be requested."),
    ("pt-BR", "Chave do AI Manager (AI Manager key)",
     "A chave que você recebeu para o AI Manager: uma linha que começa com aim_. O app baixa o AI Manager e as "
     "atualizações com ela, então uma instalação nova não inicia sem ela. Ela não dá acesso à sua conta do GitHub nem "
     "ao seu Home Assistant. Foi feita para você, então não a compartilhe. Não é possível pedir uma "
     "chave.")])
def test_the_ai_manager_key_is_the_first_field(language, name, words):
    """Home Assistant shows the fields in the order of the schema."""
    assert list(CONFIG["schema"])[0] == "ai_manager_key" and list(CONFIG["options"])[0] == "ai_manager_key"
    translations = yaml.safe_load((APP / "translations" / f"{language}.yaml").read_text(encoding="utf-8"))
    assert list(translations["configuration"])[0] == "ai_manager_key"
    assert translations["configuration"]["ai_manager_key"] == {"name": name, "description": words}


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_a_phone_shows_the_whole_text_of_every_field(language):
    """Home Assistant shows these texts as they are: a long address does not wrap, and cut off every line on a phone."""
    translations = yaml.safe_load((APP / "translations" / f"{language}.yaml").read_text(encoding="utf-8"))
    said = [*(field["description"] for field in translations["configuration"].values()), *translations["network"].values()]
    assert len(said) > 30
    assert [word for text in said for word in text.split() if len(word) > 40] == []


# Ports of the engine's definitions that never reach the LAN, so the Network section leaves them out: GenieACS's
# database and its API listen on the loopback only (the API has no login), and the remote-control daemons listen on no
# port at all (the number only names the process for the engine).
NOT_ON_THE_LAN = {"27017/tcp", "7557/tcp", "8940/tcp", "8941/tcp", "8942/tcp"}


def test_every_port_of_the_engine_is_listed(service):
    ports = set()
    for definition in (service / "mcp-servers").glob("*.jsonc"):
        match = re.search(r'"port":\s*(\d+)', definition.read_text(encoding="utf-8"))
        if match:
            ports.add(f"{match.group(1)}/tcp")
    listed = set(CONFIG["ports"])
    assert NOT_ON_THE_LAN <= ports, sorted(NOT_ON_THE_LAN - ports)
    assert not NOT_ON_THE_LAN & listed, sorted(NOT_ON_THE_LAN & listed)
    assert ports - NOT_ON_THE_LAN <= listed, sorted(ports - NOT_ON_THE_LAN - listed)
    # The page and Yep Anywhere are the app's own, not definitions of the engine.
    assert listed - ports == {"8443/tcp", "3400/tcp"}


def test_the_image_is_new_enough_for_the_engine(service):
    needs = int((service / "container-contract").read_text(encoding="utf-8").strip())
    assert CONTAINER["contract"] >= needs


def test_the_backups_leave_out_what_the_engine_reinstalls():
    excluded = set(CONFIG["backup_exclude"])
    for folder in ("runtimes", "npm", "venvs", "uv-tools", "projects", "logs", "apt/downloaded"):
        assert f"home/.local/share/ai-manager/{folder}/**" in excluded
    assert "app/ai-manager/.venv/**" in excluded
    # what holds the work and the sign-ins is never left out
    assert not any(entry.startswith(("home/.ssh", "claude", "workspace", "home/.claude")) for entry in excluded)
    assert "home/.local/share/ai-manager/state/**" not in excluded


# Each entry beyond the folders above, and why a restore loses nothing by it: what installs it again, without a
# person, at the first update after the restore (commands/update of the engine).
INSTALLED_AGAIN = {
    "home/.local/lib/node_modules/@openai/codex/**": "install_npm_packages finds no version of it and installs it",
    "home/.local/lib/node_modules/yepanywhere/**": "yepanywhere_install_if_missing finds no program",
    "home/.local/bin/agy": "install_or_update_agy finds no agy and runs its installer",
    "home/.local/share/ai-manager/skills-venv/**": "_install_skill_python_packages makes a venv that has no python",
    "home/.local/share/ai-manager/gopath/**": "install_lsp_servers finds no gopls there; the rest is Go's cache",
    "home/.local/share/ai-manager/lsp/**": "install_lsp_servers finds none of its programs there",
}


def test_a_backup_keeps_what_a_person_put_beside_the_programs():
    excluded = set(CONFIG["backup_exclude"])
    assert set(INSTALLED_AGAIN) <= excluded
    # A folder a person installs into (npm -g, pip --user, a program of their own) is never left out whole, nor are the
    # .deb files they brought along, which nothing can fetch again (apt/own).
    for folder in ("home/.local", "home/.local/bin", "home/.local/lib", "home/.local/lib/node_modules",
                   "home/.local/lib/node_modules/@openai", "home/.local/share", "home/.local/share/ai-manager",
                   "home/.local/share/ai-manager/apt", "home/.local/share/ai-manager/apt/own"):
        assert f"{folder}/**" not in excluded and folder not in excluded


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_every_option_and_port_is_translated(language):
    translations = yaml.safe_load((APP / "translations" / f"{language}.yaml").read_text(encoding="utf-8"))
    names = translations["configuration"]
    assert set(names) == set(CONFIG["schema"])
    for entry in names.values():
        assert entry["name"] and entry["description"]
    assert set(translations["network"]) == set(CONFIG["ports"])


def test_the_english_translation_is_what_config_says():
    translations = yaml.safe_load((APP / "translations" / "en.yaml").read_text(encoding="utf-8"))
    assert translations["network"] == CONFIG["ports_description"]


def test_the_portuguese_translation_is_not_the_english_one():
    english, portuguese = (yaml.safe_load((APP / "translations" / f"{name}.yaml").read_text(encoding="utf-8"))
                           for name in ("en", "pt-BR"))
    assert not [port for port, text in portuguese["network"].items() if text == english["network"][port]]
    for key, entry in portuguese["configuration"].items():
        assert entry["description"] != english["configuration"][key]["description"]


def test_scripts_are_executable():
    scripts = list((APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d").glob("*/run"))
    scripts.extend((APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d").glob("*/finish"))
    scripts.append(APP / "rootfs" / "usr" / "bin" / "ai-manager")
    assert len(scripts) == 7
    for script in scripts:
        assert os.access(script, os.X_OK), script


def test_the_agent_user_and_its_terminal():
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    assert "useradd --uid 1000 --user-group --home-dir /data/home" in dockerfile and " agent " in dockerfile
    assert "agent ALL=(ALL) NOPASSWD:ALL" in dockerfile and "visudo -cf /etc/sudoers.d/agent" in dockerfile
    assert "python3-cryptography" in dockerfile and "lrzsz" in dockerfile
    ttyd = (APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d" / "ttyd" / "run").read_text(encoding="utf-8")
    for option in ("--writable", "--ping-interval 30", "enableZmodem=true", "fontSize=14", '{"background":"#111318"}'):
        assert option in ttyd, option
    assert ttyd.rstrip().endswith("/usr/bin/ai-manager terminal") and "with-contenv" not in ttyd
    tmux = (APP / "rootfs" / "etc" / "tmux.conf").read_text(encoding="utf-8")
    for line in ('set -g default-command "/bin/bash -l"', "set -g history-limit 50000", "set -g mouse on",
                 'set -g status-style "bg=#1f2430,fg=#c8d0e0"'):
        assert line in tmux, line


@pytest.mark.skipif(not shutil.which("tmux"), reason="needs tmux")
def test_the_bar_of_the_terminal_shows_the_title_of_a_running_agent_only(tmp_path):
    """The browser's title is fixed, so what an agent writes into its title shows before the clock."""
    tmux = ["tmux", "-S", str(tmp_path / "s"), "-f", str(APP / "rootfs" / "etc" / "tmux.conf")]
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "LANG": "C.UTF-8", "TERM": "xterm-256color"}

    def run(*words):
        return subprocess.run([*tmux, *words], env=env, capture_output=True, text=True, check=True).stdout.rstrip("\n")

    def bar(program, title, columns=80):
        # The title comes as a program sets it, with its escape sequence: tmux's own select-pane -T expands formats.
        given = tmp_path / "title"
        given.write_text(title, encoding="utf-8")
        script = tmp_path / "run.sh"
        script.write_text(f'printf "\\033]2;%s\\007" "$(cat {given})"\nexec -a {program} sleep 30\n', encoding="utf-8")
        pane = run("new-session", "-d", "-P", "-F", "#{pane_id}", "-x", "80", "-y", "10", f"bash {script}")
        said = "#{pane_current_command} #{pane_title}"
        deadline = time.monotonic() + 10
        while run("display-message", "-p", "-t", pane, said) != f"{program} {title}":
            assert time.monotonic() < deadline, (program, run("display-message", "-p", "-t", pane, said))
            time.sleep(0.05)
        template = run("show-options", "-gv", "status-right").replace("%H:%M %d-%b", "CLOCK")
        # No browser is open on this session, so its width is written in.
        return run("display-message", "-p", "-t", pane, template.replace("#{client_width}", str(columns)))

    try:
        for program in ("claude", "codex", "agy", "2.1.358"):
            assert bar(program, "🔔 homeassistant") == "🔔 homeassistant  CLOCK", program
        assert bar("sleep", "left behind") == "CLOCK"
        assert bar("claude", socket.gethostname()) == "CLOCK"
        # Nothing of a title is a style, a format or a command for tmux.
        ran = tmp_path / "ran"
        assert bar("claude", "a #[fg=red]b #{host}") == "a ##[fg=red]b ##{host}  CLOCK"
        bar("claude", f"#(touch {ran})")
        assert not ran.exists()
        # tmux keeps the first 40 columns of the right side: the clock of 12 has to fit behind the title.
        assert bar("claude", "x" * 200) == bar("claude", "x" * 200, 200) == "x" * 24 + "…  CLOCK"
        # A phone: the bell alone, and nothing of a title without one.
        assert bar("agy", "🔔 homeassistant", 46) == "🔔  CLOCK"
        assert bar("claude", "✳ Move the lights", 46) == "CLOCK"
        # Codex asks with a sign that changes every second, and the bell stands still.
        for asks in ("[ ! ] Action Required | heating", "[ . ] Action Required | heating"):
            assert bar("codex", asks, 46) == "🔔  CLOCK", asks
        assert bar("codex", "heating [ ! ]", 46) == "CLOCK"
    finally:
        subprocess.run([*tmux, "kill-server"], env=env, capture_output=True, check=False)


@pytest.mark.skipif(not shutil.which("tmux"), reason="needs tmux")
def test_a_pane_of_the_terminal_remembers_when_its_agent_stopped(tmp_path):
    """The admin page reads it for the dot on the tab Terminal: a turning braille sign at the start of the title says
    that the agent works."""
    tmux = ["tmux", "-S", str(tmp_path / "s"), "-f", str(APP / "rootfs" / "etc" / "tmux.conf")]
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "LANG": "C.UTF-8", "TERM": "xterm-256color"}
    given, done = tmp_path / "given", []
    os.mkfifo(given)

    def run(*words):
        return subprocess.run([*tmux, *words], env=env, capture_output=True, text=True, errors="replace",
                              check=True).stdout.rstrip("\n")

    def say(title):
        """One program writes all titles, as an agent does, then a mark that says the title has arrived."""
        done.append(f"mark-{len(done)}")
        words = title if isinstance(title, bytes) else title.encode()
        with open(given, "wb") as pipe:
            pipe.write(b"\033]2;" + words + b"\007" + done[-1].encode() + b"\n")
        deadline = time.monotonic() + 10
        while done[-1] not in run("capture-pane", "-p"):
            assert time.monotonic() < deadline, title
            time.sleep(0.05)
        return run("display-message", "-p", "#{@stopped}")

    try:
        run("new-session", "-d", "-x", "80", "-y", "40", f"bash -c 'while :; do cat {given}; done'")
        assert say("heating") == "", "it has not worked yet"
        assert say("⠋ heating") == "" and say("⠙ heating") == ""
        before = int(time.time())
        stopped = say("heating")
        assert before <= int(stopped) <= int(time.time())
        time.sleep(1.1)
        assert say("Warm the bedrooms | heating") == stopped, "a new name at rest does not move it"
        assert say("⠹ Warm the bedrooms") == ""
        asked = say("[ ! ] Action Required | heating")
        assert asked
        time.sleep(1.1)
        assert say("[ . ] Action Required | heating") == asked, "it blinks"
        assert say("⠋ heating") == ""
        assert say("🔔 heating")
        # Nothing of a title is a format or a command for tmux, and no byte of one does harm.
        ran = tmp_path / "ran"
        hostile = f"#(touch {ran}) #{{pane_id}} , }} % #[fg=red]"
        assert say("⠋ " + hostile) == ""
        assert say(hostile).isdigit()
        say(b"\xff\xfe\x80")
        say(b"\xe2\xa0")
        assert say("⠋ heating") == "" and say("heating").isdigit()
        assert not ran.exists()
    finally:
        subprocess.run([*tmux, "kill-server"], env=env, capture_output=True, check=False)


def _run_script(tmp_path, script, zone):
    """Runs a service's run script with stand-ins for what it starts, and returns what that got of the time zone."""
    stubs = tmp_path / "bin"
    stubs.mkdir()
    s6 = tmp_path / "TZ"
    if zone:
        s6.write_text(zone, encoding="utf-8")
    text = (APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d" / script / "run").read_text(encoding="utf-8")
    text = text.replace("/run/s6/container_environment/TZ", str(s6)).replace("/run/ai-manager", str(tmp_path / "run"))
    text = text.replace("/usr/local/bin/ttyd", "ttyd").replace("/data/app/ai-manager/ai-manager", "/bin/true")
    # runuser drops to the user and runs what follows "--": here it runs that as it is.
    (stubs / "runuser").write_text('#!/bin/sh\nshift 3\nexec "$@"\n', encoding="utf-8")
    (stubs / "ttyd").write_text('#!/bin/sh\nprintf "TZ=%s" "${TZ-}"\n', encoding="utf-8")
    (stubs / "env").write_text('#!/bin/sh\nfor word; do case "$word" in TZ=*) printf %s "$word";; esac; done\n',
                               encoding="utf-8")
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    return subprocess.run(["bash", "-c", text], env={"PATH": f"{stubs}:/usr/bin:/bin"}, capture_output=True,
                          text=True, check=True).stdout


@pytest.mark.parametrize("script", ["ai-manager", "ttyd"])
def test_a_service_gets_home_assistants_time_zone(tmp_path, script):
    assert _run_script(tmp_path, script, "America/Sao_Paulo") == "TZ=America/Sao_Paulo"


@pytest.mark.parametrize("script, nothing", [("ai-manager", ""), ("ttyd", "TZ=")])
def test_a_service_starts_without_a_time_zone(tmp_path, script, nothing):
    assert _run_script(tmp_path, script, "") == nothing


@pytest.mark.parametrize("trial, started", [
    ("1111111 2222222 1 http://127.0.0.1:8766\n", {"engine system service run", "watcher watch"}),
    ("", {"engine system service run"}), (None, {"engine system service run"})])
def test_an_update_that_was_not_proven_is_judged_on_after_a_restart(tmp_path, trial, started):
    """Somebody restarts the app because an update broke it: the engine may be too broken to start its watcher, so the
    image starts the copy from before that update."""
    data, calls, stubs = tmp_path / "data", tmp_path / "calls", tmp_path / "bin"
    checkout, engine = data / "app" / "ai-manager", data / "home" / ".local" / "share" / "ai-manager"
    for folder in (stubs, checkout, engine / "logs", engine / "state" / "update-watch"):
        folder.mkdir(parents=True)
    (stubs / "runuser").write_text('#!/bin/sh\nshift 3\nexec "$@"\n', encoding="utf-8")
    (checkout / "ai-manager").write_text(f'#!/bin/sh\necho "engine $*" >> "{calls}"\n', encoding="utf-8")
    for file in (stubs / "runuser", checkout / "ai-manager"):
        file.chmod(0o755)
    (engine / "state" / "update-watch" / "self-update.sh").write_text(
        f'[ "$2" = "{checkout}" ] && echo "watcher $1" >> "{calls}"\n', encoding="utf-8")
    if trial is not None:
        (engine / "state" / "update-trial").write_text(trial, encoding="utf-8")
    script = (APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d" / "ai-manager" / "run").read_text(encoding="utf-8")
    subprocess.run(["bash", "-c", script.replace("/data/", f"{data}/")], env={"PATH": f"{stubs}:/usr/bin:/bin"},
                   check=True, timeout=20)
    # The watcher runs beside the engine: which of the two writes first is open.
    for _ in range(100):
        if len(calls.read_text(encoding="utf-8").splitlines()) >= len(started):
            break
        time.sleep(0.05)
    assert set(calls.read_text(encoding="utf-8").splitlines()) == started


def test_a_watcher_that_runs_is_left_alone(tmp_path):
    """An engine that ends at once starts again every second: one watcher is enough."""
    data, calls, stubs = tmp_path / "data", tmp_path / "calls", tmp_path / "bin"
    state = data / "home" / ".local" / "share" / "ai-manager" / "state"
    for folder in (stubs, data / "app" / "ai-manager", state / "update-watch", state.parent / "logs"):
        folder.mkdir(parents=True)
    (stubs / "runuser").write_text('#!/bin/sh\nshift 3\nexec "$@"\n', encoding="utf-8")
    (data / "app" / "ai-manager" / "ai-manager").write_text(f'#!/bin/sh\necho engine >> "{calls}"\n', encoding="utf-8")
    for file in (stubs / "runuser", data / "app" / "ai-manager" / "ai-manager"):
        file.chmod(0o755)
    (state / "update-watch" / "self-update.sh").write_text(f'echo watcher >> "{calls}"\n', encoding="utf-8")
    (state / "update-trial").write_text("1 2 1 -\n", encoding="utf-8")
    script = (APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d" / "ai-manager" / "run").read_text(encoding="utf-8")
    with (state / "update-watch.lock").open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        subprocess.run(["bash", "-c", script.replace("/data/", f"{data}/")], env={"PATH": f"{stubs}:/usr/bin:/bin"},
                       check=True, timeout=20)
        time.sleep(0.5)
    assert calls.read_text(encoding="utf-8").split() == ["engine"]


def test_an_empty_command_is_not_started_every_second(tmp_path):
    """A power cut can leave it without a byte. The shell would run it, and it would end well."""
    data, stubs = tmp_path / "data", tmp_path / "bin"
    for folder in (stubs, data / "app" / "ai-manager"):
        folder.mkdir(parents=True)
    (stubs / "sleep").write_text('#!/bin/sh\necho "waits $1"\n', encoding="utf-8")
    (data / "app" / "ai-manager" / "ai-manager").touch()
    for file in (stubs / "sleep", data / "app" / "ai-manager" / "ai-manager"):
        file.chmod(0o755)
    script = (APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d" / "ai-manager" / "run").read_text(encoding="utf-8")
    done = subprocess.run(["bash", "-c", script.replace("/data/", f"{data}/")], env={"PATH": f"{stubs}:/usr/bin:/bin"},
                          capture_output=True, text=True, timeout=20)
    assert done.returncode == 1 and "is missing or empty" in done.stdout and "waits 30" in done.stdout


def test_the_engines_watcher_is_where_the_image_looks_for_it(service):
    update = (service / "src" / "scripts" / "lib" / "self-update.sh").read_text(encoding="utf-8")
    for words in ("$state/update-trial", "$state/update-watch/self-update.sh", '"${1:-}" = "watch"',
                  "ai-manager-update-watch.log", "read -r from to sup page", '>>"$state/update-bad"',
                  "for name in log.sh ops-lock.sh self-update.sh"):
        assert words in update, words
    # One watcher at a time: another one ends.
    assert re.search(r"flock .*\b6 \|\| return 0", update)


def test_the_command_takes_the_time_zone_to_the_agent_user(tmp_path):
    stubs = tmp_path / "bin"
    stubs.mkdir()
    (stubs / "id").write_text("#!/bin/sh\necho 0\n", encoding="utf-8")
    (stubs / "runuser").write_text('#!/bin/sh\nshift 3\nfor word; do case "$word" in TZ=*) printf %s "$word";; '
                                   'esac; done\n', encoding="utf-8")
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    text = (APP / "rootfs" / "usr" / "bin" / "ai-manager").read_text(encoding="utf-8")
    text = text.replace("/data/app/ai-manager/ai-manager", "/bin/true")
    done = subprocess.run(["bash", "-c", text, "ai-manager", "status"], env={"PATH": f"{stubs}:/usr/bin:/bin",
                          "TZ": "Asia/Tokyo"}, capture_output=True, text=True, check=True)
    assert done.stdout == "TZ=Asia/Tokyo"


PROFILE = APP / "rootfs" / "etc" / "profile.d" / "ai-manager.sh"


@pytest.mark.parametrize("before, after", [
    # what Debian's /etc/profile gives a user who is not root
    ("/usr/local/bin:/usr/bin:/bin", "/usr/local/bin:/usr/bin:/bin:/usr/local/sbin:/usr/sbin:/sbin"),
    # root has them already, and a folder whose name only contains one is not that one
    ("/usr/local/sbin:/usr/bin:/usr/sbin:/sbin", "/usr/local/sbin:/usr/bin:/usr/sbin:/sbin"),
    ("/opt/sbin:/usr/sbin", "/opt/sbin:/usr/sbin:/usr/local/sbin:/sbin"),
])
def test_a_login_shell_finds_the_programs_of_sbin(before, after):
    script = f'. "{PROFILE}"; . "{PROFILE}"; printf %s "$PATH"'
    done = subprocess.run(["/bin/sh", "-euc", script], env={"PATH": before}, capture_output=True, text=True, check=True)
    assert (done.stdout, done.stderr) == (after, "")


def test_the_programs_of_the_toolbox_answer_to_their_usual_names():
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    base = dockerfile.split("# The base, the shell and the services\n")[1].split("\n\n")[0]
    for package, debian, usual in (("bat", "batcat", "bat"), ("fd-find", "fdfind", "fd")):
        assert f" {package} " in base
        assert f"ln -s /usr/bin/{debian} /usr/local/bin/{usual} " in base
    toolbox = dockerfile.split("# The network toolbox\n")[1].split("\n\n")[0].split()
    assert {"bmon", "iptraf-ng", "termshark", "masscan", "speedtest-cli"} <= set(toolbox)


def test_the_documentation_says_how_to_install_a_program_of_ones_own():
    docs = (APP / "DOCS.md").read_text(encoding="utf-8")
    section = docs.split("## What the app can reach\n")[1].split("\n## ")[0]
    for command in ("sudo apt-get install", "sudo apt-get remove", ".deb", "pip install", "uv tool install",
                    "npm install -g", "go install", "cargo install", "~/.local/bin", "/usr/local", "/opt",
                    "ai-manager app programs"):
        assert f"`{command}`" in section, command


def test_only_ingress_reaches_the_terminal():
    ingress = NGINX[NGINX.index("listen 8099"):NGINX.index("listen 8443")]
    lan = NGINX[NGINX.index("listen 8443"):NGINX.index("listen 3400")]
    assert "allow 172.30.32.2;" in ingress and "deny all;" in ingress
    assert "location /terminal/" in ingress and "ttyd.sock" in ingress
    assert "terminal" not in lan and "ttyd" not in lan
    assert "ssl_certificate /data/tls/cert.pem" in lan


def test_the_lan_port_listens_on_both_families_and_sends_plain_http_to_https():
    lan = NGINX[NGINX.index("listen 8443"):NGINX.index("listen 3400")]
    assert "listen 8443 ssl default_server;" in lan and "listen [::]:8443 ssl default_server;" in lan
    # The published port is not the container's 8443, so the redirect names the host the browser sent.
    assert "error_page 497 =301 https://$http_host$request_uri;" in lan
    assert "$server_port" not in NGINX and "8443$request_uri" not in NGINX
    ingress = NGINX[NGINX.index("listen 8099"):NGINX.index("listen 8443")]
    assert "[::]" not in ingress and "error_page 497" not in ingress


def test_nginx_follows_the_engines_contract():
    ingress = NGINX[NGINX.index("listen 8099"):NGINX.index("listen 8443")]
    lan = NGINX[NGINX.index("listen 8443"):NGINX.index("listen 3400")]
    assert NGINX.count("proxy_pass http://127.0.0.1:8766;") == 5 and "proxy_pass http://127.0.0.1:8766/" not in NGINX
    assert "root /usr/share/ai-manager-shell;" in ingress and "location = /" in ingress
    assert "proxy_read_timeout 900s;" in ingress and "proxy_read_timeout 900s;" in lan
    for header in ("X-Forwarded-Host $http_x_forwarded_host", "X-Forwarded-Proto $http_x_forwarded_proto",
                   "X-Forwarded-Prefix $http_x_forwarded_prefix"):
        assert header in ingress, header
    for header in ("Host $http_host", "X-Forwarded-Host $http_host", "X-Forwarded-Proto https", 'X-Forwarded-Prefix ""'):
        assert header in lan, header
    assert "X-Forwarded-Prefix $http_x_forwarded_prefix" not in lan
    for path in ("(health|busy)", "(admin|welcome)"):
        assert path in ingress, path
    # the page frames itself for the shell: nothing here sets or hides a framing header
    assert "X-Frame-Options" not in NGINX and "Content-Security-Policy" not in NGINX and "proxy_hide_header" not in NGINX


YEP = NGINX[NGINX.index("listen 3400"):NGINX.index("listen 3000")]
GENIEACS = NGINX[NGINX.index("listen 3000"):]
STARTING = (APP / "rootfs/usr/share/ai-manager-shell/yep-starting.html").read_text(encoding="utf-8")


def _location(server, name):
    """The directives of one location of a server, up to the brace that closes it."""
    block = server.split(f"location {name} {{\n")[1].split("}")[0]
    return [line.strip() for line in block.splitlines() if line.strip() and not line.strip().startswith("#")]


def test_the_chat_tab_reaches_yep_anywhere_under_the_path_home_assistant_shows_it_at():
    ingress = NGINX[NGINX.index("listen 8099"):NGINX.index("listen 8443")]
    port = CONTAINER["fronted"]["3400"]
    assert _location(ingress, "/chat/") == [
        "error_page 502 504 =503 /yep-starting.html;",
        "client_max_body_size 100m;",
        f"proxy_pass http://127.0.0.1:{port}/;",
        "proxy_http_version 1.1;",
        "proxy_set_header Upgrade $http_upgrade;",
        "proxy_set_header Connection $connection_upgrade;",
        # Yep Anywhere answers only to host names it knows, and Home Assistant is opened under any name.
        f"proxy_set_header Host 127.0.0.1:{port};",
        "proxy_set_header Origin $yep_origin;",
        "proxy_set_header X-Forwarded-Prefix $http_x_forwarded_prefix/chat;",
        "proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;",
        "proxy_set_header X-Forwarded-For $http_x_forwarded_for;",
        "proxy_read_timeout 1d;",
        "proxy_send_timeout 1d;"]
    # No Origin stays none, and any other is the name Yep Anywhere is asked under.
    origin = NGINX.split("map $http_origin $yep_origin {")[1].split("}")[0].split()
    assert origin == ["''", "'';", "default", f"http://127.0.0.1:{port};"]
    # Only Home Assistant's own proxy reaches this server, and no other server has the tab's address.
    assert "/chat" not in NGINX.replace(ingress, "")


def test_asking_whether_the_chat_runs_writes_no_error_into_the_log():
    ingress = NGINX[NGINX.index("listen 8099"):NGINX.index("listen 8443")]
    port = CONTAINER["fronted"]["3400"]
    health = _location(ingress, "= /chat/health")
    for line in ("error_log /dev/stderr crit;", f"proxy_pass http://127.0.0.1:{port}/health;",
                 f"proxy_set_header Host 127.0.0.1:{port};", "proxy_set_header Origin $yep_origin;",
                 "error_page 502 504 =503 /yep-starting.html;"):
        assert line in health, line


@pytest.mark.parametrize("start, end", [("listen 8099", "listen 8443"), ("listen 3400", "listen 3000")])
def test_a_yep_that_is_starting_says_so_and_never_shows_a_bare_502(start, end):
    server = NGINX[NGINX.index(start):NGINX.index(end)]
    assert "error_page 502 504 =503 /yep-starting.html;" in server and "proxy_intercept_errors" not in NGINX
    where = _location(server, "= /yep-starting.html")
    for line in ("internal;", 'add_header Cache-Control "no-store" always;', 'add_header Retry-After "10" always;'):
        assert line in where, line
    assert "root /usr/share/ai-manager-shell;" in server
    assert "<h1>Yep Anywhere is starting</h1>" in STARTING and "It opens here by itself once it runs." in STARTING
    assert 'http-equiv="refresh"' not in STARTING
    assert not re.search(r'(?:src|href)=', STARTING), "nothing else answers there meanwhile"


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the script")
@pytest.mark.parametrize("path, health, said", [
    # Yep Anywhere's own port, at any of its pages, with its own name
    ("/", "/health", "as written"), ("/sessions", "/health", "as written"),
    ("/projects/a/chat/b", "/health", "as written"),
    # the Chat tab, under Home Assistant's path, with the tab's
    ("/api/hassio_ingress/Ab_1-x/chat/", "/api/hassio_ingress/Ab_1-x/chat/health", "Chat is starting"),
    ("/api/hassio_ingress/Ab_1-x/chat/projects/p/sessions/s", "/api/hassio_ingress/Ab_1-x/chat/health",
     "Chat is starting")])
def test_the_starting_page_goes_by_the_address_it_was_opened_at(path, health, said):
    harness = r"""
const vm = require("vm");
const [code, path] = process.argv.slice(1);
const asked = []; let reloads = 0, ok = false, tick;
const heading = { textContent: "as written" };
const context = { location: { pathname: path, reload: () => { reloads += 1; } }, setInterval: (fn) => { tick = fn; },
                  document: { title: "as written", querySelector: () => heading },
                  fetch: (url) => { asked.push(url); return Promise.resolve({ ok }); } };
vm.runInNewContext(code, context);
(async () => {
  tick(); await new Promise(setImmediate);
  const before = reloads;
  ok = true; tick(); await new Promise(setImmediate);
  console.log(JSON.stringify([asked, before, reloads, heading.textContent, context.document.title]));
})();
"""
    script = re.search(r"<script>(.*?)</script>", STARTING, re.S).group(1)
    done = subprocess.run(["node", "-e", harness, script, path], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [[health, health], 0, 1, said, said]


def test_yep_at_its_own_address_is_told_of_no_path():
    assert 'proxy_set_header X-Forwarded-Prefix "";' in YEP


def test_a_genieacs_that_does_not_run_says_so_and_never_shows_a_bare_502():
    """It can be turned off too, and it starts after its database. Whoever opens its address then reads where to turn it
    on, and gets GenieACS by itself once it answers, asked at an address that needs no sign-in."""
    assert "error_page 502 504 =503 /genieacs-not-running.html;" in GENIEACS
    assert "proxy_intercept_errors" not in NGINX
    where = GENIEACS[GENIEACS.index("location = /genieacs-not-running.html {"):]
    where = where[:where.index("}")]
    for line in ("internal;", "root /usr/share/ai-manager-shell;", 'add_header Cache-Control "no-store" always;'):
        assert line in where, line
    page = (APP / "rootfs/usr/share/ai-manager-shell/genieacs-not-running.html").read_text(encoding="utf-8")
    assert "<h1>GenieACS is not running</h1>" in page and "go to About and use the switch under Features" in page
    assert 'fetch("/init", { cache: "no-store" })' in page and 'http-equiv="refresh"' not in page
    assert not re.search(r'(?:src|href)=', page), "nothing else answers on that port meanwhile"


def test_yep_is_fronted_with_https_on_both_families_and_plain_http_goes_to_https():
    assert "listen 3400 ssl;" in YEP and "listen [::]:3400 ssl;" in YEP
    assert "error_page 497 =301 https://$http_host$request_uri;" in YEP
    assert "ssl_certificate /data/tls/cert.pem;" in YEP and "ssl_certificate_key /data/tls/key.pem;" in YEP
    assert "ssl_protocols TLSv1.2 TLSv1.3;" in YEP
    assert "Strict-Transport-Security" not in NGINX


def test_yep_is_proxied_to_the_port_the_image_declares_with_the_upgrade_headers():
    fronted = CONTAINER["fronted"]
    assert fronted["3400"] == 3402
    assert f"proxy_pass http://127.0.0.1:{fronted['3400']};" in YEP
    # the container's own port is the one the app publishes, the loopback one is not published
    assert f"{fronted['3400']}/tcp" not in CONFIG["ports"]
    for line in ("proxy_http_version 1.1;", "proxy_set_header Upgrade $http_upgrade;",
                 "proxy_set_header Connection $connection_upgrade;", "proxy_set_header Host $http_host;",
                 "proxy_set_header X-Forwarded-Proto https;", "proxy_read_timeout 1d;", "client_max_body_size 100m;"):
        assert line in YEP, line
    assert "map $http_upgrade $connection_upgrade" in NGINX


def test_genieacs_is_fronted_with_https_on_both_families_and_plain_http_goes_to_https():
    assert "listen 3000 ssl;" in GENIEACS and "listen [::]:3000 ssl;" in GENIEACS
    assert "error_page 497 =301 https://$http_host$request_uri;" in GENIEACS
    assert "ssl_certificate /data/tls/cert.pem;" in GENIEACS and "ssl_certificate_key /data/tls/key.pem;" in GENIEACS
    assert "ssl_protocols TLSv1.2 TLSv1.3;" in GENIEACS
    assert "Strict-Transport-Security" not in NGINX


def test_genieacs_is_proxied_to_the_port_the_image_declares_and_the_devices_ports_are_not_fronted():
    fronted = CONTAINER["fronted"]
    assert fronted == {"3400": 3402, "3000": 3001}
    assert f"proxy_pass http://127.0.0.1:{fronted['3000']};" in GENIEACS
    assert f"{fronted['3000']}/tcp" not in CONFIG["ports"]
    for line in ("proxy_http_version 1.1;", "proxy_set_header Upgrade $http_upgrade;",
                 "proxy_set_header Connection $connection_upgrade;", "proxy_set_header Host $http_host;",
                 "proxy_set_header X-Forwarded-Proto https;", "proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
                 "proxy_read_timeout 1d;", "proxy_send_timeout 1d;", "client_max_body_size 1g;"):
        assert line in GENIEACS, line
    assert "listen 7547" not in NGINX and "listen 7567" not in NGINX
    assert "7547" not in CONTAINER["fronted"] and "7567" not in CONTAINER["fronted"]


def test_only_a_restore_upload_may_be_large():
    assert NGINX.count("client_max_body_size 1m;") == 1
    assert NGINX.count("client_max_body_size 100m;") == 2  # Yep Anywhere's uploads, at its port and in the Chat tab
    assert NGINX.count("client_max_body_size 1g;") == 1  # GenieACS's firmware uploads
    assert NGINX.count("client_max_body_size 2100m;") == 2
    assert NGINX.count("location ~ ^/admin/backup/[^/]+/plan$") == 2
    assert NGINX.count("proxy_request_buffering off;") == 2


def _tracked_files():
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout.split("\n")
    return [ROOT / p for p in out if p and (ROOT / p).is_file()]


#: The names this repository must not hold, one per line, in a file on the machine of the person who keeps it. Nothing
#: made from them is written here: the digest of a short word gives the word to anyone who guesses. A name is one or two
#: words joined with "-", whatever stands between them in a text, or a /regular expression/ that a whole word matches.
#: What follows it on its line is for AI Manager's own repository, whose tests read the same list.
PRIVATE_NAMES = Path.home() / ".config" / "ai-manager" / "private-names.txt"


def _names_in(text, names):
    found = set()
    for line in text.lower().splitlines():
        words = re.findall(r"[a-z0-9]+", line)
        whole = {*words, *map("".join, zip(words, words[1:]))}
        found.update(name for name in names if (
            any(re.fullmatch(name.strip("/"), word) for word in words) if name.startswith("/")
            else name.replace("-", "") in whole))
    return found


def test_a_name_is_found_whatever_stands_between_its_words():
    names = ["alpha", "beta-gamma", "/xyz[a-z]*[0-9]+/"]
    for text in ("a beta-gamma", "BETA_GAMMA=1", "beta.gamma", "beta/gamma", "beta gamma", "betagamma"):
        assert _names_in(text, names) == {"beta-gamma"}, text
    for text in ("user=xyz0077,", "xyzhost12-share", "/home/XYZ9"):
        assert _names_in(text, names) == {"/xyz[a-z]*[0-9]+/"}, text
    assert _names_in("alphabet betagammas xyz\nbeta\ngamma", names) == set()


def test_no_private_name():
    if not PRIVATE_NAMES.is_file():
        pytest.skip(f"this machine has no list of private names, {PRIVATE_NAMES}")
    names = [line.split()[0] for line in PRIVATE_NAMES.read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.startswith("#")]
    hits = []
    for path in _tracked_files():
        name = str(path.relative_to(ROOT))
        text = "" if path.suffix in (".png", ".ico", ".webp") else path.read_text(encoding="utf-8", errors="replace")
        hits += [f"{name}: {held}" for held in sorted(_names_in(name + "\n" + text, names))]
    assert hits == []


def test_no_invisible_characters():
    hits = [str(p.relative_to(ROOT)) for p in _tracked_files()
            if p.suffix not in (".png", ".ico") and INVISIBLE.search(p.read_text(encoding="utf-8", errors="replace"))]
    assert hits == []


def test_the_services():
    rc = APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d"
    assert {p.name for p in rc.iterdir()} == {"ai-manager", "init-ai-manager", "nginx", "supervisor-door", "ttyd",
                                             "user"}
    assert (rc / "init-ai-manager" / "type").read_text(encoding="utf-8").strip() == "oneshot"
    assert (rc / "ai-manager" / "type").read_text(encoding="utf-8").strip() == "longrun"
    # Home Assistant's base images set no limit for starting the services: the oneshot has no timeout file
    assert not list(rc.glob("*/timeout-*"))
    init = (rc / "init-ai-manager" / "run").read_text(encoding="utf-8")
    assert init.startswith("#!/command/with-contenv bash") and "aim_boot.py" in init
    run = (rc / "ai-manager" / "run").read_text(encoding="utf-8")
    assert "runuser -u agent -- env -i" in run and "HOME=/data/home" in run
    assert run.rstrip().endswith("system service run") and "with-contenv" not in run and "SUPERVISOR" not in run
    for name in ("ai-manager", "nginx", "ttyd"):
        assert (rc / name / "dependencies.d" / "init-ai-manager").exists(), name
        assert (rc / "user" / "contents.d" / name).exists(), name


def test_the_door_to_the_supervisor():
    s6 = APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d"
    door = s6 / "supervisor-door"
    assert (door / "type").read_text(encoding="utf-8").strip() == "longrun"
    assert (door / "dependencies.d" / "base").exists() and (s6 / "user" / "contents.d" / "supervisor-door").exists()
    # The boot asks the Supervisor first thing: the door is open, or has given up, before it runs.
    assert (s6 / "init-ai-manager" / "dependencies.d" / "supervisor-door").exists()
    assert (door / "notification-fd").read_text(encoding="utf-8").strip() == "3"
    run = (door / "run").read_text(encoding="utf-8")
    assert run.startswith("#!/command/with-contenv bash") and "exec nginx" in run and "sleep 15" in run
    finish = (door / "finish").read_text(encoding="utf-8")
    assert 'kill -9 -- "-$4"' in finish and "aim_door.py close" in finish
    for script in (door / "run", door / "finish"):
        assert os.access(script, os.X_OK), script.name
    conf = (APP / "rootfs" / "etc" / "nginx" / "supervisor-door.conf").read_text(encoding="utf-8")
    # Nothing of one start in the file every start shares, and no log that would note who called what.
    assert "include /run/ai-manager-door/ways.conf;" in conf and "Bearer" not in conf and "access_log off;" in conf
    for folder in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi"):
        assert f"{folder}_temp_path /run/ai-manager-door/" in conf, folder
    assert '"$(dirname "$0")/smoke_door.sh" "$image"' in (ROOT / "tests" / "smoke_image.sh").read_text(encoding="utf-8")


def test_the_command_runs_the_checkout_as_the_agent():
    command = (APP / "rootfs" / "usr" / "bin" / "ai-manager").read_text(encoding="utf-8")
    assert "/data/app/ai-manager/ai-manager" in command and "runuser -u agent -- env -i" in command
    assert "tmux -u new-session -A -s ai-manager" in command and "/data/workspace/homeassistant" in command


def test_the_image_is_thin():
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    code = "\n".join(line for line in dockerfile.splitlines() if not line.lstrip().startswith("#"))
    # What AI Manager installs and updates itself stays out of the image.
    for dropped in ("nodejs.org", "astral-sh/uv", "texlive", "pandoc", "ripgrep"):
        assert dropped not in code, dropped
    # The browser kindly-web-search drives and the tools the agents use stay in.
    for kept in ("git", "curl", "sudo", "python3-yaml", "python3-cryptography", "openssh-client", "nginx", "tmux",
                 "chromium", "ffmpeg", "imagemagick", "exiftool", "poppler-utils",
                 "TTYD_VERSION", "GH_VERSION"):
        assert kept in dockerfile, kept


BASE_SOURCES = """Types: deb
URIs: http://deb.debian.org/debian
Suites: trixie trixie-updates
Components: main

Types: deb
URIs: http://deb.debian.org/debian-security
Suites: trixie-security
Components: main
"""
BASE_EXCLUDES = "path-exclude /usr/share/doc/*\npath-exclude /usr/share/man/*\n"


@pytest.mark.parametrize("sources, excludes, builds", [
    (BASE_SOURCES, BASE_EXCLUDES, True),
    (BASE_SOURCES.replace("Components: main", "Components: main contrib", 1), BASE_EXCLUDES, False),
    (BASE_SOURCES.split("\n\n")[0], BASE_EXCLUDES, False),
    (None, BASE_EXCLUDES, False),
    (BASE_SOURCES, None, False),
    (BASE_SOURCES, "path-exclude /usr/share/info/*\n", False),
], ids=["today's base", "other parts of Debian", "one block", "no sources file", "no file of dpkg", "another file of dpkg"])
def test_the_image_offers_all_of_debian_and_whole_packages(tmp_path, sources, excludes, builds):
    """Runs the Dockerfile's step on the two files of the base image. It comes after the image's own packages, so the
    image stays as small as it was, and a base image that looks different stops the build."""
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    before, after = dockerfile.split("# All of Debian")
    assert "apt-get install" in before and "apt-get install" not in after
    step = after.split("\nRUN ")[1].split("\n\n")[0].replace("\\\n", " ")
    listed, excluded = tmp_path / "debian.sources", tmp_path / "docker"
    step = step.replace("/etc/apt/sources.list.d/debian.sources", str(listed))
    step = step.replace("/etc/dpkg/dpkg.cfg.d/docker", str(excluded))
    for path, text in ((listed, sources), (excluded, excludes)):
        if text is not None:
            path.write_text(text, encoding="utf-8")
    done = subprocess.run(["bash", "-o", "pipefail", "-c", step], capture_output=True, check=False)
    assert (done.returncode == 0) == builds, done.stderr
    if builds:
        assert listed.read_text(encoding="utf-8").count("Components: main contrib non-free non-free-firmware\n") == 2
        assert not excluded.exists()


def test_the_image_holds_no_copy_of_the_engine():
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    code = "\n".join(line for line in dockerfile.splitlines() if not line.lstrip().startswith("#"))
    assert "ai-manager-service" not in code and "git clone" not in code and "bundle" not in code


@pytest.mark.parametrize("named, builds", [
    (None, True), ("0123456789abcdef" * 2 + "01234567\n", True), ("main\n", False), ("", False), ("0" * 39, False),
    ("0" * 41, False), ("0" * 40 + "\nmore\n", False)])
def test_the_image_refuses_a_commit_file_that_names_no_commit(tmp_path, named, builds):
    """Runs the Dockerfile's step in a folder of its own. An image built by hand has no such file."""
    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    copy = "\nCOPY config.yaml service.commit* /usr/lib/ai-manager/\nRUN "
    assert copy + "cd /usr/lib/ai-manager " in dockerfile
    step = dockerfile.split(copy)[1].split("\n\n")[0].replace("/usr/lib/ai-manager", str(tmp_path))
    if named is not None:
        (tmp_path / "service.commit").write_text(named, encoding="utf-8")
    done = subprocess.run(["bash", "-o", "pipefail", "-c", step.replace("\\\n", " ")], capture_output=True, check=False)
    assert (done.returncode == 0) == builds
