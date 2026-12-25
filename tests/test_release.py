"""The workflows that test, build and publish the images."""

import os
import re
import subprocess
import sys

import pytest
import yaml

from conftest import APP, ROOT

BOOT = APP / "rootfs" / "usr" / "lib" / "ai-manager-boot"
sys.path.insert(0, str(BOOT))
import aim_boot  # noqa: E402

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


def step_of(job: str, words: str) -> dict:
    return next(step for step in RELEASE["jobs"][job]["steps"] if words in str(step.get("run", "")))


@pytest.mark.parametrize("job, words", [("prepare", "git ls-remote"), ("test", "git clone")])
def test_what_needs_the_engine_on_the_runner_reads_it_with_the_key(job, words):
    """The engine's repository is private. The key is read by the OpenSSH of Ubuntu 26.04, not by that of 24.04."""
    assert RELEASE["jobs"][job]["runs-on"] == "ubuntu-26.04"
    step = step_of(job, words)
    assert step["env"]["SERVICE_KEY"] == "${{ secrets.SERVICE_KEY }}"
    for line in ('tests/service_ssh.py "$RUNNER_TEMP/service-key"', "GIT_SSH_COMMAND=$ssh",
                 "repository=$ENGINE_REPOSITORY_SSH", "repository=$ENGINE_REPOSITORY\n"):
        assert line in step["run"], line
    assert RELEASE["env"]["ENGINE_REPOSITORY_SSH"] == "ssh://git@ssh.github.com:443/Vecchete/ai-manager-service.git"
    assert "ai-manager-service" not in str([s.get("with") for s in RELEASE["jobs"][job]["steps"]])


def test_the_build_names_the_commit_and_puts_no_copy_of_the_engine_in_the_context():
    assert 'echo "$ENGINE" > ai_manager/service.commit' in commands("build")
    assert "bundle" not in commands("build") and "git clone" not in commands("build")
    smoke = step_of("build", "tests/smoke_image.sh")
    assert smoke["env"]["SERVICE_KEY"] == "${{ secrets.SERVICE_KEY }}"


def test_a_pull_request_from_a_fork_leaves_out_what_needs_the_engine():
    info = step_of("prepare", "git ls-remote")
    assert info["env"]["FORK"] == "${{ github.event.pull_request.head.repo.fork }}"
    assert '[ -n "$engine" ] || [ "$FORK" = true ]' in info["run"]
    for job, words in (("test", "git clone"), ("build", "service.commit"), ("build", "tests/smoke_image.sh")):
        assert step_of(job, words)["if"] == "needs.prepare.outputs.engine != ''", words


def test_no_step_prints_the_key():
    for text in (*FILES.values(), (ROOT / "tests" / "smoke_image.sh").read_text(encoding="utf-8")):
        assert not re.search(r"(echo|printf|cat)[^\n|>]*\$\{?SERVICE_KEY|set -x|cat [^\n]*options\.json\b(?!')", text)


@pytest.mark.parametrize("key, code", [("", 0), ("aim_" + "A" * 43, 0), (" aim_" + "A" * 20 + "\n" + "A" * 23, 0),
                                       ("not a key", 1)])
def test_the_workflows_get_a_git_over_ssh_from_the_key(tmp_path, key, code):
    done = subprocess.run([sys.executable, str(ROOT / "tests" / "service_ssh.py"), str(tmp_path / "k")],
                          env={**os.environ, "SERVICE_KEY": key}, capture_output=True, text=True, check=False)
    assert done.returncode == code and "A" * 10 not in done.stdout + done.stderr
    if key.strip().startswith("aim_"):
        assert done.stdout == f"{tmp_path / 'k' / 'ssh'}\n" and os.access(tmp_path / "k" / "ssh", os.X_OK)
    else:
        assert done.stdout == "" and not (tmp_path / "k").exists()


def test_the_smoke_test_can_be_run():
    assert os.access(ROOT / "tests" / "smoke_image.sh", os.X_OK)


def test_the_smoke_test_waits_for_sentences_the_app_writes():
    """It runs only on GitHub, so a sentence changed in the app alone would stop a release. "update ended" is the
    service's own."""
    text = (ROOT / "tests" / "smoke_image.sh").read_text(encoding="utf-8")
    awaited = re.findall(r'(?m)^(?:closed|(?:until_true \d+ )?logged "\$name(?:-\w+)?") "([^"]+)"', text)
    assert len(awaited) == 7, awaited
    pages = [aim_boot.REFUSAL, *(aim_boot.key_page(why, key) for why in aim_boot.NO_SERVICE for key in ("", "aim_")),
             aim_boot.start_page("", None, True), aim_boot.start_page(None, ("refused", ()), False)]
    # logged() reads the log line by line.
    lines = [line for page in pages for line in page.splitlines()]
    lines += (BOOT / "aim_stdin.py").read_text(encoding="utf-8").splitlines()
    for words in awaited:
        if not words.startswith("update ended (rc="):
            assert any(words.removeprefix("[ai-manager ask] ") in line for line in lines), words


def test_the_smoke_test_checks_what_the_image_holds_and_a_wrong_key():
    text = (ROOT / "tests" / "smoke_image.sh").read_text(encoding="utf-8")
    for words in ("SERVICE_KEY", "ai_manager_key", "/data/options.json", "/usr/lib/ai-manager/service.commit", "-name '*.bundle'",
                  "-name .git", "with a wrong key it ended with", "merge-base --is-ancestor"):
        assert words in text, words
