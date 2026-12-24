"""A suite that a git started, a hook or `git rebase --exec`, leaves that git's repository alone.

Such a git gives its commands GIT_DIR, and every git a test then ran in a folder of its own took that repository
instead: a test's `git init` made the checkout bare, and a test's commit went onto the rebase's HEAD. The suite's
conftest drops those variables as it is imported, before any test runs.
"""

import os
import subprocess
import sys

from conftest import ROOT

#: A test of the suite that runs `git init` and `git commit` in a folder of its own.
A_GIT_TEST = "tests/test_app_files.py::test_the_image_keeps_the_bundle_of_the_deploy"


def test_a_tests_git_works_in_its_own_folder_whatever_git_started_the_suite(tmp_path):
    env = dict(os.environ)

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid", *args], env=env,
                              capture_output=True, text=True, check=True).stdout.strip()

    caller = tmp_path / "caller"
    git("init", "-q", str(caller))
    git("-C", str(caller), "commit", "-q", "--allow-empty", "-m", "the caller's")

    def state():
        return ((caller / ".git" / "config").read_bytes(), git("-C", str(caller), "rev-parse", "HEAD"),
                git("-C", str(caller), "for-each-ref"), git("-C", str(caller), "ls-files", "--stage"))

    before = state()
    # As `git rebase --exec` runs its command.
    started = {**env, "GIT_DIR": str(caller / ".git"), "GIT_INDEX_FILE": str(caller / ".git" / "index")}
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", A_GIT_TEST], cwd=ROOT,
                          env=started, capture_output=True, text=True, timeout=120, check=False)
    assert state() == before, "the caller's repository stays as it was"
    assert done.returncode == 0, done.stdout
