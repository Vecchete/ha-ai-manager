import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "ai_manager"
DOCKERFILE = (APP / "Dockerfile").read_text(encoding="utf-8")


def build_arg(name: str) -> str:
    match = re.search(rf"^ARG {name}=(\S+)$", DOCKERFILE, re.M)
    assert match, f"the Dockerfile has no ARG {name}"
    return match.group(1)


@pytest.fixture(scope="session")
def service() -> Path:
    """A checkout of AI Manager that AIM_SERVICE_DIR names, for the tests that compare the app with it. Nothing is
    fetched: without it those tests are skipped."""
    local = os.environ.get("AIM_SERVICE_DIR")
    if not local or not Path(local).is_dir():
        pytest.skip("AIM_SERVICE_DIR names no checkout of AI Manager")
    return Path(local)
