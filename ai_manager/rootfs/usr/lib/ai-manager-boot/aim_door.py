"""The door to the Supervisor: nginx on a loopback address, to which the name `supervisor` leads inside the container.

Home Assistant gives an app a Unix socket to the Supervisor that only root can open, and will one day stop taking the
key over the network. AI Manager's parts run as another user and ask http://supervisor. So every call that carries the
app's key goes through this door to the socket, and over the network when the socket fails. Nothing else changes: the
same address, the same key, the same answers. When the door can't open, the name stays as Docker wrote it.

The service supervisor-door runs it as root:

  aim_door.py open          look at everything the door needs and write what nginx includes. Exit 0: start nginx.
                            1: not now, try again later. 3: not on this system.
  aim_door.py lead PID      once nginx (PID) answers, lead the name to it and tell s6 on file descriptor 3.
  aim_door.py close         lead the name back to the Supervisor.
  aim_door.py build-check   at the image's build: nginx reads its settings.
"""

from __future__ import annotations

import http.client
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping

OPEN, LATER, NEVER = 0, 1, 3
#: Docker writes the Supervisor's address into /etc/hosts. Ours has the same length, so the name is moved by one write in
#: place: the file is mounted, nothing can replace it, and no program ever reads half of it.
THEIRS = "172.30.32.2"
OURS = "127.30.32.2"
NAMES = rb"(?:supervisor|hassio)"
QUESTION = "/addons/self/info"
#: What may stand in nginx's settings as it is. Anything else could be read as more than a key or a path.
KEY = re.compile(r"[A-Za-z0-9_-]+")
SOCKET_PATH = re.compile(r"/[A-Za-z0-9_./-]+")
AGAIN = 30


class Closed(Exception):
    """Why the door does not open. Never holds the key."""


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float) -> None:
        super().__init__("supervisor", timeout=timeout)
        self.path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def status(connection: http.client.HTTPConnection, key: str) -> str:
    """What the question gets: the status, or what went wrong."""
    try:
        connection.request("GET", QUESTION, headers={"Authorization": f"Bearer {key}"})
        return str(connection.getresponse().status)
    except (OSError, http.client.HTTPException) as error:
        return type(error).__name__
    finally:
        connection.close()


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def tell_s6() -> None:
    """The service is ready. s6 reads one line; a second one, or nobody who reads, does no harm."""
    try:
        os.write(3, b"\n")
    except OSError:
        pass


@dataclass
class Door:
    environ: Mapping[str, str] = field(default_factory=lambda: os.environ)
    folder: Path = Path("/run/ai-manager-door")
    hosts: Path = Path("/etc/hosts")
    container_environment: Path = Path("/run/s6/container_environment")
    conf: Path = Path("/etc/nginx/supervisor-door.conf")
    ours: str = OURS
    port: int = 80
    say: Callable[[str], None] = lambda line: print(f"[ai-manager door] {line}", flush=True)
    ready: Callable[[], None] = tell_s6

    # what there is to know -------------------------------------------------------------------------------------

    def key(self) -> tuple[str, bool]:
        """The app's key, and whether it is one of the door's own, because the Supervisor gave none."""
        given = self.environ.get("SUPERVISOR_TOKEN") or self.environ.get("HASSIO_TOKEN") or ""
        kept = self.folder / "own-key"
        own = kept.read_text(encoding="ascii") if kept.is_file() else ""
        if given and given != own:
            return given, False
        if not own:
            own = secrets.token_hex(56)
            self.private(kept, own)
        return own, True

    def private(self, path: Path, text: str) -> None:
        """A file that only root reads, whole from its first moment."""
        fresh = path.with_name(path.name + ".new")
        fresh.unlink(missing_ok=True)
        with os.fdopen(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="ascii") as handle:
            handle.write(text)
        fresh.replace(path)

    def make_folder(self) -> None:
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.folder.chmod(0o700)

    # the name --------------------------------------------------------------------------------------------------

    def names(self, address: str) -> bool:
        line = rb"(?m)^" + re.escape(address.encode()) + rb"[ \t]+supervisor$"
        return re.search(line, self.hosts.read_bytes()) is not None

    def move_name(self, old: str, new: str) -> None:
        before = self.hosts.read_bytes()
        line = rb"(?m)^" + re.escape(old.encode()) + rb"([ \t]+" + NAMES + rb")$"
        after = re.sub(line, lambda found: new.encode() + found.group(1), before)
        if after == before:
            return
        # In place and never emptied: programs read the file all the time.
        handle = os.open(self.hosts, os.O_WRONLY)
        try:
            os.pwrite(handle, after, 0)
        finally:
            os.close(handle)

    def close(self) -> None:
        if self.hosts.is_file():
            self.move_name(self.ours, THEIRS)

    # opening ---------------------------------------------------------------------------------------------------

    def ways(self, path: str, key: str, own: bool) -> str:
        """What nginx includes: the two ways to the Supervisor and who gets which. Without a key of the Supervisor's
        the network has nothing to fall back to. The key is matched by an expression, which minds capitals."""
        backup = "" if own else f"    server {THEIRS}:80 max_fails=0 backup;\n"
        return (f"upstream by_socket {{\n    server unix:{path} max_fails=0;\n{backup}}}\n"
                f"map $http_authorization $way {{\n    default by_key;\n    \"~^Bearer {key}$\" by_socket;\n}}\n")

    def free(self) -> bool:
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                listener.bind((self.ours, self.port))
            except OSError:
                return False
        return True

    def test_nginx(self) -> None:
        try:
            said = subprocess.run(["nginx", "-t", "-q", "-e", "/dev/stderr", "-c", str(self.conf)],
                                  capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Closed(f"nginx does not run ({type(error).__name__})") from None
        if said.returncode:
            lines = said.stderr.strip().splitlines() or [f"status {said.returncode}"]
            raise Closed(f"nginx does not take its settings: {lines[0]}")

    def look(self) -> None:
        self.close()
        path = self.environ.get("SUPERVISOR_SOCKET", "")
        key, own = self.key()
        if not SOCKET_PATH.fullmatch(path) or not KEY.fullmatch(key):
            raise Closed("the Supervisor's socket or key has a form the door does not know")
        answer = status(UnixConnection(path, 5), key)
        if answer != "200":
            raise Closed(f"the Supervisor's socket does not answer ({answer})")
        if not self.free():
            raise Closed(f"port {self.port} of {self.ours} is taken")
        if not self.names(THEIRS):
            raise Closed(f"{self.hosts} does not name the Supervisor at {THEIRS}")
        self.private(self.folder / "ways.conf", self.ways(path, key, own))
        self.test_nginx()

    def once(self, why: str) -> None:
        """One line in the app's log for each new reason."""
        said = self.folder / "said"
        if said.is_file() and said.read_text(encoding="utf-8") == why:
            return
        said.write_text(why, encoding="utf-8")
        self.say(f"Home Assistant is reached over the network, as before: {why}.")

    def open(self) -> int:
        self.make_folder()
        if not self.environ.get("SUPERVISOR_SOCKET"):
            self.once("this system gives apps no socket to the Supervisor")
            return NEVER
        try:
            self.look()
        except Exception as error:  # whatever it is, the app starts
            self.once(str(error) if isinstance(error, Closed) else f"{type(error).__name__}: {error}")
            return LATER
        return OPEN

    def lead(self, nginx: int, wait: float = 3) -> None:
        """nginx has just started. The name goes to it once it answers with the key; until then s6 hears after *wait*
        seconds that it may go on, and the door keeps asking."""
        key, own = self.key()
        end = time.monotonic() + wait
        while alive(nginx):
            answer = status(http.client.HTTPConnection(self.ours, self.port, timeout=2), key)
            if answer == "200" and alive(nginx):
                self.move_name(THEIRS, self.ours)
                if own:
                    # The way the boot and nginx's page get the app's key: s6 hands these files to with-contenv.
                    self.private(self.container_environment / "SUPERVISOR_TOKEN", key)
                (self.folder / "said").unlink(missing_ok=True)
                self.say("Home Assistant is reached over the Supervisor's socket.")
                self.ready()
                return
            if time.monotonic() < end:
                time.sleep(0.1)
                continue
            self.once(f"nginx does not answer ({answer})")
            self.ready()
            time.sleep(AGAIN)

    def build_check(self) -> None:
        self.make_folder()
        try:
            self.private(self.folder / "ways.conf", self.ways("/run/supervisor.sock", "key", False))
            self.test_nginx()
        finally:
            shutil.rmtree(self.folder)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    door = Door()
    match argv:
        case ["-h" | "--help"]:
            print(__doc__)
        case ["open"]:
            return door.open()
        case ["lead", pid] if pid.isdigit():
            door.lead(int(pid))
        case ["close"]:
            door.close()
        case ["build-check"]:
            door.build_check()
        case _:
            print("usage: aim_door.py open | lead PID | close | build-check", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
