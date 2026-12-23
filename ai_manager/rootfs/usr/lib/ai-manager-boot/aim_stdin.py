"""Passes what Home Assistant sends to the app's standard input on to AI Manager.

The action hassio.app_stdin writes one line per call to the container's standard input, and s6-overlay gives that to the
container's command, which is this program. Each line starts `commands/ask --from-home-assistant` of AI Manager, as the
agent user, in clean surroundings, with that line on its standard input, and is not waited for. This program never looks
into a line, and never ends: the container stops when its command does.
"""

from __future__ import annotations

import os
import select
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Iterator

LIMIT = 64 * 1024
CHECKOUT = Path("/data/app/ai-manager")
TZ_FILE = Path("/run/s6/container_environment/TZ")
AGENT_HOME = "/data/home"
PATH = f"{AGENT_HOME}/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


def say(message: str) -> None:
    print(f"[ai-manager ask] {message}", flush=True)


def lines(fd: int) -> Iterator[bytes | None]:
    """The lines of *fd* until it ends, without their newline. None stands for one that is longer than LIMIT, of which
    no more than LIMIT and one read are ever held. A last line without a newline is not a whole line and is left."""
    held, too_long = b"", False
    while chunk := os.read(fd, LIMIT):
        *whole, held = (held + chunk).split(b"\n")
        for line in whole:
            yield None if too_long or len(line) > LIMIT else line
            too_long = False
        if too_long or len(held) > LIMIT:
            held, too_long = b"", True


def forget_waiting(fd: int) -> int:
    """Read away what was sent while the app was still starting, and return how many bytes that was. Whoever sent it
    has stopped waiting, or would get an answer out of nowhere."""
    gone = 0
    while select.select([fd], [], [], 0)[0]:
        chunk = os.read(fd, LIMIT)
        if not chunk:
            break
        gone += len(chunk)
    return gone


def command(checkout: Path, as_root: bool) -> list[str]:
    try:
        zone = TZ_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        zone = os.environ.get("TZ", "")
    clean = ["env", "-i", f"HOME={AGENT_HOME}", "USER=agent", "LOGNAME=agent", "SHELL=/bin/bash", "LANG=C.UTF-8",
             f"PATH={PATH}", *([f"TZ={zone}"] if zone else [])]
    user = ["runuser", "-u", "agent", "--"] if as_root else []
    return [*user, *clean, "bash", str(checkout / "commands" / "ask"), "--from-home-assistant"]


def start(line: bytes, checkout: Path) -> subprocess.Popen[bytes] | None:
    if not (checkout / "commands" / "ask").is_file():
        say("dropped a request: this version of AI Manager cannot take one yet, or is still being set up")
        return None
    # A file, not a pipe: writing a long line to a pipe would wait for the reader.
    with tempfile.TemporaryFile() as held:
        held.write(line + b"\n")
        held.seek(0)
        # A session of its own, so that stopping this program leaves a running request to AI Manager.
        return subprocess.Popen(command(checkout, os.geteuid() == 0), stdin=held, cwd="/", start_new_session=True)


def listen(fd: int, checkout: Path = CHECKOUT) -> None:
    for line in lines(fd):
        if line is None:
            say(f"dropped a request that is longer than {LIMIT // 1024} KB")
        elif not line.strip():
            say("dropped an empty line")
        else:
            try:
                start(line, checkout)
            except OSError as err:
                say(f"a request was not passed on: {err.strerror or err}")


def main() -> None:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        if forget_waiting(0):
            say("dropped what was sent while AI Manager was still starting")
        listen(0)
    except OSError as err:
        say(f"Home Assistant cannot send requests to AI Manager until it is restarted: {err.strerror or err}")
    # Standard input ended or cannot be read: stay, since the container stops when this program does.
    while True:
        signal.pause()


if __name__ == "__main__":
    main()
