"""The workflows that test, build and publish the images."""

import os
import re

import pytest
import yaml

from conftest import APP, ROOT

FILES = {path.name: path.read_text(encoding="utf-8") for path in (ROOT / ".github" / "workflows").glob("*.yaml")}
RELEASE = yaml.safe_load(FILES["release.yaml"])
CONFIG = yaml.safe_load((APP / "config.yaml").read_text(encoding="utf-8"))


def commands(job: str) -> str:
    return "\n".join(str(step.get("run", "")) for step in RELEASE["jobs"][job]["steps"])


@pytest.mark.parametrize("name", sorted(FILES))
def test_every_action_is_pinned_by_commit(name):
    used = re.findall(r"uses: (\S+)", FILES[name])
    assert used and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", action) for action in used), used


def test_the_image_published_is_the_one_home_assistant_pulls():
    env = RELEASE["env"]
    assert CONFIG["image"] == f"{env['REGISTRY_PREFIX']}/{env['IMAGE_NAME']}"
    assert yaml.safe_load(env["ARCHITECTURES"]) == CONFIG["arch"]


def test_main_moves_only_once_anybody_can_pull_the_image():
    jobs = RELEASE["jobs"]
    assert jobs["manifest"]["needs"] == ["prepare", "build"] and jobs["promote"]["needs"] == ["prepare", "manifest"]
    assert jobs["build"]["needs"] == ["prepare", "test"]
    promote = commands("promote")
    assert promote.index("Change visibility") < promote.index("git push origin HEAD:main")
    assert "--force" not in promote
    others = "".join(commands(job) for job in jobs if job != "promote")
    assert "git push" not in others


def test_one_engine_commit_goes_into_both_images_and_is_named_there():
    assert "refs/heads/stable" in commands("prepare") and "refs/heads/main" in commands("prepare")
    build = next(step for step in RELEASE["jobs"]["build"]["steps"] if "build-image" in step.get("uses", ""))
    assert "io.ai-manager.engine-revision=${{ needs.prepare.outputs.engine }}" in build["with"]["labels"]
    assert build["with"]["cache-gha"] == "false"
    assert "tests/smoke_image.sh" in commands("build")


def test_the_smoke_test_can_be_run():
    assert os.access(ROOT / "tests" / "smoke_image.sh", os.X_OK)
