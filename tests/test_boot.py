"""The boot step, run in temporary folders: no network, no root, no GitHub. A folder on the disk stands for the engine's
repository, and a stand-in `ssh` on the PATH for GitHub's answers."""

import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

BOOT_FILE = Path(__file__).resolve().parents[1] / "ai_manager" / "rootfs" / "usr" / "lib" / "ai-manager-boot" / "aim_boot.py"
spec = importlib.util.spec_from_file_location("aim_boot", BOOT_FILE)
aim_boot = importlib.util.module_from_spec(spec)
sys.modules["aim_boot"] = aim_boot
spec.loader.exec_module(aim_boot)

GIT = ["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid", "-c", "init.defaultBranch=main"]


def git(*args, cwd=None):
    return subprocess.run([*GIT, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def commit(repo: Path, contract: int, note: str) -> str:
    (repo / "container-contract").write_text(f"{contract}\n", encoding="utf-8")
    (repo / "note.txt").write_text(note, encoding="utf-8")
    git("add", "-A", cwd=repo)
    git("commit", "-q", "-m", note, cwd=repo)
    return git("rev-parse", "HEAD", cwd=repo)


#: A made-up AI Manager key: 32 bytes of ones and, for a change of key, of twos.
KEY = "aim_" + base64.urlsafe_b64encode(bytes([1]) * 32).decode().rstrip("=")
OTHER_KEY = "aim_" + base64.urlsafe_b64encode(bytes([2]) * 32).decode().rstrip("=")


@pytest.fixture(autouse=True)
def _git_home(tmp_path, monkeypatch):
    monkeypatch.delenv("GIT_SSH_COMMAND", raising=False)
    monkeypatch.delenv("GIT_SSH", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "gh"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)


#: Where the boots of a test ask about the GitHub token: the stand-in of the fixture `api`.
API = {}


@pytest.fixture(autouse=True)
def api(monkeypatch):
    """GitHub's interface on this machine. *user* is the status of GET /user and *scopes* its X-OAuth-Scopes header,
    missing with None. *repos* and *keys* are the statuses of the two empty questions, *house* that of the account's
    my-house, *says* the message of a refusal. A classic token with every right and no my-house yet, unless a test says
    otherwise."""
    said = SimpleNamespace(user=200, scopes="repo, read:org, admin:public_key", repos=422, keys=422, house=404,
                           says="Resource not accessible by personal access token", asked=[], headers=[])

    class Handler(BaseHTTPRequestHandler):
        def answer(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
            said.asked.append((self.command, self.path, body))
            said.headers.append(dict(self.headers))
            status = {"/user": said.user, "/user/repos": said.repos, "/user/keys": said.keys,
                      "/repos/somebody/my-house": said.house}[self.path]
            self.send_response(status)
            if self.path == "/user" and said.scopes is not None:
                self.send_header("X-OAuth-Scopes", said.scopes)
            text = json.dumps({"message": said.says} if status == 403 else {"login": "somebody"}).encode()
            self.send_header("Content-Length", str(len(text)))
            self.end_headers()
            self.wfile.write(text)

        do_GET = do_POST = answer

        def log_message(self, *_args):
            pass

    for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    said.address = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setitem(API, "address", said.address)
    yield said
    server.shutdown()
    server.server_close()


@pytest.fixture
def service(tmp_path):
    """A service repository with two commits, and a launcher that records what `app boot` is given."""
    repo = tmp_path / "service"
    repo.mkdir()
    git("init", "-q", "-b", "main", cwd=repo)
    launcher = repo / "ai-manager"
    launcher.write_text('#!/bin/sh\ncat > "$AIM_TEST_STDIN"\necho "$@" > "$AIM_TEST_ARGS"\nexit "${AIM_TEST_EXIT:-0}"\n',
                        encoding="utf-8")
    launcher.chmod(0o755)
    first = commit(repo, 4, "first")
    second = commit(repo, 4, "second")
    return repo, first, second


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """The boot's own time, which only its waits move: how long a git or a call takes on this machine says nothing.
    The list holds every wait."""
    waits: list[float] = []
    monkeypatch.setattr(aim_boot, "time", SimpleNamespace(monotonic=lambda: sum(waits), sleep=waits.append,
                                                          strftime=time.strftime))
    return waits


def make_boot(tmp_path, service, rev=None, contract=4) -> aim_boot.Boot:
    """A boot whose image was tested with the commit *rev*, or names none when *rev* is empty."""
    repo, first, second = service
    data = tmp_path / "data"
    data.mkdir(exist_ok=True)
    container = tmp_path / "container.json"
    container.write_text(json.dumps({"version": "0.5.0", "contract": contract}), encoding="utf-8")
    skel = tmp_path / "skel"
    skel.mkdir(exist_ok=True)
    (skel / ".bashrc").write_text('# skel\nif [ "$color_prompt" = yes ]; then PS1="\\u@\\h"; fi\ncolor_prompt=yes\n',
                                  encoding="utf-8")
    (skel / ".profile").write_text("# profile\n", encoding="utf-8")
    named = tmp_path / "service.commit"
    named.unlink(missing_ok=True)
    if rev != "":
        named.write_text((rev or second) + "\n", encoding="utf-8")
    # The two addresses are the same folder under two names, so a test sees which one was taken.
    over_ssh = tmp_path / "over-ssh"
    if not over_ssh.is_symlink():
        over_ssh.symlink_to(repo)
    lines: list[str] = []
    # Protection mode is off: the Supervisor has mounted Docker's socket.
    socket = tmp_path / "docker.sock"
    socket.touch()
    boot = aim_boot.Boot(data=data, service_commit=named, service_https=str(repo), service_ssh=str(over_ssh),
                         github_api=API["address"], container_file=container, skel=skel, docker_socket=socket,
                         log=lines.append, show=lines.append)
    boot.lines = lines
    return boot


def head(path: Path) -> str:
    return git("rev-parse", "HEAD", cwd=path)


# the layout ----------------------------------------------------------------------------------------------------

def test_the_layout_and_the_claude_link(tmp_path, service):
    boot = make_boot(tmp_path, service)
    boot.layout()
    # genieacs: the engine runs GenieACS as the agent user, which cannot make a folder in /data itself.
    for name in ("home", "claude", "workspace", "app", "genieacs"):
        assert (boot.data / name).is_dir()
    assert (boot.home / ".claude").is_symlink() and os.readlink(boot.home / ".claude") == str(boot.claude)
    boot.layout()  # a second start changes nothing
    assert os.readlink(boot.home / ".claude") == str(boot.claude)


def test_a_real_claude_folder_of_0_4_moves_to_data_claude(tmp_path, service):
    boot = make_boot(tmp_path, service)
    (boot.home / ".claude").mkdir(parents=True)
    (boot.home / ".claude" / ".credentials.json").write_text("{}", encoding="utf-8")
    boot.claude.mkdir()
    (boot.claude / "settings.json").write_text("{}", encoding="utf-8")
    boot.layout()
    assert (boot.home / ".claude").is_symlink()
    assert (boot.claude / ".credentials.json").is_file() and (boot.claude / "settings.json").is_file()


def test_a_claude_file_that_exists_on_both_sides_is_set_aside_not_lost(tmp_path, service):
    boot = make_boot(tmp_path, service)
    (boot.home / ".claude").mkdir(parents=True)
    (boot.home / ".claude" / "settings.json").write_text("old", encoding="utf-8")
    boot.claude.mkdir()
    (boot.claude / "settings.json").write_text("new", encoding="utf-8")
    boot.layout()
    assert (boot.claude / "settings.json").read_text(encoding="utf-8") == "new"
    assert (boot.home / ".claude.from-0.4" / "settings.json").read_text(encoding="utf-8") == "old"


def test_the_old_files_go_and_the_agents_work_stays(tmp_path, service):
    boot = make_boot(tmp_path, service)
    for rel in ("app/releases/abc", "tools/bin", "servers/x", "logs", "state/stash.vault", "agents"):
        (boot.data / rel).mkdir(parents=True, exist_ok=True)
    (boot.data / "app" / "current").symlink_to(boot.data / "app" / "releases" / "abc")
    (boot.data / "app" / "previous").symlink_to(boot.data / "app" / "releases" / "abc")
    (boot.data / "home" / ".config" / "ai-manager").mkdir(parents=True)
    (boot.data / "home" / ".config" / "ai-manager" / "env.sh").write_text("export X=1\n", encoding="utf-8")
    keep = ["home/.ssh/id_ed25519", "claude/.credentials.json", "workspace/homeassistant/AGENTS.md", "options.json",
            "tls/cert.pem", "app/ai-manager/ai-manager"]
    for rel in keep:
        (boot.data / rel).parent.mkdir(parents=True, exist_ok=True)
        (boot.data / rel).write_text("x", encoding="utf-8")
    (boot.data / "sources").mkdir()
    full = boot.data / "agents"
    (full / "kept").write_text("x", encoding="utf-8")
    gone = boot.forget_old()
    for rel in ("app/releases", "app/current", "app/previous", "tools", "servers", "logs", "state",
                "home/.config/ai-manager/env.sh", "sources"):
        assert rel in gone and not (boot.data / rel).exists() and not (boot.data / rel).is_symlink(), rel
    assert (full / "kept").exists()  # a folder with something in it stays
    for rel in keep:
        assert (boot.data / rel).exists(), rel
    assert boot.forget_old() == []


# the checkout --------------------------------------------------------------------------------------------------

def configured(path: Path, name: str) -> str:
    return subprocess.run([*GIT, "config", "--local", "--get", name], cwd=path, capture_output=True,
                          text=True).stdout.strip()


def test_the_first_start_without_a_key_clones_over_https_at_the_images_commit(tmp_path, service):
    repo, first, second = service
    boot = make_boot(tmp_path, service, rev=first)
    boot.app.mkdir(parents=True)
    assert boot.prepare_checkout() == "seeded"
    assert head(boot.checkout) == first
    assert git("remote", "get-url", "origin", cwd=boot.checkout) == boot.service_https
    assert configured(boot.checkout, "core.sshCommand") == ""
    # main keeps following the repository's main, so the engine's updates find it
    assert git("symbolic-ref", "--short", "HEAD", cwd=boot.checkout) == "main"
    assert git("rev-parse", "--abbrev-ref", "main@{upstream}", cwd=boot.checkout) == "origin/main"
    assert git("status", "--porcelain", cwd=boot.checkout) == ""
    assert (boot.checkout / "ai-manager").is_file()
    assert not (boot.app / ".ai-manager.new").exists()
    assert f"at {first[:12]}" in boot.lines[-1]
    assert boot.prepare_checkout() == "current"


@pytest.mark.parametrize("named", ["", "0" * 40])
@pytest.mark.parametrize("tested", [True, False])
def test_without_the_images_commit_a_new_install_starts_at_stable_else_main(tmp_path, service, named, tested):
    repo, first, second = service
    if tested:
        git("branch", "stable", first, cwd=repo)
    boot = make_boot(tmp_path, service, rev=named)
    boot.app.mkdir(parents=True)
    assert boot.prepare_checkout() == "seeded"
    assert head(boot.checkout) == (first if tested else second)
    assert git("rev-parse", "--abbrev-ref", "main@{upstream}", cwd=boot.checkout) == "origin/main"


def test_an_image_that_names_no_commit_leaves_a_checkout_as_it_is(tmp_path, service):
    repo, first, second = service
    old = make_boot(tmp_path, service, rev=first)
    old.app.mkdir(parents=True)
    old.prepare_checkout()
    assert make_boot(tmp_path, service, rev="").prepare_checkout() == "current"
    assert head(old.checkout) == first


@pytest.mark.parametrize("text", ["", "main\n", "0" * 39, "0" * 41, "G" * 40, "0" * 40 + "\n" + "1" * 40])
def test_what_is_not_a_commit_name_is_no_commit(tmp_path, text):
    boot = aim_boot.Boot(service_commit=tmp_path / "service.commit")
    assert boot.image_commit() == ""
    boot.service_commit.write_text(text, encoding="utf-8")
    assert boot.image_commit() == ""
    boot.service_commit.write_text("a1" * 20 + "\n", encoding="utf-8")
    assert boot.image_commit() == "a1" * 20


def test_the_real_addresses_and_waits_are_the_defaults():
    boot = aim_boot.Boot()
    assert boot.service_https == "https://github.com/Vecchete/ai-manager-service.git"
    assert boot.service_ssh == "ssh://git@ssh.github.com:443/Vecchete/ai-manager-service.git"
    assert (boot.retry_every, boot.retry_for) == (10, 120)
    assert boot.service_commit == Path("/usr/lib/ai-manager/service.commit")


def test_a_commit_the_checkout_does_not_have_is_fetched_and_it_moves_forward(tmp_path, service):
    repo, first, second = service
    boot = make_boot(tmp_path, service)
    boot.app.mkdir(parents=True)
    boot.prepare_checkout()
    third = commit(repo, 4, "third")
    new = make_boot(tmp_path, service, rev=third)
    assert new.prepare_checkout() == "fast-forwarded"
    assert head(new.checkout) == third
    assert git("rev-parse", "refs/aim-image/main", cwd=new.checkout) == third


@pytest.mark.parametrize("gone", [True, False])
def test_a_fetch_that_fails_leaves_the_checkout_and_the_start_goes_on(tmp_path, service, gone):
    repo, first, second = service
    boot = make_boot(tmp_path, service)
    boot.app.mkdir(parents=True)
    boot.prepare_checkout()
    new = make_boot(tmp_path, service, rev="0" * 40)
    if gone:
        new.service_https = str(tmp_path / "nowhere")
    assert new.prepare_checkout() == "not fetched"
    assert head(new.checkout) == second
    said, = new.lines
    assert "could not be fetched, the checkout stays as it is" in said
    assert ("nowhere" if gone else "main does not have it") in said


def test_a_checkout_behind_the_image_moves_forward(tmp_path, service):
    repo, first, second = service
    old = make_boot(tmp_path, service, rev=first)
    old.app.mkdir(parents=True)
    assert old.prepare_checkout() == "seeded" and head(old.checkout) == first
    new = make_boot(tmp_path, service, rev=second)
    assert new.prepare_checkout() == "fast-forwarded"
    assert head(new.checkout) == second


def test_a_version_that_did_not_work_here_is_not_brought_back(tmp_path, service):
    repo, first, second = service
    old = make_boot(tmp_path, service, rev=first)
    old.app.mkdir(parents=True)
    old.prepare_checkout()
    old.engine_state.mkdir(parents=True)
    (old.engine_state / "update-bad").write_text(f"{'0' * 40}\n{second}\n", encoding="utf-8")
    new = make_boot(tmp_path, service, rev=second)
    assert new.prepare_checkout() == "taken back before"
    assert head(new.checkout) == first and second[:12] in new.lines[-1]


def test_a_move_by_the_image_is_judged_like_an_update(tmp_path, service):
    """The run script starts the watcher's copy when there is a trial. It is the copy from before the move, and of two
    moves in a row the way back leads to where the first one started."""
    repo, first, second = service
    library = repo / "src" / "scripts" / "lib"
    library.mkdir(parents=True)
    commits = []
    for number in (1, 2, 3):
        for name in aim_boot.WATCHER:
            (library / name).write_text(f'[ "$1" = "watch" ]  # {number}\n', encoding="utf-8")
        commits.append(commit(repo, 4, f"with a watcher {number}"))
    boot = make_boot(tmp_path, service, rev=commits[0])
    boot.app.mkdir(parents=True)
    boot.engine_state.mkdir(parents=True)
    boot.prepare_checkout()
    for target in commits[1:]:
        assert make_boot(tmp_path, service, rev=target).prepare_checkout() == "fast-forwarded"
        trial = (boot.engine_state / "update-trial").read_text(encoding="utf-8")
        assert trial == f"{commits[0]} {target} 1 http://127.0.0.1:8766\n"
        kept = {file.name: file.read_text(encoding="utf-8") for file in (boot.engine_state / "update-watch").iterdir()}
        assert set(kept) == set(aim_boot.WATCHER) and all(text.endswith("# 1\n") for text in kept.values())


def test_an_engine_from_before_the_watcher_moves_without_a_trial(tmp_path, service):
    repo, first, second = service
    boot = make_boot(tmp_path, service, rev=first)
    boot.app.mkdir(parents=True)
    boot.engine_state.mkdir(parents=True)
    boot.prepare_checkout()
    assert make_boot(tmp_path, service, rev=second).prepare_checkout() == "fast-forwarded"
    assert not list(boot.engine_state.iterdir())


def test_a_checkout_with_unsaved_changes_is_not_moved(tmp_path, service):
    repo, first, second = service
    old = make_boot(tmp_path, service, rev=first)
    old.app.mkdir(parents=True)
    old.prepare_checkout()
    (old.checkout / "note.txt").write_text("my change", encoding="utf-8")
    new = make_boot(tmp_path, service, rev=second)
    assert new.prepare_checkout() == "left"
    assert head(new.checkout) == first
    assert (new.checkout / "note.txt").read_text(encoding="utf-8") == "my change"


def test_a_checkout_ahead_of_the_image_stays(tmp_path, service):
    repo, first, second = service
    boot = make_boot(tmp_path, service, rev=first)
    boot.app.mkdir(parents=True)
    boot.prepare_checkout()
    # the engine updated itself past the image
    git("fetch", "-q", str(repo), "main", cwd=boot.checkout)
    git("merge", "-q", "--ff-only", "FETCH_HEAD", cwd=boot.checkout)
    assert boot.prepare_checkout() == "current"
    assert head(boot.checkout) == second


def test_a_checkout_that_needs_more_than_the_image_offers_is_saved_and_reset(tmp_path, service):
    repo, first, second = service
    boot = make_boot(tmp_path, service, rev=first, contract=4)
    boot.app.mkdir(parents=True)
    boot.prepare_checkout()
    git("fetch", "-q", str(repo), "main", cwd=boot.checkout)
    git("merge", "-q", "--ff-only", "FETCH_HEAD", cwd=boot.checkout)
    (boot.checkout / "container-contract").write_text("5\n", encoding="utf-8")
    git("commit", "-q", "-am", "needs 5", cwd=boot.checkout)
    needing = head(boot.checkout)
    (boot.checkout / "scratch.txt").write_text("unsaved", encoding="utf-8")
    assert boot.prepare_checkout() == "reset"
    assert head(boot.checkout) == first
    saved = [b for b in git("branch", "--list", "saved/*", "--format=%(refname:short)", cwd=boot.checkout).split("\n") if b]
    assert len(saved) == 1 and git("rev-parse", saved[0], cwd=boot.checkout) == needing
    assert git("stash", "list", cwd=boot.checkout)  # the unsaved file was stashed
    assert any("reset to the image's" in line and saved[0] in line for line in boot.lines)
    assert not (boot.checkout / "scratch.txt").exists()


def test_a_broken_checkout_is_set_aside_and_seeded_again(tmp_path, service):
    boot = make_boot(tmp_path, service)
    (boot.checkout / ".git").mkdir(parents=True)
    assert boot.prepare_checkout() == "seeded"
    assert head(boot.checkout) == service[2]
    assert any(p.name.startswith("ai-manager.broken-") for p in boot.app.iterdir())


# what a power cut leaves ---------------------------------------------------------------------------------------

def installed(tmp_path, service, rev=None) -> aim_boot.Boot:
    """An install that ran before, at the image's commit."""
    boot = make_boot(tmp_path, service, rev=rev)
    boot.app.mkdir(parents=True)
    assert boot.prepare_checkout() == "seeded"
    boot.lines.clear()
    return boot


def files(boot) -> dict:
    return {path.name: path.read_bytes() for path in boot.checkout.iterdir() if path.is_file()}


def empty_objects(boot, *names: str) -> None:
    """Objects of git without a byte, its newest commit and folder when none is named: it does not write them to the disk
    at once. A clone of a folder shares the files of its objects, so each is taken away and made again."""
    for name in names or git("rev-parse", "HEAD", "HEAD^{tree}", cwd=boot.checkout).split():
        file = boot.checkout / ".git" / "objects" / name[:2] / name[2:]
        file.unlink()
        file.touch()


def test_files_without_a_byte_come_back_and_a_change_stays(tmp_path, service):
    boot = installed(tmp_path, service)
    whole = files(boot)
    (boot.checkout / "ai-manager").write_bytes(b"")
    (boot.checkout / "container-contract").unlink()
    (boot.checkout / "note.txt").write_text("my change", encoding="utf-8")
    boot.prepare_checkout()
    assert files(boot) == {**whole, "note.txt": b"my change"}
    assert os.access(boot.checkout / "ai-manager", os.X_OK)
    assert boot.lines == ["2 files of AI Manager had no content any more, as a power cut leaves them. They are back"]
    boot.lines.clear()
    boot.prepare_checkout()
    assert boot.lines == [] and files(boot)["note.txt"] == b"my change"


def test_an_install_with_lost_files_follows_the_image_again(tmp_path, service):
    repo, first, second = service
    old = installed(tmp_path, service, rev=first)
    (old.checkout / "note.txt").write_bytes(b"")
    new = make_boot(tmp_path, service, rev=second)
    assert new.prepare_checkout() == "fast-forwarded"
    assert head(new.checkout) == second and git("status", "--porcelain", cwd=new.checkout) == ""


@pytest.mark.parametrize("damage", ["empty", "cut", "zeros", "gone"])
def test_a_damaged_index_is_made_again(tmp_path, service, damage):
    boot = installed(tmp_path, service)
    index, whole = boot.checkout / ".git" / "index", files(boot)
    data = index.read_bytes()
    index.write_bytes({"empty": b"", "cut": data[:-30], "zeros": bytes(len(data)), "gone": b""}[damage])
    if damage == "gone":
        index.unlink()
    (boot.checkout / "ai-manager").write_bytes(b"")
    assert boot.prepare_checkout() == "current"
    assert files(boot) == whole and git("status", "--porcelain", cwd=boot.checkout) == ""
    assert not (index.parent / "index.damaged").exists() and not boot.problems


def test_a_damaged_history_is_fetched_again(tmp_path, service):
    boot = installed(tmp_path, service)
    empty_objects(boot)
    assert boot.prepare_checkout() == "seeded"
    assert head(boot.checkout) == service[2] and git("status", "--porcelain", cwd=boot.checkout) == ""


def test_a_damaged_history_stops_no_start_while_github_is_away(tmp_path, service, github):
    """After a power cut the router is often back later than this machine."""
    boot = installed(tmp_path, service)
    whole = files(boot)
    empty_objects(boot)
    boot.service_ssh = boot.service_https = github.address
    github.answer(UNREACHED)
    assert boot.prepare_checkout() == "left"
    assert files(boot) == whole
    assert boot.lines[-1] == "git can't read the history of the checkout. AI Manager starts with the files it has"
    # Once GitHub answers, a start brings a new history.
    github.answer("")
    assert boot.prepare_checkout() == "seeded"


@pytest.mark.parametrize("lost", ["ai-manager", "note.txt"])
def test_without_whole_files_and_without_a_history_it_says_why(tmp_path, service, github, lost):
    boot = installed(tmp_path, service)
    empty_objects(boot)
    (boot.checkout / lost).write_bytes(b"")
    empty_objects(boot, git("hash-object", str(service[0] / lost), cwd=service[0]))
    boot.service_ssh = boot.service_https = github.address
    github.answer(UNREACHED)
    assert boot.prepare_checkout() == "not reached"


def test_files_of_somebody_else_are_no_damage(tmp_path, service):
    boot = installed(tmp_path, service)
    real = boot.git

    def refuses(*args, **kwargs):
        if args[0] in ("status", "rev-parse"):
            return subprocess.CompletedProcess(args, 128, "", "fatal: detected dubious ownership in repository at 'x'\n")
        return real(*args, **kwargs)

    boot.git = refuses
    assert boot.usable_checkout()


def test_a_developers_checkout_is_left_alone(tmp_path, service):
    boot = installed(tmp_path, service)
    (boot.checkout / ".developer").touch()
    (boot.checkout / "note.txt").write_bytes(b"")
    boot.prepare_checkout()
    assert (boot.checkout / "note.txt").read_bytes() == b""


# the AI Manager key --------------------------------------------------------------------------------------------

def with_key(boot, key) -> aim_boot.Boot:
    (boot.data / "options.json").write_text(json.dumps({"ai_manager_key": key}), encoding="utf-8")
    boot.app.mkdir(parents=True, exist_ok=True)
    boot.service_key()
    return boot


def snapshot(folder: Path) -> dict:
    return {path.name: (path.read_bytes() if path.is_file() else b"", path.stat().st_mode & 0o777,
                        path.stat().st_mtime_ns, path.stat().st_ctime_ns) for path in (folder, *folder.iterdir())}


def test_the_key_makes_the_folder_ssh_reads_it_from(tmp_path, service):
    boot = with_key(make_boot(tmp_path, service), f"  {KEY}\n")
    folder = boot.data / "app" / "service-key"
    assert folder.stat().st_mode & 0o777 == 0o700
    assert {p.name: p.stat().st_mode & 0o777 for p in folder.iterdir()} == {"key": 0o600, "known_hosts": 0o644,
                                                                           "ssh": 0o755}
    lines = (folder / "key").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "-----BEGIN PRIVATE KEY-----" and lines[-1] == "-----END PRIVATE KEY-----"
    assert base64.b64decode("".join(lines[1:-1])) == bytes.fromhex("302e020100300506032b657004220420") + bytes([1]) * 32
    hosts = [line.split() for line in (folder / "known_hosts").read_text(encoding="utf-8").splitlines()]
    assert [(host, kind) for host, kind, _key in hosts] == [
        ("[ssh.github.com]:443", kind) for kind in ("ssh-ed25519", "ecdsa-sha2-nistp256", "ssh-rsa")]
    assert (folder / "ssh").read_text(encoding="utf-8") == (
        f"#!/bin/sh\nexec ssh -F /dev/null -i {folder}/key -o IdentitiesOnly=yes -o IdentityAgent=none -o BatchMode=yes "
        "-o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o StrictHostKeyChecking=yes "
        f'-o UserKnownHostsFile={folder}/known_hosts "$@"\n')


@pytest.mark.skipif(not shutil.which("openssl"), reason="openssl is not installed")
def test_the_key_file_is_an_ed25519_private_key(tmp_path, service):
    boot = with_key(make_boot(tmp_path, service), KEY)
    text = subprocess.run(["openssl", "pkey", "-in", str(boot.key_folder / "key"), "-noout", "-text"],
                          capture_output=True, text=True, check=True).stdout
    assert "ED25519 Private-Key" in text


def test_a_second_start_writes_nothing_and_a_new_key_is_written(tmp_path, service):
    boot = with_key(make_boot(tmp_path, service), KEY)
    # Dated back, so that a write shows whatever the clock's grain.
    for path in (boot.key_folder, *boot.key_folder.iterdir()):
        os.utime(path, (0, 0))
    before = snapshot(boot.key_folder)
    boot.service_key()
    assert snapshot(boot.key_folder) == before
    with_key(boot, OTHER_KEY)
    after = snapshot(boot.key_folder)
    assert after["key"][0] != before["key"][0]
    assert after["ssh"] == before["ssh"] and after["known_hosts"] == before["known_hosts"]
    # a mode somebody changed is put right
    (boot.key_folder / "key").chmod(0o644)
    boot.key_folder.chmod(0o755)
    boot.service_key()
    assert (boot.key_folder / "key").stat().st_mode & 0o777 == 0o600 and boot.key_folder.stat().st_mode & 0o777 == 0o700


@pytest.mark.parametrize("key", ["", "   \n\t", None])
def test_an_empty_field_leaves_no_folder(tmp_path, service, key):
    boot = make_boot(tmp_path, service)
    with_key(boot, key)
    assert not boot.key_folder.exists()
    with_key(boot, KEY)
    with_key(boot, key)
    assert not boot.key_folder.exists()


@pytest.mark.parametrize("key", ["aim_short", KEY[:-1], KEY + "A", KEY.replace("aim_", "abc_"), KEY[:-1] + "=",
                                 "ghp_" + "a" * 36])
def test_a_text_that_is_no_key_leaves_the_folder_empty(tmp_path, service, key):
    """The engine tells "no key" from "a key that does not work" by whether the folder is there."""
    boot = make_boot(tmp_path, service)
    with_key(boot, key)
    assert boot.key_folder.stat().st_mode & 0o777 == 0o700 and list(boot.key_folder.iterdir()) == []
    with_key(boot, KEY)
    with_key(boot, key)
    assert boot.key_folder.is_dir() and list(boot.key_folder.iterdir()) == []


def test_white_space_inside_a_key_goes_too(tmp_path, service):
    """A mail program breaks a long line."""
    boot = with_key(make_boot(tmp_path, service), f" {KEY[:20]}\r\n  {KEY[20:30]} \t{KEY[30:]}\n")
    assert boot.key_text() == KEY and (boot.key_folder / "ssh").is_file()


def test_the_key_folder_belongs_to_the_agent_user(tmp_path, service, monkeypatch):
    boot = make_boot(tmp_path, service)
    boot.agent_ids = (os.getuid() + 1, os.getgid() + 1)
    given = []
    monkeypatch.setattr(aim_boot.os, "lchown", lambda path, uid, gid: given.append((Path(path), uid, gid)))
    with_key(boot, KEY)
    assert sorted(given) == sorted((path, *boot.agent_ids) for path in (
        boot.key_folder, *(boot.key_folder / name for name in ("key", "known_hosts", "ssh"))))
    given.clear()
    with_key(boot, "aim_short")
    assert given == [(boot.key_folder, *boot.agent_ids)]


@pytest.fixture
def github(tmp_path, service, monkeypatch):
    """A stand-in `ssh` on the PATH. It writes down how it was called, says what *says* holds as the real one would, or
    serves the engine's repository when that is empty."""
    stubs, calls, says = tmp_path / "stubs", tmp_path / "ssh-calls", tmp_path / "ssh-says"
    stubs.mkdir()
    calls.touch()
    says.touch()
    (stubs / "ssh").write_text(f'#!/bin/sh\necho "$*" >> "{calls}"\n'
                               f'if [ -s "{says}" ]; then cat "{says}" >&2; exit 255; fi\n'
                               f'exec git-upload-pack "{service[0]}"\n', encoding="utf-8")
    (stubs / "ssh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{stubs}{os.pathsep}{os.environ['PATH']}")

    class GitHub:
        address = "ssh://git@example.invalid:443/engine.git"

        def answer(self, text):
            says.write_text(text, encoding="utf-8")

        def calls(self):
            return calls.read_text(encoding="utf-8").splitlines()

    return GitHub()


def test_with_a_key_the_engine_is_cloned_and_fetched_with_it(tmp_path, service, github):
    repo, first, second = service
    boot = make_boot(tmp_path, service)
    boot.service_ssh = github.address
    with_key(boot, KEY)
    assert boot.prepare_checkout() == "seeded"
    assert git("remote", "get-url", "origin", cwd=boot.checkout) == github.address
    assert configured(boot.checkout, "core.sshCommand") == str(boot.key_folder / "ssh")
    assert len(github.calls()) == 1 and f"-i {boot.key_folder}/key " in github.calls()[0]
    # An update of the image fetches with the key too, also from a checkout that was cloned without one.
    git("config", "--unset", "core.sshCommand", cwd=boot.checkout)
    third = commit(repo, 4, "third")
    new = make_boot(tmp_path, service, rev=third)
    new.service_ssh = github.address
    assert new.prepare_checkout() == "fast-forwarded"
    assert len(github.calls()) == 2 and f"-i {new.key_folder}/key " in github.calls()[1]


def test_the_boot_writes_the_key_folder_before_it_fetches(tmp_path, service, github, monkeypatch):
    boot = make_boot(tmp_path, service)
    boot.service_ssh = github.address
    (boot.data / "options.json").write_text(json.dumps({"ai_manager_key": KEY}), encoding="utf-8")
    monkeypatch.setenv("AIM_TEST_STDIN", str(tmp_path / "in"))
    monkeypatch.setenv("AIM_TEST_ARGS", str(tmp_path / "args"))
    fake_supervisor(boot, {}, {})
    assert boot.run("tok") == 0
    assert len(github.calls()) == 1 and (boot.key_folder / "ssh").is_file()
    assert git("remote", "get-url", "origin", cwd=boot.checkout) == github.address


@pytest.fixture
def asks_for_a_login(tmp_path, monkeypatch):
    """GitHub over HTTPS as it answers a stranger: a server on this machine that asks for a login, and in the git
    configuration of the boot's home a helper for its address that writes down that it was asked."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="GitHub"')
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    asked, helper = tmp_path / "helper-asked", tmp_path / "helper"
    helper.write_text(f'#!/bin/sh\necho "$1" >> "{asked}"\n'
                      '[ "$1" = get ] && printf "username=x\\npassword=made-up\\n"\nexit 0\n', encoding="utf-8")
    helper.chmod(0o755)
    home = tmp_path / "data" / "home"
    home.mkdir(parents=True)
    (home / ".gitconfig").write_text(f'[credential "{address}"]\n\thelper = {helper}\n', encoding="utf-8")
    for name in ("GIT_CONFIG_GLOBAL", "XDG_CONFIG_HOME", "GIT_ASKPASS", "SSH_ASKPASS", "http_proxy", "HTTP_PROXY",
                 "all_proxy", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LC_ALL", "C")
    yield SimpleNamespace(address=f"{address}/engine.git", asked=asked)
    server.shutdown()
    server.server_close()


def test_the_github_token_is_never_asked_for_to_clone_the_engine(tmp_path, service, asks_for_a_login):
    boot = make_boot(tmp_path, service)
    boot.service_https = asks_for_a_login.address
    boot.app.mkdir(parents=True)
    assert boot.prepare_checkout() == "no key"
    assert not asks_for_a_login.asked.exists() and not boot.checkout.exists()


def test_the_github_token_is_never_asked_for_to_fetch_the_engine(tmp_path, service, asks_for_a_login):
    repo, first, second = service
    old = make_boot(tmp_path, service)
    old.app.mkdir(parents=True)
    old.prepare_checkout()
    # A checkout of an earlier version has no word about helpers in its own configuration.
    subprocess.run([*GIT, "config", "--unset-all", "credential.helper"], cwd=old.checkout, check=False)
    boot = make_boot(tmp_path, service, rev=commit(repo, 4, "third"))
    boot.service_https = asks_for_a_login.address
    assert boot.prepare_checkout() == "not fetched"
    assert boot.image_fetch == "refused" and not asks_for_a_login.asked.exists()


def refused_boot(tmp_path, service, github, key, says):
    """A new install whose engine GitHub does not give: the whole boot, with a Home Assistant that listens."""
    boot = make_boot(tmp_path, service)
    boot.service_ssh = boot.service_https = github.address
    (boot.data / "options.json").write_text(json.dumps({"ai_manager_key": key, "github_token": "ghp_x"}), encoding="utf-8")
    github.answer(says)
    boot.asked = []

    def call(path, token, post=None):
        boot.asked.append((path, post))
        return {"slug": "abc_ai_manager"}

    boot.supervisor = call
    boot.app_boot = lambda _payload: pytest.fail("`app boot` ran")
    return boot


ADDS = ("fatal: Could not read from remote repository.\n\nPlease make sure you have the correct access rights\n"
        "and the repository exists.\n")
NO_KEY_SAYS = "ERROR: Repository not found.\n"
DENIED = "git@ssh.github.com: Permission denied (publickey).\n"
UNREACHED = "ssh: Could not resolve hostname ssh.github.com: Temporary failure in name resolution\n"


NO_KEY_OPENS = "The app downloads AI Manager with your **AI Manager key**, and there is none yet."
REFUSED_OPENS = "Your **AI Manager key** does not work. A character of it is wrong, or it is no longer valid."


@pytest.mark.parametrize("key, says, opening, reason", [
    ("", NO_KEY_SAYS, NO_KEY_OPENS, "Repository not found"),
    ("", "fatal: could not read Username for 'https://github.com': terminal prompts disabled\n", NO_KEY_OPENS,
     "could not read Username"),
    ("", "fatal: Authentication failed for 'https://github.com/x.git/'\n", NO_KEY_OPENS, "Authentication failed"),
    (KEY, DENIED, REFUSED_OPENS, "Permission denied (publickey)"),
    (KEY, NO_KEY_SAYS, REFUSED_OPENS, "Repository not found")])
def test_a_new_install_that_github_refuses_does_not_start_and_says_why(tmp_path, service, github, clock, key, says,
                                                                      opening, reason):
    boot = refused_boot(tmp_path, service, github, key, says + ADDS)
    assert boot.run("tok") == 1
    assert len(github.calls()) == 1 and clock == []  # an answer is not tried again
    assert not boot.checkout.exists() and not (boot.app / ".ai-manager.new").exists()
    log = "\n".join(boot.lines)
    for words in ("AI Manager did not start", opening.replace("**", ""), "1. Open the Configuration tab of AI Manager.",
                  aim_boot.ABOUT_KEY, reason):
        assert words in " ".join(log.split()), words
    assert [line for line in boot.lines if line.startswith("git: ")] == [f"git: {says.strip()}"]
    notice, = told(boot)
    assert notice["notification_id"] == "ai_manager_service_key" and notice["title"] == "AI Manager did not start"
    assert notice["message"].startswith(opening + "\n\n1. Open the [Configuration tab of AI Manager]"
                                        "(/config/app/abc_ai_manager/config).\n")
    assert KEY[4:12] not in log + notice["message"]


HOW = f"[About the key]({aim_boot.ABOUT_KEY})"
PERSONAL = "Keys are personal and can't be requested."
WITHOUT_ONE = PERSONAL + " Without one, uninstall the app."
NEW_ONE = "If it still does not work, ask the person who sent it to you for a new one."
CONFIGURATION = "1. Open the [Configuration tab of AI Manager](/config/app/x_ai/config)."
AGAIN = "2. Clear **AI Manager key**, copy your key again, the whole line, paste it and press **Save**."
START = "3. On the **Info** tab, press **Start**. The first start takes about ten minutes."
PASTE = "2. Paste your key into **AI Manager key**, the whole line from aim_ on, and press **Save**."
SHAPE = ("What is in **AI Manager key** is not a whole key. A key is one line that starts with aim_ and has 47 "
         "characters.")
STAYS = "AI Manager itself stays at this version: no fixes, nothing new."
RESTART = "3. Press **Restart** when no agent is working. AI Manager then updates itself again."


@pytest.mark.parametrize("why, key, words", [
    ("no key", "", [NO_KEY_OPENS, "", CONFIGURATION, PASTE, START, "", f"{WITHOUT_ONE} {HOW}"]),
    ("wrong shape", "aim_" + "x" * 27, [SHAPE + " This one has 31.", "", CONFIGURATION, AGAIN, START]),
    ("wrong shape", "aim_" + "x" * 44, [SHAPE + " This one has 48.", "", CONFIGURATION, AGAIN, START]),
    ("wrong shape", "ghp_" + "x" * 36, [SHAPE + " This one starts differently: a GitHub token goes into the field "
                                        "below it.", "", CONFIGURATION, AGAIN, START, "", f"{PERSONAL} {HOW}"]),
    ("wrong shape", "aim_" + "x" * 42 + "=", [SHAPE, "", CONFIGURATION, AGAIN, START]),
    ("refused", KEY, [REFUSED_OPENS, "", CONFIGURATION, AGAIN, START, "",
                      f"{NEW_ONE} {HOW}"]),
    ("not reached", "", ["The first start downloads AI Manager from GitHub, and GitHub did not answer.", "",
                         "1. Check this machine's internet connection.",
                         "2. On the [Info tab of AI Manager](/config/app/x_ai/info), press **Start**."]),
    ("updates no key", "", ["AI Manager now needs an **AI Manager key** to update itself, and this install has none. "
                            "Everything keeps working and your AI tools still update, but " + STAYS, "", CONFIGURATION,
                            "2. Paste your key into **AI Manager key** and press **Save**.", RESTART, "",
                            f"{PERSONAL} {HOW}"]),
    ("updates refused", "", ["The **AI Manager key** of this install does not work, so " + STAYS +
                             " Everything keeps working and your AI tools still update.", "", CONFIGURATION,
                             "2. Clear **AI Manager key**, paste your key, the whole line, and press **Save**.",
                             RESTART, "", f"{NEW_ONE} {HOW}"])])
def test_the_words_of_each_message(why, key, words):
    assert aim_boot.key_notification(why, "x_ai", key) == "\n".join(words)
    bare = aim_boot.key_notification(why, "", key)
    assert "/config/app" not in bare
    assert bare == "\n".join(words).replace("[Configuration tab of AI Manager](/config/app/x_ai/config)",
                                            "Configuration tab of AI Manager").replace(
        "[Info tab of AI Manager](/config/app/x_ai/info)", "Info tab of AI Manager")
    page = aim_boot.key_page(why, key)
    lines = page.split("\n")
    assert lines[0] == lines[-1] == "-" * 72 and lines[1] == "AI Manager did not start"
    assert all(len(line) <= 72 for line in lines if line != aim_boot.ABOUT_KEY)
    assert (aim_boot.ABOUT_KEY in lines) == (HOW in "\n".join(words))
    assert "**" not in page and "[" not in page and "xxxxx" not in page
    said = " ".join(page.split())
    for part in words:
        part = part.replace(HOW, "").strip()
        if part:
            plain = part.replace("**", "").replace("[Configuration tab of AI Manager](/config/app/x_ai/config)",
                                                   "Configuration tab of AI Manager").replace(
                "[Info tab of AI Manager](/config/app/x_ai/info)", "Info tab of AI Manager")
            assert " ".join(plain.split()) in said, plain
    assert ("About the key:" in lines) == (aim_boot.ABOUT_KEY in lines)
    assert aim_boot.ABOUT_KEY == ("https://github.com/Vecchete/ha-ai-manager/blob/main/ai_manager/DOCS.md"
                                  "#the-ai-manager-key")


def test_no_message_says_how_to_get_a_key():
    for key in ("", "aim_short", "ghp_" + "x" * 36, KEY):
        texts = [aim_boot.key_notification(why, "x_ai", key) + aim_boot.key_page(why, key)
                 for why in ("updates no key", "updates refused", *aim_boot.NO_SERVICE)]
        for text in [*texts, aim_boot.start_notification(key, None, True, "x_ai")]:
            assert not re.search(r"(?i)how to get|get a key|you need a new one", " ".join(text.split())), (text, key)


@pytest.mark.parametrize("key, says", [("aim_short", "This one has 9."), ("the wrong field " + "x" * 40,
                                                                          "This one starts differently")])
def test_a_text_that_is_no_key_is_refused_without_asking_github(tmp_path, service, github, key, says):
    boot = refused_boot(tmp_path, service, github, key, "")
    assert boot.run("tok") == 1
    assert github.calls() == [] and not boot.checkout.exists() and list(boot.key_folder.iterdir()) == []
    log = " ".join("\n".join(boot.lines).split())
    assert "A key is one line that starts with aim_" in log and says in log and "".join(key.split()) not in log
    notice, = told(boot)
    assert says in notice["message"] and "".join(key.split()) not in notice["message"]


@pytest.mark.parametrize("key", ["", KEY])
def test_a_new_install_that_cannot_reach_github_tries_again_then_does_not_start(tmp_path, service, github, clock,
                                                                                key):
    boot = refused_boot(tmp_path, service, github, key, UNREACHED + ADDS)
    assert boot.run("tok") == 1
    # every 10 seconds for two minutes
    assert len(github.calls()) == 13 and clock == [10] * 12
    log = " ".join("\n".join(boot.lines).split())
    assert "GitHub did not answer." in log and f"git: {UNREACHED.strip()}" in log
    assert "Check this machine's internet connection." in told(boot)[0]["message"]


def test_a_github_that_comes_back_in_time_is_enough(tmp_path, service, github, monkeypatch):
    boot = refused_boot(tmp_path, service, github, KEY, UNREACHED)
    monkeypatch.setattr(aim_boot.time, "sleep", lambda _seconds: github.answer(""))
    boot.app.mkdir(parents=True)
    boot.service_key()
    assert boot.prepare_checkout() == "seeded"
    assert len(github.calls()) == 2


def test_a_clone_that_hangs_counts_as_not_reached(tmp_path, service):
    boot = make_boot(tmp_path, service)
    boot.app.mkdir(parents=True)

    def hangs(*args, **_kwargs):
        raise subprocess.TimeoutExpired(args, aim_boot.GIT_TIMEOUT)

    boot.git = hangs
    assert boot.prepare_checkout() == "not reached"
    assert boot.lines == ["git: git did not finish in 300 seconds"]


@pytest.mark.parametrize("key", ["", "aim_short", KEY])
def test_a_checkout_that_works_starts_whatever_is_wrong_with_the_key(tmp_path, service, github, monkeypatch, key):
    repo, first, second = service
    old = make_boot(tmp_path, service, rev=first)
    old.app.mkdir(parents=True)
    old.prepare_checkout()
    boot = make_boot(tmp_path, service, rev="0" * 40)
    boot.service_ssh = boot.service_https = github.address
    github.answer(DENIED)
    (boot.data / "options.json").write_text(json.dumps({"ai_manager_key": key}), encoding="utf-8")
    monkeypatch.setenv("AIM_TEST_STDIN", str(tmp_path / "in"))
    monkeypatch.setenv("AIM_TEST_ARGS", str(tmp_path / "args"))
    fake_supervisor(boot, {}, {})
    assert boot.run("tok") == 0
    assert (tmp_path / "args").is_file() and head(boot.checkout) == first
    assert not boot.problems and not any("did not start" in line for line in boot.lines)


# the GitHub token of a new install ------------------------------------------------------------------------------

#: Made-up tokens, put together here so that no file holds the shape of one.
TOKEN = "ghp_" + "t" * 36
FINE = "github_pat_" + "f" * 40
RIGHTS = "ai_manager_github_rights"


def token_boot(tmp_path, service, monkeypatch, token=TOKEN, key=KEY):
    """The whole boot of a new install, with a Home Assistant that listens."""
    boot = make_boot(tmp_path, service)
    (boot.data / "options.json").write_text(json.dumps({"ai_manager_key": key, "github_token": token}),
                                            encoding="utf-8")
    monkeypatch.setenv("AIM_TEST_STDIN", str(tmp_path / "in"))
    monkeypatch.setenv("AIM_TEST_ARGS", str(tmp_path / "args"))
    fake_supervisor(boot, {}, {})
    answers, boot.asked = boot.supervisor, []

    def call(path, token, post=None):
        boot.asked.append((path, post))
        return {"slug": "x_ai"} if path == "/addons/self/info" else answers(path, token, post)

    boot.supervisor = call
    return boot


def started(boot, tmp_path):
    return boot.run("tok") == 0 and (tmp_path / "args").is_file() and not boot.problems


def refused(boot, why, missing=(), key=None):
    """The boot ends, says these words in both places, and leaves /data as it was."""
    assert boot.run("tok") == 1
    assert [path.name for path in boot.data.iterdir()] == ["options.json"]
    assert "\n".join(boot.lines) == aim_boot.start_page(key, (why, missing), False)
    assert told(boot) == [{"notification_id": RIGHTS, "title": "AI Manager did not start",
                           "message": aim_boot.start_notification(key, (why, missing), False, "x_ai")}]


@pytest.mark.parametrize("scopes", ["repo, read:org, admin:public_key", "repo, admin:public_key",
                                    "gist, repo,write:public_key"])
def test_a_classic_token_with_the_rights_of_the_first_start_starts(tmp_path, service, monkeypatch, api, scopes):
    api.scopes = scopes
    boot = token_boot(tmp_path, service, monkeypatch, token=f"  {TOKEN}\n")
    assert started(boot, tmp_path) and told(boot) == []
    assert api.asked == [("GET", "/user", "")]
    sent = api.headers[0]
    assert sent["Authorization"] == f"Bearer {TOKEN}" and sent["User-Agent"] == "ai-manager"
    assert sent["Accept"] == "application/vnd.github+json" and sent["X-Github-Api-Version"] == "2022-11-28"
    assert (DISMISS, {"notification_id": RIGHTS}) in boot.asked


@pytest.mark.parametrize("scopes, missing", [
    ("read:org, admin:public_key", ("repository",)), ("public_repo, admin:public_key", ("repository",)),
    ("repo, read:org, read:public_key", ("ssh key",)), ("", ("repository", "ssh key"))])
def test_a_classic_token_without_a_right_is_refused(tmp_path, service, monkeypatch, api, scopes, missing):
    api.scopes = scopes
    refused(token_boot(tmp_path, service, monkeypatch), "classic", missing)
    assert api.asked == [("GET", "/user", "")]


TWO_QUESTIONS = [("GET", "/user", ""), ("POST", "/user/repos", "{}"), ("POST", "/user/keys", "{}")]
MY_HOUSE = ("GET", "/repos/somebody/my-house", "")


@pytest.mark.parametrize("repos, keys, missing", [
    (403, 422, ("repository",)), (422, 403, ("ssh key",)), (403, 403, ("repository", "ssh key"))])
def test_a_fine_grained_token_without_a_right_is_refused(tmp_path, service, monkeypatch, api, repos, keys, missing):
    api.scopes, api.repos, api.keys = None, repos, keys
    refused(token_boot(tmp_path, service, monkeypatch, token=FINE), "fine-grained", missing)
    assert api.asked == TWO_QUESTIONS + ([MY_HOUSE] if "repository" in missing else [])


def test_a_token_that_reaches_my_house_needs_no_right_to_make_repositories(tmp_path, service, monkeypatch, api):
    api.scopes, api.repos, api.house = None, 403, 200
    assert started(token_boot(tmp_path, service, monkeypatch, token=FINE), tmp_path)
    assert api.asked == [*TWO_QUESTIONS, MY_HOUSE]


def test_my_house_does_not_stand_in_for_the_right_to_the_key(tmp_path, service, monkeypatch, api):
    api.scopes, api.repos, api.keys, api.house = None, 403, 403, 200
    refused(token_boot(tmp_path, service, monkeypatch, token=FINE), "fine-grained", ("ssh key",))


@pytest.mark.parametrize("says", ["You have exceeded a secondary rate limit.", ""])
def test_a_refusal_for_another_reason_is_no_missing_right(tmp_path, service, monkeypatch, api, says):
    """GitHub says 403 for too many requests too, often with nothing but its message to tell them apart."""
    api.scopes, api.repos, api.keys, api.says = None, 403, 403, says
    assert started(token_boot(tmp_path, service, monkeypatch, token=FINE), tmp_path)
    assert api.asked == TWO_QUESTIONS


@pytest.mark.parametrize("status", [422, 201, 404, 429, 500])
def test_a_fine_grained_token_with_both_rights_starts(tmp_path, service, monkeypatch, api, status):
    api.scopes, api.repos, api.keys = None, status, status
    assert started(token_boot(tmp_path, service, monkeypatch, token=FINE), tmp_path)
    assert api.asked == TWO_QUESTIONS


def test_a_token_that_github_does_not_accept_is_refused(tmp_path, service, monkeypatch, api):
    api.user = 401
    refused(token_boot(tmp_path, service, monkeypatch), "refused")
    assert len(api.asked) == 1


@pytest.mark.parametrize("status", [403, 404, 429, 500, 503])
def test_an_answer_that_says_nothing_about_the_token_lets_the_start_go_on(tmp_path, service, monkeypatch, api, clock,
                                                                          status):
    api.user = status
    assert started(token_boot(tmp_path, service, monkeypatch), tmp_path)
    assert len(api.asked) == 1 and clock == []


@pytest.mark.parametrize("token, why", [(OTHER_KEY, "key in the field"), ("aim_short", "key in the field"),
                                        (TOKEN[:9] + "\n" + TOKEN[9:], "refused"), ("ghp_\u201c" + "t" * 9, "refused")])
def test_what_cannot_be_a_token_is_refused_without_asking_github(tmp_path, service, monkeypatch, api, token, why):
    refused(token_boot(tmp_path, service, monkeypatch, token=token), why)
    assert api.asked == []


@pytest.mark.parametrize("token", ["", "  "])
def test_an_empty_token_is_not_checked(tmp_path, service, monkeypatch, api, token):
    assert started(token_boot(tmp_path, service, monkeypatch, token=token), tmp_path)
    assert api.asked == []


@pytest.mark.parametrize("key", ["", "aim_short"])
def test_a_refused_token_names_a_missing_key_too(tmp_path, service, monkeypatch, api, key):
    api.user = 401
    boot = token_boot(tmp_path, service, monkeypatch, key=key)
    refused(boot, "refused", key=key)
    assert "your **AI Manager key**, and a **GitHub token** that GitHub accepts." in told(boot)[0]["message"]


@pytest.mark.parametrize("key, no_key", [(KEY, None), ("", "")])
def test_with_protection_mode_on_the_token_is_looked_at_too(tmp_path, service, monkeypatch, api, key, no_key):
    """One start and one list, instead of a refusal for each."""
    api.scopes = "repo"
    boot = token_boot(tmp_path, service, monkeypatch, key=key)
    boot.docker_socket.unlink()
    wrong = ("classic", ("ssh key",))
    assert boot.run("tok") == 1 and [path.name for path in boot.data.iterdir()] == ["options.json"]
    assert "\n".join(boot.lines) == aim_boot.start_page(no_key, wrong, True)
    assert told(boot) == [{"notification_id": "ai_manager_protection_mode", "title": "AI Manager did not start",
                           "message": aim_boot.start_notification(no_key, wrong, True, "x_ai")}]


def test_with_protection_mode_on_nobody_waits_for_github(tmp_path, service, monkeypatch, api, clock):
    boot = token_boot(tmp_path, service, monkeypatch)
    boot.docker_socket.unlink()
    boot.github_api = "http://127.0.0.1:1"  # nothing listens there
    assert boot.run("tok") == 1 and boot.lines == [aim_boot.REFUSAL] and clock == []


def test_no_answer_is_tried_again_and_then_the_start_goes_on(tmp_path, service, monkeypatch, api, clock):
    boot = token_boot(tmp_path, service, monkeypatch)
    boot.github_api = "http://127.0.0.1:1"  # nothing listens there
    assert started(boot, tmp_path) and told(boot) == []
    assert clock == [10] * 12


def test_an_answer_that_comes_in_time_counts(tmp_path, service, monkeypatch, api):
    api.user = 401
    boot = token_boot(tmp_path, service, monkeypatch)
    boot.github_api = "http://127.0.0.1:1"
    monkeypatch.setattr(aim_boot.time, "sleep", lambda _seconds: setattr(boot, "github_api", api.address))
    refused(boot, "refused")


def test_an_install_that_runs_is_asked_nothing_and_starts(tmp_path, service, monkeypatch, api):
    earlier = make_boot(tmp_path, service)
    earlier.app.mkdir(parents=True)
    earlier.prepare_checkout()
    api.user = 401
    boot = token_boot(tmp_path, service, monkeypatch, token=OTHER_KEY)
    assert started(boot, tmp_path) and told(boot) == [] and api.asked == []


def test_an_install_whose_checkout_is_damaged_is_no_new_one(tmp_path, service, monkeypatch, api):
    """It is fetched again, as ever. What the option holds by then is no token: the engine put a sentence there."""
    boot = token_boot(tmp_path, service, monkeypatch, token="Stored in AI Manager. Type a new token here to replace it.")
    (boot.engine_state / "app").mkdir(parents=True)
    (boot.engine_state / "app" / "github.json").write_text("{}", encoding="utf-8")
    boot.checkout.mkdir(parents=True)
    (boot.checkout / "half").touch()
    api.user = 401
    assert started(boot, tmp_path) and told(boot) == [] and api.asked == []


@pytest.mark.parametrize("token, user, scopes", [(TOKEN, 401, ""), (TOKEN, 200, ""), (FINE, 200, None),
                                                 (OTHER_KEY, 200, ""), (TOKEN + "\n" + TOKEN, 200, "")])
def test_the_token_is_said_nowhere(tmp_path, service, monkeypatch, api, token, user, scopes):
    api.user, api.scopes, api.repos = user, scopes, 403
    boot = token_boot(tmp_path, service, monkeypatch, token=token)
    assert boot.run("tok") == 1
    said = "\n".join([*boot.lines, *boot.problems, json.dumps(told(boot))])
    for part in token.split():
        assert part[4:14] not in said
    assert str(len(token)) not in said


TAB = "Open the [Configuration tab of AI Manager](/config/app/x_ai/config)."
INFO = "[Info tab of AI Manager](/config/app/x_ai/info)"
MAKE_ONE = (f"[this page of GitHub]({aim_boot.NEW_TOKEN}) has everything filled in. Press **Generate token** at its end "
            "and copy the token.")
COPY_AGAIN = f"Copy your token again, the whole line. If you no longer have it, make a new one: {MAKE_ONE}"
CLASSIC_1 = "Open [your tokens on GitHub](https://github.com/settings/tokens) and choose the one you gave to AI Manager."
FINE_1 = ("Open [your fine-grained tokens on GitHub](https://github.com/settings/personal-access-tokens) and edit the "
          "one you gave to AI Manager.")
ONE = "Your **GitHub token** lacks a right: "
TWO = "Your **GitHub token** lacks two rights: "
HOUSE = "to make your private repository my-house"
GIT_KEY = "to put the agents' SSH key on your account"
BOTH = f"AI Manager needs them {HOUSE} and {GIT_KEY}."
SAME = "The token stays the same, so you don't have to paste it again."
UPDATE = f"and press **Update token** at the end of the page. {SAME}"
EVERY = "Under **Repository access**, choose **All repositories**."
FULL = "Set **Administration** and **Contents** to **Read and write**"
TEN = "The first start takes about ten minutes."
THERE = f"On the {INFO}, press **Start**. {TEN}"
HERE = f"On the **Info** tab, press **Start**. {TEN}"
OPENED = [f"On the {INFO}, under **Controls**, turn **Protection mode** off.", f"Press **Start**. {TEN}"]
TOKEN_HOW = f"[{aim_boot.ABOUT_TOKEN_WORDS}]({aim_boot.ABOUT_TOKEN})"
NEEDS = "AI Manager needs two things before its first start: "
PASTE_IT = f"{TAB} Paste your key into **AI Manager key**, the whole line from aim_ on."
SSH = ("classic", ("ssh key",))


@pytest.mark.parametrize("key, token, protected, opening, steps, end", [
    # One thing is wrong: said in its own words.
    (None, ("refused", ()), False,
     "GitHub does not accept your **GitHub token**. It is mistyped, has ended or was deleted.",
     [COPY_AGAIN, f"{TAB} Clear **GitHub token** and paste the token. Press **Save**.", HERE], TOKEN_HOW),
    (None, ("classic", ("repository",)), False, ONE + f"**repo**. AI Manager needs it {HOUSE}.",
     [CLASSIC_1, f"Tick **repo** {UPDATE}", THERE], TOKEN_HOW),
    (None, SSH, False, ONE + f"**admin:public_key**. AI Manager needs it {GIT_KEY}.",
     [CLASSIC_1, f"Tick **admin:public_key** {UPDATE}", THERE], TOKEN_HOW),
    (None, ("classic", ("repository", "ssh key")), False, TWO + f"**repo** and **admin:public_key**. {BOTH}",
     [CLASSIC_1, f"Tick **repo** and **admin:public_key** {UPDATE}", THERE], TOKEN_HOW),
    (None, ("fine-grained", ("repository",)), False, ONE + f"**Administration**. AI Manager needs it {HOUSE}.",
     [FINE_1, EVERY, f"{FULL}.", f"Save it. {SAME}", THERE], TOKEN_HOW),
    (None, ("fine-grained", ("ssh key",)), False, ONE + f"**Git SSH keys**. AI Manager needs it {GIT_KEY}.",
     [FINE_1, "Under the account permissions, set **Git SSH keys** to **Read and write**.", f"Save it. {SAME}", THERE],
     TOKEN_HOW),
    (None, ("fine-grained", ("repository", "ssh key")), False,
     TWO + f"**Administration** and **Git SSH keys**. {BOTH}",
     [FINE_1, EVERY, f"{FULL}, and under the account permissions **Git SSH keys** too.", f"Save it. {SAME}", THERE],
     TOKEN_HOW),
    # The key in the token's field: one text whatever its own field holds, so that swapped fields cost one start.
    *[(key, ("key in the field", ()), False,
       "What is in **GitHub token** is an AI Manager key. That one goes into **AI Manager key**, the field above it.",
       [f"If you have no GitHub token yet, make one: {MAKE_ONE}",
        f"{TAB} Clear **AI Manager key** and **GitHub token**.",
        "Paste the key, the whole line from aim_ on, into **AI Manager key**, and your GitHub token into **GitHub "
        "token**. Press **Save**.", HERE], TOKEN_HOW) for key in (None, "", TOKEN)],
    # More than one: all of it in one list.
    ("", None, True, NEEDS + "your **AI Manager key**, and **Protection mode** off.",
     [f"{PASTE_IT} Press **Save**.", *OPENED], f"{WITHOUT_ONE} {HOW}"),
    ("ghp_" + "x" * 36, None, True, NEEDS + "your **AI Manager key**, and **Protection mode** off.",
     [f"{TAB} Clear **AI Manager key**, copy your key again, the whole line, and paste it. Press **Save**.", *OPENED],
     f"{PERSONAL} {HOW}"),
    ("aim_short", SSH, False, NEEDS + "your **AI Manager key**, and the right **admin:public_key** for your **GitHub "
     "token**.",
     [CLASSIC_1, f"Tick **admin:public_key** {UPDATE}",
      f"{TAB} Clear **AI Manager key**, copy your key again, the whole line, and paste it. Press **Save**.", HERE],
     f"{HOW} {TOKEN_HOW}"),
    (None, ("classic", ("repository", "ssh key")), True, NEEDS + "the rights **repo** and **admin:public_key** for your "
     "**GitHub token**, and **Protection mode** off.",
     [CLASSIC_1, f"Tick **repo** and **admin:public_key** {UPDATE}", *OPENED], TOKEN_HOW),
    ("", ("key in the field", ()), True, NEEDS + "your **GitHub token** in its own field, and **Protection mode** off.",
     [f"If you have no GitHub token yet, make one: {MAKE_ONE}", f"{TAB} Clear **AI Manager key** and **GitHub token**.",
      "Paste the key, the whole line from aim_ on, into **AI Manager key**, and your GitHub token into **GitHub token**. "
      "Press **Save**.", *OPENED], TOKEN_HOW),
    ("", ("refused", ()), True, "AI Manager needs three things before its first start: your **AI Manager key**, a "
     "**GitHub token** that GitHub accepts, and **Protection mode** off.",
     [COPY_AGAIN, PASTE_IT, "Clear **GitHub token** and paste the token. Press **Save**.", *OPENED],
     f"{WITHOUT_ONE} {HOW} {TOKEN_HOW}")])
def test_the_words_of_a_start_that_is_refused(key, token, protected, opening, steps, end):
    words = [opening, "", *(f"{number}. {step}" for number, step in enumerate(steps, 1)), "", end]
    notice = aim_boot.start_notification(key, token, protected, "x_ai")
    assert notice == "\n".join(words)
    assert "/config/app" not in aim_boot.start_notification(key, token, protected, "")
    page = aim_boot.start_page(key, token, protected)
    lines = page.split("\n")
    assert lines[0] == lines[-1] == "-" * 72 and lines[1] == "AI Manager did not start"
    assert "**" not in page and "[" not in page and "xxxxx" not in page
    # Every address stands whole on a line of its own, and every other line fits.
    addresses = [address for _words, address in aim_boot.WEB_LINK.findall(notice)]
    assert [line.strip() for line in lines if "https://" in line] == addresses and addresses
    assert all(len(line) <= 72 for line in lines if "https://" not in line)
    said = " ".join(" ".join(line for line in lines if "https://" not in line).split())
    for part in [opening, *steps]:
        plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", part).replace("**", "")
        assert " ".join(plain.split()) in said, plain


def test_the_messages_link_to_what_the_documentation_holds():
    docs = (BOOT_FILE.parents[4] / "DOCS.md").read_text(encoding="utf-8")
    assert f"({aim_boot.NEW_TOKEN})" in docs
    page = (BOOT_FILE.parents[5] / "docs" / "step-by-step.md").read_text(encoding="utf-8")
    assert aim_boot.ABOUT_TOKEN.endswith("/blob/main/docs/step-by-step.md#make-the-github-token")
    assert "\n### Make the GitHub token\n" in page and f"({aim_boot.NEW_TOKEN})" in page
    assert aim_boot.Boot().github_api == "https://api.github.com"


# AI Manager cannot update itself ------------------------------------------------------------------------------

UPDATES = "ai_manager_updates_key"


def behind_boot(tmp_path, service, github, key, says, core_fails=False):
    """An install with a checkout that lacks the image's commit, as after being off while the key became needed."""
    repo, first, second = service
    old = make_boot(tmp_path, service)
    old.app.mkdir(parents=True)
    old.prepare_checkout()
    third = commit(repo, 4, "third")
    boot = make_boot(tmp_path, service, rev=third)
    boot.third = third
    boot.service_ssh = boot.service_https = github.address
    (boot.data / "options.json").write_text(json.dumps({"ai_manager_key": key}), encoding="utf-8")
    github.answer(says)
    boot.asked = []

    def call(path, token, post=None):
        boot.asked.append((path, post))
        if core_fails and path.startswith("/core/"):
            raise OSError("Home Assistant is starting")
        return {"slug": "x_ai"}

    boot.supervisor = call
    boot.app_boot = lambda _payload: boot.asked.append(("app boot", None))
    return boot


def about_updates(boot):
    return [(path.rsplit("/", 1)[-1], post) for path, post in boot.asked
            if post and post.get("notification_id") == UPDATES]


@pytest.mark.parametrize("key, why", [("", "updates no key"), (KEY, "updates refused"), ("aim_short", "updates refused")])
def test_a_refused_fetch_says_that_ai_manager_cannot_update_itself(tmp_path, service, github, key, why):
    boot = behind_boot(tmp_path, service, github, key, DENIED)
    assert boot.run("tok") == 0 and ("app boot", None) in boot.asked
    assert about_updates(boot) == [("create", {"notification_id": UPDATES, "title": "AI Manager can't update itself",
                                              "message": aim_boot.key_notification(why, "x_ai")})]


def test_the_start_does_not_wait_for_home_assistant_to_hear_of_updates(tmp_path, service, github, clock):
    boot = behind_boot(tmp_path, service, github, "", DENIED, core_fails=True)
    assert boot.run("tok") == 0 and ("app boot", None) in boot.asked
    assert len(about_updates(boot)) == 1 and clock == []
    assert any("could not be told" in line for line in boot.lines)


def test_a_commit_that_could_be_fetched_takes_that_notification_back(tmp_path, service, github):
    boot = behind_boot(tmp_path, service, github, KEY, "")
    assert boot.run("tok") == 0 and head(boot.checkout) == boot.third
    assert about_updates(boot) == [("dismiss", {"notification_id": UPDATES})]


@pytest.mark.parametrize("says", [UNREACHED, ""])
def test_no_other_start_says_anything_about_updates(tmp_path, service, github, says):
    """The network is down, or the checkout has the image's commit already."""
    boot = behind_boot(tmp_path, service, github, KEY, says)
    if not says:
        boot.service_commit.write_text(service[2] + "\n", encoding="utf-8")
    assert boot.run("tok") == 0
    assert about_updates(boot) == []


# the shell's files and the certificate -------------------------------------------------------------------------

def test_bashrc_gets_the_coloured_prompt_and_keeps_the_engine_line(tmp_path, service):
    boot = make_boot(tmp_path, service)
    boot.home.mkdir(parents=True)
    (boot.home / ".bashrc").write_text("# engine\nexport AIM=1\n", encoding="utf-8")
    boot.bashrc()
    text = (boot.home / ".bashrc").read_text(encoding="utf-8")
    assert "color_prompt" in text and "export AIM=1" in text and text.index("color_prompt") < text.index("export AIM=1")
    boot.bashrc()
    assert (boot.home / ".bashrc").read_text(encoding="utf-8") == text
    assert (boot.home / ".profile").is_file()


def test_bashrc_is_created_from_the_skeleton(tmp_path, service):
    boot = make_boot(tmp_path, service)
    boot.home.mkdir(parents=True)
    boot.bashrc()
    assert "color_prompt" in (boot.home / ".bashrc").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("openssl"), reason="openssl is not installed")
def test_the_certificate_is_made_once(tmp_path, service):
    boot = make_boot(tmp_path, service)
    boot.tls()
    cert = boot.data / "tls" / "cert.pem"
    key = boot.data / "tls" / "key.pem"
    assert cert.stat().st_size and key.stat().st_size and (key.stat().st_mode & 0o777) == 0o600
    before = cert.read_bytes()
    boot.tls()
    assert cert.read_bytes() == before


def names_of(cert: Path) -> str:
    text = subprocess.run(["openssl", "x509", "-in", str(cert), "-noout", "-ext", "subjectAltName"], capture_output=True,
                          text=True, check=True).stdout
    return text.split("\n", 1)[1]


@pytest.mark.skipif(not shutil.which("openssl"), reason="openssl is not installed")
def test_the_certificate_names_the_host_its_local_name_and_its_address(tmp_path, service):
    boot = make_boot(tmp_path, service)
    boot.tls("Hassio-Box", "192.0.2.7")
    sans = names_of(boot.data / "tls" / "cert.pem")
    for name in ("DNS:hassio-box", "DNS:hassio-box.local", "DNS:homeassistant.local", "DNS:localhost", "IP Address:192.0.2.7"):
        assert name in sans, name
    assert (boot.data / "tls" / "names").read_text(encoding="utf-8").split() == [
        "DNS:hassio-box", "DNS:hassio-box.local", "DNS:homeassistant", "DNS:homeassistant.local", "DNS:localhost",
        "IP:127.0.0.1", "IP:192.0.2.7"]
    assert ((boot.data / "tls" / "names").stat().st_mode & 0o777) == 0o600


def test_the_names_skip_what_is_not_a_host_name_or_an_address_and_never_repeat():
    names = aim_boot.Boot.tls_names("homeassistant", "not an address")
    assert names == ["DNS:homeassistant", "DNS:homeassistant.local", "DNS:localhost", "IP:127.0.0.1"]
    assert aim_boot.Boot.tls_names("bad name;IP:1.1.1.1", "2001:db8::1") == names
    assert aim_boot.Boot.tls_names("", "") == names


@pytest.mark.skipif(not shutil.which("openssl"), reason="openssl is not installed")
def test_the_certificate_stays_while_its_names_are_the_same_and_is_made_again_when_they_change(tmp_path, service):
    boot = make_boot(tmp_path, service)
    cert = boot.data / "tls" / "cert.pem"
    boot.tls("box", "192.0.2.7")
    first = cert.read_bytes()
    boot.tls("box", "192.0.2.7")
    assert cert.read_bytes() == first
    boot.tls("box", "192.0.2.9")
    assert cert.read_bytes() != first and "IP Address:192.0.2.9" in names_of(cert)


@pytest.mark.skipif(not shutil.which("openssl"), reason="openssl is not installed")
def test_a_certificate_without_a_names_file_is_made_again_and_one_stays_when_the_supervisor_says_nothing(tmp_path, service):
    boot = make_boot(tmp_path, service)
    cert = boot.data / "tls" / "cert.pem"
    boot.tls()  # no Supervisor: the fixed names
    first = cert.read_bytes()
    boot.tls()
    assert cert.read_bytes() == first
    (boot.data / "tls" / "names").unlink()
    boot.tls()  # still nothing from the Supervisor: kept whatever the names file says
    assert cert.read_bytes() == first
    boot.tls("box", "")  # an older image's certificate has no names file: it is replaced once the host is known
    assert cert.read_bytes() != first
    second = cert.read_bytes()
    boot.tls("box", "")
    assert cert.read_bytes() == second


@pytest.mark.skipif(not shutil.which("openssl"), reason="openssl is not installed")
def test_the_boot_asks_the_supervisor_once_and_names_the_host_in_the_certificate(tmp_path, service, monkeypatch):
    boot = make_boot(tmp_path, service)
    monkeypatch.setenv("AIM_TEST_STDIN", str(tmp_path / "in"))
    monkeypatch.setenv("AIM_TEST_ARGS", str(tmp_path / "args"))
    asked: list[str] = []

    def call(path, token, post=None):
        asked.append(path)
        return {"/network/info": {"interfaces": [{"primary": True, "ipv4": {"address": ["192.0.2.7/23"]}}]},
                "/host/info": {"hostname": "box"}}.get(path, {"slug": "local_ai_manager"})

    boot.supervisor = call
    assert boot.run("tok") == 0
    dismiss = "/core/api/services/persistent_notification/dismiss"
    assert sorted(asked) == ["/addons/self/info", dismiss, dismiss, dismiss, "/host/info", "/network/info"]
    sans = names_of(boot.data / "tls" / "cert.pem")
    assert "DNS:box.local" in sans and "IP Address:192.0.2.7" in sans


# the time zone -------------------------------------------------------------------------------------------------

def test_the_engine_gets_the_time_zone(tmp_path, monkeypatch):
    boot = aim_boot.Boot(data=tmp_path)
    monkeypatch.delenv("TZ", raising=False)
    assert "TZ" not in boot.env()
    monkeypatch.setenv("TZ", "Australia/Perth")
    assert boot.env()["TZ"] == "Australia/Perth"


# what the image says it fronts ---------------------------------------------------------------------------------

def test_the_image_lists_what_it_fronts_and_drops_what_is_not_a_port_pair(tmp_path, service):
    boot = make_boot(tmp_path, service)
    assert boot.image()["fronted"] == {}
    boot.container_file.write_text(json.dumps({"version": "0.5.0", "contract": 4, "fronted": {
        "3400": 3402, "x": 1, "3401": 0, "3402": 65536, "3403": True, "3404": "3405", "3405": 65535}}),
        encoding="utf-8")
    assert boot.image()["fronted"] == {"3400": 3402, "3405": 65535}
    for bad in ([], "3400", 3400, None):
        boot.container_file.write_text(json.dumps({"fronted": bad}), encoding="utf-8")
        assert boot.image()["fronted"] == {}


def test_the_hand_over_carries_the_fronted_ports(tmp_path, service):
    boot = make_boot(tmp_path, service)
    fake_supervisor(boot, {}, {})
    assert boot.handover({}, "tok")["fronted_ports"] == {}
    boot.container_file.write_text(json.dumps({"version": "0.5.0", "contract": 4, "fronted": {"3400": 3402}}),
                                   encoding="utf-8")
    assert boot.handover({}, "tok")["fronted_ports"] == {"3400": 3402}


def test_the_shipped_container_file_is_what_the_boot_reads():
    shipped = BOOT_FILE.parents[3] / "etc" / "ai-manager" / "container.json"
    assert aim_boot.Boot(container_file=shipped).image()["fronted"] == {"3400": 3402, "3000": 3001}


# what `app boot` is given --------------------------------------------------------------------------------------

def fake_supervisor(boot, info, network, host=None):
    def call(path, token, post=None):
        assert token == "tok"
        if path == "/host/info":
            return host or {}
        return info if path == "/addons/self/info" else network

    boot.supervisor = call


def test_the_hand_over_carries_options_ports_address_and_the_image(tmp_path, service):
    boot = make_boot(tmp_path, service)
    fake_supervisor(boot, {"slug": "local_ai_manager", "network": {"8443/tcp": 8765, "3400/tcp": 3401, "8090/tcp": None}},
                    {"interfaces": [{"primary": False, "ipv4": {"address": ["10.0.0.5/24"]}},
                                    {"primary": True, "ipv4": {"address": ["192.0.2.7/23"]}}]},
                    {"hostname": "homeassistant", "operating_system": "Home Assistant OS"})
    # an option an older version saved stays in options.json and is not handed over
    payload = boot.handover({"github_token": "ghp_x", "home_repository": "me/home", "log_level": "debug"}, "tok")
    assert payload == {"github_token": "ghp_x", "supervisor_token": "tok",
                       "log_level": "debug", "exposed_ports": {"8443/tcp": 8765, "3400/tcp": 3401, "8090/tcp": None},
                       "fronted_ports": {},
                       "host_ip": "192.0.2.7", "host_name": "homeassistant",
                       "app": {"version": "0.5.0", "contract": 4, "slug": "local_ai_manager"}}


@pytest.fixture
def a_supervisor():
    """A Supervisor that keeps what it is asked: (method, path, body)."""
    asked = []

    class Answer(BaseHTTPRequestHandler):
        def answer(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            asked.append((self.command, self.path, json.loads(body) if body else None))
            text = b'{"result": "ok", "data": {"slug": "x"}}'
            self.send_response(200 if self.headers["Authorization"] == "Bearer tok" else 401)
            self.send_header("Content-Length", str(len(text)))
            self.end_headers()
            self.wfile.write(text)

        do_GET = do_POST = answer

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", asked
    server.shutdown()
    server.server_close()


SCHEMA = [{"name": "github_token", "required": True, "type": "string"}, {"name": "log_level", "type": "select"}]


def test_a_saved_option_that_is_gone_from_the_app_goes_and_the_others_stay_as_they_are(tmp_path, a_supervisor):
    url, asked = a_supervisor
    said = []
    boot = aim_boot.Boot(data=tmp_path, supervisor_url=url, log=said.append)
    (tmp_path / "options.json").write_text(json.dumps({"github_token": "ghp_x", "log_level": "debug"}), encoding="utf-8")
    saved = {"github_token": "!secret github", "home_repository": "me/home", "log_level": "debug"}
    assert boot.forget_old_options({"options": saved, "schema": SCHEMA}, "tok") == ["home_repository"]
    assert asked == [("POST", "/addons/self/options", {"options": {"github_token": "!secret github", "log_level": "debug"}})]
    # the log names the option, never what an option holds
    assert said and "home_repository" in said[0] and "me/home" not in said[0] and "!secret" not in said[0]
    # a read stays a read
    assert boot.supervisor("/addons/self/info", "tok") == {"slug": "x"} and asked[-1] == ("GET", "/addons/self/info", None)


@pytest.mark.parametrize("info", [
    {"options": {"github_token": "a", "log_level": "info"}, "schema": SCHEMA}, {"options": {"x": 1}}, {},
    {"options": {"x": 1}, "schema": []}, {"options": {"x": 1}, "schema": None}, {"options": None, "schema": SCHEMA},
    # a token that the Supervisor hides must not be saved over the real one
    {"options": {"github_token": "**********", "home_repository": "me/home", "log_level": "info"}, "schema": SCHEMA}])
def test_options_are_left_alone_without_an_old_one_a_schema_or_the_real_values(tmp_path, info):
    boot = aim_boot.Boot(data=tmp_path)
    (tmp_path / "options.json").write_text(json.dumps({"github_token": "a", "log_level": "info"}), encoding="utf-8")
    boot.supervisor = lambda *_args: pytest.fail("nothing to change")
    assert boot.forget_old_options(info, "tok") == []


def test_a_supervisor_that_does_not_answer_still_gives_a_hand_over(tmp_path, service):
    boot = make_boot(tmp_path, service)

    def down(path, token):
        raise OSError("down")

    boot.supervisor = down
    payload = boot.handover({}, "tok")
    assert payload["exposed_ports"] == {} and payload["host_ip"] == "" and payload["log_level"] == "info"
    assert payload["host_name"] == ""
    assert payload["app"]["slug"] == "local_ai_manager"
    assert len(boot.problems) == 3


def test_a_host_without_a_name_hands_over_an_empty_one(tmp_path, service):
    boot = make_boot(tmp_path, service)
    fake_supervisor(boot, {"slug": "local_ai_manager"}, {"interfaces": []}, {"hostname": None})
    assert boot.handover({}, "tok")["host_name"] == ""


def test_the_whole_boot_runs_app_boot_with_the_json_on_stdin(tmp_path, service, monkeypatch):
    boot = make_boot(tmp_path, service)
    stdin, args = tmp_path / "stdin.json", tmp_path / "args.txt"
    monkeypatch.setenv("AIM_TEST_STDIN", str(stdin))
    monkeypatch.setenv("AIM_TEST_ARGS", str(args))
    (boot.data / "options.json").write_text(json.dumps({"github_token": "ghp_x"}), encoding="utf-8")
    fake_supervisor(boot, {"slug": "local_ai_manager", "network": {"8443/tcp": 8765}}, {"interfaces": []})
    assert boot.run("tok") == 0
    assert args.read_text(encoding="utf-8").split() == ["app", "boot"]
    sent = json.loads(stdin.read_text(encoding="utf-8"))
    assert sent["github_token"] == "ghp_x" and sent["supervisor_token"] == "tok" and sent["exposed_ports"] == {"8443/tcp": 8765}
    assert (boot.home / ".claude").is_symlink() and (boot.data / "tls" / "cert.pem").is_file() == bool(shutil.which("openssl"))
    assert not boot.problems


def test_a_failing_app_boot_does_not_fail_the_boot(tmp_path, service, monkeypatch):
    boot = make_boot(tmp_path, service)
    monkeypatch.setenv("AIM_TEST_STDIN", str(tmp_path / "in"))
    monkeypatch.setenv("AIM_TEST_ARGS", str(tmp_path / "args"))
    monkeypatch.setenv("AIM_TEST_EXIT", "3")
    fake_supervisor(boot, {}, {})
    assert boot.run("tok") == 0
    assert any("ended with 3" in line for line in boot.lines)


# Protection mode ------------------------------------------------------------------------------------------------

CREATE = "/core/api/services/persistent_notification/create"
DISMISS = "/core/api/services/persistent_notification/dismiss"


def closed_boot(tmp_path, service, info=None, core_fails=0):
    """A boot with Protection mode on: no socket. Home Assistant does not answer the first *core_fails* calls."""
    boot = make_boot(tmp_path, service)
    boot.docker_socket.unlink()
    boot.asked = []

    def call(path, token, post=None):
        boot.asked.append((path, post))
        if path == "/addons/self/info":
            return {"slug": "abc_ai_manager", "protected": True} if info is None else info
        if len([p for p, _ in boot.asked if p.startswith("/core/")]) <= core_fails:
            raise OSError("Home Assistant is starting")
        return {}

    boot.supervisor = call
    boot.prepare_checkout = lambda: pytest.fail("the boot went on")
    boot.app_boot = lambda _payload: pytest.fail("`app boot` ran")
    boot.usable_checkout = lambda: True
    return boot


def told(boot):
    return [post for path, post in boot.asked if path == CREATE]


def test_with_protection_mode_on_the_app_does_not_start_and_says_why(tmp_path, service):
    boot = closed_boot(tmp_path, service)
    assert boot.run("tok") == 1
    assert not list(boot.data.iterdir())
    log = "\n".join(boot.lines)
    for words in ("AI Manager does not start: Protection mode is on.", "1. In Home Assistant, open Settings > Apps",
                  "turn Protection mode off", "3. Press Start.", '"Root\naccess"'):
        assert words in log, words
    notice, = told(boot)
    assert notice["notification_id"] == "ai_manager_protection_mode" and notice["title"] == "AI Manager did not start"
    assert "[AI Manager in Settings, Apps](/config/app/abc_ai_manager/info)" in notice["message"]
    assert DISMISS not in [path for path, _ in boot.asked]


@pytest.mark.parametrize("info", [{}, {"protected": None}])
def test_without_the_supervisors_word_the_app_is_refused_and_the_notice_has_no_link(tmp_path, service, info):
    boot = closed_boot(tmp_path, service, info=info)
    assert boot.run("tok") == 1
    message = told(boot)[0]["message"]
    assert "1. Open **Settings > Apps > AI Manager**." in message and "/config/app/" not in message


def test_a_supervisor_that_cannot_be_asked_refuses(tmp_path, service):
    boot = closed_boot(tmp_path, service)

    def down(path, token, post=None):
        raise OSError("down")

    boot.supervisor, boot.notice_for = down, 0
    assert boot.run("tok") == 1 and not list(boot.data.iterdir())


def test_home_assistant_is_told_again_until_it_answers(tmp_path, service, clock):
    boot = closed_boot(tmp_path, service, core_fails=3)
    assert boot.run("tok") == 1
    assert len(told(boot)) == 4 and clock == [10] * 3
    assert not any("could not be told" in line for line in boot.lines)


def test_telling_home_assistant_is_given_up_after_its_time(tmp_path, service, clock):
    boot = closed_boot(tmp_path, service, core_fails=10**9)
    assert boot.run("tok") == 1
    assert len(told(boot)) == 61 and clock == [10] * 60  # every 10 seconds for ten minutes
    assert "could not be told" in boot.lines[-1]
    # the reason is in the log before the waiting starts
    assert "Protection mode is on" in boot.lines[0]
    assert aim_boot.Boot().notice_every == 10 and aim_boot.Boot().notice_for == 600


def never_started(tmp_path, service, key):
    boot = closed_boot(tmp_path, service)
    del boot.usable_checkout
    (boot.data / "options.json").write_text(json.dumps({"ai_manager_key": key}), encoding="utf-8")
    return boot


@pytest.mark.parametrize("key", ["", "aim_short", "ghp_" + "a" * 36])
def test_a_new_install_with_protection_mode_on_and_no_key_hears_of_both_at_once(tmp_path, service, key):
    boot = never_started(tmp_path, service, key)
    assert boot.run("tok") == 1
    assert [p.name for p in boot.data.iterdir()] == ["options.json"]  # read, and nothing written
    notice, = told(boot)
    assert notice["notification_id"] == "ai_manager_protection_mode" and notice["title"] == "AI Manager did not start"
    assert notice["message"] == aim_boot.start_notification(key, None, True, "abc_ai_manager")
    assert "\n".join(boot.lines) == aim_boot.start_page(key, None, True)
    assert ("Clear **AI Manager key**" if key else "Paste your key") in notice["message"]


@pytest.mark.parametrize("key, installed", [(KEY, False), (f"{KEY[:9]}\n{KEY[9:]}", False), ("", True),
                                            ("aim_short", True)])
def test_with_a_key_or_a_checkout_protection_mode_is_said_alone(tmp_path, service, key, installed):
    if installed:
        earlier = make_boot(tmp_path, service)
        earlier.app.mkdir(parents=True)
        earlier.prepare_checkout()
    boot = never_started(tmp_path, service, key)
    assert boot.run("tok") == 1
    assert boot.lines == [aim_boot.REFUSAL]
    assert told(boot)[0]["message"] == aim_boot.notice("abc_ai_manager")


def test_without_a_token_nobody_is_called(tmp_path, service):
    boot = closed_boot(tmp_path, service)
    assert boot.run("") == 1
    assert boot.asked == [] and "Protection mode is on" in "\n".join(boot.lines)


def test_a_switch_that_is_off_without_a_socket_starts(tmp_path, service, monkeypatch):
    boot = make_boot(tmp_path, service)
    boot.docker_socket.unlink()
    monkeypatch.setenv("AIM_TEST_STDIN", str(tmp_path / "in"))
    monkeypatch.setenv("AIM_TEST_ARGS", str(tmp_path / "args"))
    fake_supervisor(boot, {"protected": False}, {})
    assert boot.run("tok") == 0
    assert (tmp_path / "args").is_file()
    assert any("docker.sock is missing" in line for line in boot.lines)


@pytest.mark.parametrize("fails", [False, True])
def test_a_start_that_works_takes_each_notice_back_once_and_quietly(tmp_path, service, monkeypatch, fails):
    boot = make_boot(tmp_path, service)
    monkeypatch.setenv("AIM_TEST_STDIN", str(tmp_path / "in"))
    monkeypatch.setenv("AIM_TEST_ARGS", str(tmp_path / "args"))
    asked = []

    def call(path, token, post=None):
        asked.append((path, post))
        if path == DISMISS and fails:
            raise OSError("Home Assistant is starting")
        return {}

    boot.supervisor = call
    assert boot.run("tok") == 0
    assert asked[0] == (DISMISS, {"notification_id": "ai_manager_protection_mode"})
    assert [post for path, post in asked if path == DISMISS] == [
        {"notification_id": "ai_manager_protection_mode"}, {"notification_id": "ai_manager_github_rights"},
        {"notification_id": "ai_manager_service_key"}]
    assert not boot.problems and not any("starting" in line for line in boot.lines)


def test_the_boot_ends_with_what_the_run_says(tmp_path, service, monkeypatch):
    monkeypatch.setattr(aim_boot, "from_environment", lambda: closed_boot(tmp_path, service))
    monkeypatch.setenv("SUPERVISOR_TOKEN", "tok")
    assert aim_boot.main([]) == 1


def test_the_boot_has_a_generous_guard_and_a_usage_line():
    assert aim_boot.APP_BOOT_TIMEOUT >= 10 * 60
    assert aim_boot.main(["--help"]) == 0
    assert aim_boot.main(["extra"]) == 2
