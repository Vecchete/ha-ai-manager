#!/usr/bin/env python3
"""Make git able to read AI Manager's repository with the key in the variable SERVICE_KEY, for the workflows.

    tests/service_ssh.py FOLDER

It writes the key folder in FOLDER with the boot's own code and prints the path of its `ssh`, for GIT_SSH_COMMAND.
Without the variable it prints nothing. The key itself is never printed.
"""

import importlib.util
import os
import sys
from pathlib import Path

BOOT = Path(__file__).resolve().parents[1] / "ai_manager" / "rootfs" / "usr" / "lib" / "ai-manager-boot" / "aim_boot.py"


def main(folder: str) -> int:
    key = "".join(os.environ.get("SERVICE_KEY", "").split())
    if not key:
        return 0
    spec = importlib.util.spec_from_file_location("aim_boot", BOOT)
    boot = importlib.util.module_from_spec(spec)
    sys.modules["aim_boot"] = boot
    spec.loader.exec_module(boot)
    if not boot.SERVICE_KEY.fullmatch(key):
        print("SERVICE_KEY is not an AI Manager key", file=sys.stderr)
        return 1
    target = Path(folder).resolve()
    boot.write_key_folder(target, key)
    print(target / "ssh")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
