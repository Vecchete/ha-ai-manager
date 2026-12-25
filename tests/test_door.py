"""The door to the Supervisor (aim_door.py), in temporary folders: no nginx, no root. A thread on a Unix socket stands for
the Supervisor. smoke_door.sh runs the real thing in the built image."""

import importlib.util
import os
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import APP

DOOR_FILE = APP / "rootfs" / "usr" / "lib" / "ai-manager-boot" / "aim_door.py"
spec = importlib.util.spec_from_file_location("aim_door", DOOR_FILE)
aim_door = importlib.util.module_from_spec(spec)
sys.modules["aim_door"] = aim_door
spec.loader.exec_module(aim_door)

DOCKERS = "127.0.0.1\tlocalhost\n172.30.32.2\tsupervisor\n172.30.32.2\thassio\n172.30.33.9\tsomething\n"
KEY = "ab12" * 28


@pytest.fixture
def supervisor(tmp_path):
    """Answers on a socket with *status*, and keeps what it was asked with."""
    said = SimpleNamespace(status=200, keys=[], path=str(tmp_path / "s.sock"))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            said.keys.append(self.headers["Authorization"])
            self.send_response(said.status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def address_string(self):
            return "socket"

        def log_message(self, *_args):
            pass

    class Server(ThreadingHTTPServer):
        address_family = socket.AF_UNIX

        def server_bind(self):
            self.socket.bind(self.server_address)

    server = Server(said.path, Handler)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    yield said
    server.shutdown()
    server.server_close()


def make_door(tmp_path, monkeypatch, environ) -> "aim_door.Door":
    hosts = tmp_path / "hosts"
    if not hosts.exists():
        hosts.write_text(DOCKERS, encoding="utf-8")
    (tmp_path / "environment").mkdir(exist_ok=True)
    lines, told = [], []
    door = aim_door.Door(environ=environ, folder=tmp_path / "door", hosts=hosts, say=lines.append,
                         container_environment=tmp_path / "environment", ready=lambda: told.append(door.names("127.30.32.2")))
    door.lines, door.told = lines, told
    # Port 80 and nginx need root and a container.
    monkeypatch.setattr(door, "free", lambda: True)
    monkeypatch.setattr(door, "test_nginx", lambda: None)
    return door


def test_the_name_moves_in_place_and_back(tmp_path, monkeypatch):
    door = make_door(tmp_path, monkeypatch, {})
    before = door.hosts.stat().st_ino
    door.move_name(aim_door.THEIRS, aim_door.OURS)
    moved = door.hosts.read_text(encoding="utf-8")
    assert moved == DOCKERS.replace("172.30.32.2", "127.30.32.2")
    # The same file, which Docker mounted: nothing replaced it.
    assert door.hosts.stat().st_ino == before
    door.close()
    door.close()
    assert door.hosts.read_text(encoding="utf-8") == DOCKERS
    assert len(aim_door.THEIRS) == len(aim_door.OURS)


def test_open_writes_the_two_ways_for_root_alone(tmp_path, monkeypatch, supervisor):
    door = make_door(tmp_path, monkeypatch, {"SUPERVISOR_TOKEN": KEY, "SUPERVISOR_SOCKET": supervisor.path})
    assert door.open() == aim_door.OPEN
    assert supervisor.keys == [f"Bearer {KEY}"] and not door.lines
    ways = door.folder / "ways.conf"
    text = ways.read_text(encoding="utf-8")
    assert f"server unix:{supervisor.path} max_fails=0;" in text
    assert "server 172.30.32.2:80 max_fails=0 backup;" in text
    # An expression, which minds capitals: nginx compares plain words of a map without.
    assert f'default by_key;\n    "~^Bearer {KEY}$" by_socket;' in text
    assert ways.stat().st_mode & 0o777 == 0o600 and door.folder.stat().st_mode & 0o777 == 0o700
    # The name is not touched before nginx answers.
    assert door.hosts.read_text(encoding="utf-8") == DOCKERS


def test_open_takes_back_what_a_door_before_it_left(tmp_path, monkeypatch, supervisor):
    door = make_door(tmp_path, monkeypatch, {"SUPERVISOR_TOKEN": KEY, "SUPERVISOR_SOCKET": supervisor.path})
    door.move_name(aim_door.THEIRS, aim_door.OURS)
    assert door.open() == aim_door.OPEN and door.names(aim_door.THEIRS)


def test_a_system_without_the_socket_says_so_once_and_is_not_asked_again(tmp_path, monkeypatch):
    for _ in range(2):
        door = make_door(tmp_path, monkeypatch, {"SUPERVISOR_TOKEN": KEY})
        assert door.open() == aim_door.NEVER
    assert not door.lines and "no socket" in (door.folder / "said").read_text(encoding="utf-8")


@pytest.mark.parametrize("what, why", [
    ("status", "socket does not answer (401)"), ("socket", "socket does not answer (FileNotFoundError)"),
    ("address", "port 80 of 127.30.32.2 is taken"), ("hosts", "does not name the Supervisor at 172.30.32.2"),
    ("nginx", "nginx does not run"), ("key", "a form the door does not know"), ("anything", "RuntimeError: broken")])
def test_what_does_not_hold_leaves_everything_as_it_was(tmp_path, monkeypatch, supervisor, what, why):
    environ = {"SUPERVISOR_TOKEN": KEY, "SUPERVISOR_SOCKET": supervisor.path}
    door = make_door(tmp_path, monkeypatch, environ)

    def fails(error):
        def raising():
            raise error
        return raising

    if what == "status":
        supervisor.status = 401
    elif what == "socket":
        environ["SUPERVISOR_SOCKET"] = str(tmp_path / "gone.sock")
    elif what == "address":
        monkeypatch.setattr(door, "free", lambda: False)
    elif what == "hosts":
        door.hosts.write_text("127.0.0.1\tlocalhost\n", encoding="utf-8")
    elif what == "nginx":
        monkeypatch.setattr(door, "test_nginx", fails(aim_door.Closed("nginx does not run (FileNotFoundError)")))
    elif what == "key":
        environ["SUPERVISOR_TOKEN"] = 'key"; return 200 "'
    else:
        monkeypatch.setattr(door, "test_nginx", fails(RuntimeError("broken")))
    before = door.hosts.read_text(encoding="utf-8")
    assert door.open() == aim_door.LATER and door.open() == aim_door.LATER
    assert len(door.lines) == 1 and why in door.lines[0] and KEY not in door.lines[0]
    assert door.hosts.read_text(encoding="utf-8") == before


def test_without_a_key_of_the_supervisors_the_door_makes_one_and_keeps_it(tmp_path, monkeypatch, supervisor):
    door = make_door(tmp_path, monkeypatch, {"SUPERVISOR_SOCKET": supervisor.path})
    assert door.open() == aim_door.OPEN
    key, own = door.key()
    assert own and len(key) == 112 and supervisor.keys == [f"Bearer {key}"]
    # No second way: the network does not know this key.
    assert "172.30.32.2" not in (door.folder / "ways.conf").read_text(encoding="utf-8")
    # After a restart of the door, s6 gives it its own key back as if it were the Supervisor's.
    again = make_door(tmp_path, monkeypatch, {"SUPERVISOR_SOCKET": supervisor.path, "SUPERVISOR_TOKEN": key})
    assert again.key() == (key, True)


@pytest.mark.parametrize("own", [False, True])
def test_the_name_leads_to_nginx_once_it_answers_and_then_s6_hears_it(tmp_path, monkeypatch, own):
    door = make_door(tmp_path, monkeypatch, {} if own else {"SUPERVISOR_TOKEN": KEY})
    door.make_folder()
    answers = iter(["ConnectionRefusedError", "200"])
    monkeypatch.setattr(aim_door, "status", lambda connection, key: next(answers))
    door.lead(os.getpid())
    assert door.names(aim_door.OURS) and door.told == [True]
    written = door.container_environment / "SUPERVISOR_TOKEN"
    assert written.exists() == own
    if own:
        assert written.read_text(encoding="ascii") == door.key()[0]


def test_an_nginx_that_does_not_answer_does_not_hold_up_the_start(tmp_path, monkeypatch):
    door = make_door(tmp_path, monkeypatch, {"SUPERVISOR_TOKEN": KEY})
    door.make_folder()
    monkeypatch.setattr(aim_door, "status", lambda connection, key: "502")
    lives = iter([True, False])
    monkeypatch.setattr(aim_door, "alive", lambda pid: next(lives))
    monkeypatch.setattr(aim_door, "AGAIN", 0)
    door.lead(1, wait=0)
    assert door.told == [False] and door.names(aim_door.THEIRS) and "does not answer (502)" in door.lines[0]


def test_the_two_nginx_settings_name_the_same_address():
    conf = (APP / "rootfs" / "etc" / "nginx" / "supervisor-door.conf").read_text(encoding="utf-8")
    assert f"listen {aim_door.OURS}:80;" in conf and f"server {aim_door.THEIRS}:80 max_fails=0;" in conf


def test_the_command_line():
    assert aim_door.main(["--help"]) == 0 and aim_door.main(["lead", "x"]) == 2 and aim_door.main([]) == 2
