"""The program that passes the container's standard input on to AI Manager, run in temporary folders."""

import importlib.util
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

FILE = Path(__file__).resolve().parents[1] / "ai_manager" / "rootfs" / "usr" / "lib" / "ai-manager-boot" / "aim_stdin.py"
spec = importlib.util.spec_from_file_location("aim_stdin", FILE)
aim_stdin = importlib.util.module_from_spec(spec)
sys.modules["aim_stdin"] = aim_stdin
spec.loader.exec_module(aim_stdin)


def read_all(tmp_path, data: bytes) -> list:
    source = tmp_path / "input"
    source.write_bytes(data)
    with source.open("rb") as handle:
        return list(aim_stdin.lines(handle.fileno()))


def test_the_lines_come_one_by_one_and_a_long_one_is_told_apart(tmp_path):
    most = b"m" * aim_stdin.LIMIT
    data = b"one\n\n" + most + b"\n" + most + b"m\n" + b"x" * (5 * aim_stdin.LIMIT) + b"\nlast\nunfinished"
    assert read_all(tmp_path, data) == [b"one", b"", most, None, None, b"last"]


def checkout_with(tmp_path, script: str) -> Path:
    checkout = tmp_path / "ai-manager"
    (checkout / "commands").mkdir(parents=True)
    (checkout / "commands" / "ask").write_text(script, encoding="utf-8")
    return checkout


def wait_for(path: Path, seconds: float = 10) -> str:
    end = time.monotonic() + seconds
    while not path.exists():
        assert time.monotonic() < end, path
        time.sleep(0.01)
    return path.read_text(encoding="utf-8")


def test_each_line_starts_the_engines_command_with_that_line(tmp_path, monkeypatch, capsys):
    out = tmp_path / "out"
    out.mkdir()
    checkout = checkout_with(tmp_path, f'cat > "{out}/$$.part"; echo "$1" > "{out}/$$.arg"; '
                                       f'mv "{out}/$$.part" "{out}/$$.line"\n')
    monkeypatch.setattr(aim_stdin, "PATH", os.environ["PATH"])
    monkeypatch.setattr(aim_stdin.os, "geteuid", lambda: 1000)
    long = '{"id":"c","prompt":"' + "p" * 40000 + '"}'
    source = tmp_path / "input"
    source.write_bytes(('{"id":"a"}\n   \n' + "z" * (aim_stdin.LIMIT + 1) + "\n$(touch x) `y`\n" + long + "\n")
                       .encode())
    with source.open("rb") as handle:
        aim_stdin.listen(handle.fileno(), checkout)
    end = time.monotonic() + 10
    while len(list(out.glob("*.line"))) < 3 and time.monotonic() < end:
        time.sleep(0.01)
    got = sorted(path.read_text(encoding="utf-8") for path in out.glob("*.line"))
    assert got == sorted(['{"id":"a"}\n', "$(touch x) `y`\n", long + "\n"])
    assert {path.read_text(encoding="utf-8") for path in out.glob("*.arg")} == {"--from-home-assistant\n"}
    said = capsys.readouterr().out
    assert "empty line" in said and "longer than 64 KB" in said and "prompt" not in said


def test_it_does_not_wait_for_the_command(tmp_path, monkeypatch):
    checkout = checkout_with(tmp_path, "sleep 30\n")
    monkeypatch.setattr(aim_stdin, "PATH", os.environ["PATH"])
    monkeypatch.setattr(aim_stdin.os, "geteuid", lambda: 1000)
    before = time.monotonic()
    process = aim_stdin.start(b"{}", checkout)
    try:
        assert time.monotonic() - before < 5 and process.poll() is None
        assert os.getsid(process.pid) == process.pid  # stopping the program leaves it running
    finally:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def test_a_request_before_the_engine_is_there_is_dropped_with_a_word(tmp_path, capsys):
    assert aim_stdin.start(b'{"id":"secret-words"}', tmp_path / "nowhere") is None
    said = capsys.readouterr().out
    assert "dropped" in said and "secret-words" not in said


def test_what_waited_while_the_app_started_is_read_away(tmp_path):
    reading, writing = os.pipe()
    try:
        assert aim_stdin.forget_waiting(reading) == 0
        os.write(writing, b"old\nolder\n")
        assert aim_stdin.forget_waiting(reading) == 10
        os.write(writing, b"new\n")
        assert next(aim_stdin.lines(reading)) == b"new"
    finally:
        os.close(reading)
        os.close(writing)


def test_the_command_runs_as_the_agent_in_clean_surroundings_with_the_time_zone(tmp_path, monkeypatch):
    zone = tmp_path / "TZ"
    zone.write_text("Europe/Lisbon", encoding="utf-8")
    monkeypatch.setattr(aim_stdin, "TZ_FILE", zone)
    command = aim_stdin.command(Path("/data/app/ai-manager"), True)
    assert command[:6] == ["runuser", "-u", "agent", "--", "env", "-i"]
    assert command[-3:] == ["bash", "/data/app/ai-manager/commands/ask", "--from-home-assistant"]
    assert "HOME=/data/home" in command and "TZ=Europe/Lisbon" in command
    assert not [word for word in command if "TOKEN" in word]
    monkeypatch.setattr(aim_stdin, "TZ_FILE", tmp_path / "none")
    monkeypatch.delenv("TZ", raising=False)
    assert not [word for word in aim_stdin.command(Path("/x"), False) if word.startswith(("TZ=", "runuser"))]


@pytest.mark.parametrize("given", [b"", b'{"id":"x"}\n'])
def test_the_program_stays_when_standard_input_ends_and_stops_when_told(given):
    """The container stops when its command does."""
    process = subprocess.Popen([sys.executable, str(FILE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        process.stdin.write(given)
        process.stdin.close()
        with pytest.raises(subprocess.TimeoutExpired):
            process.wait(1.5)
        process.terminate()
        assert process.wait(5) == 0
    finally:
        process.kill()
