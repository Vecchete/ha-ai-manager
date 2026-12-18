"""The tab shell's bar follows the admin page's light or dark choice (Lucas, 2026-12-15): it reads the same
localStorage key, follows the browser without one, and switches live when the page's toggle changes it."""

import json
import re
import shutil
import subprocess

import pytest

from conftest import APP

SHELL = APP / "rootfs" / "usr" / "share" / "ai-manager-shell"
INDEX = (SHELL / "index.html").read_text(encoding="utf-8")
CSS = (SHELL / "shell.css").read_text(encoding="utf-8")
SCRIPT = re.search(r"<script>(.*?)</script>", INDEX, re.S).group(1)


def test_the_shell_no_longer_pins_the_dark_color_scheme():
    assert '<meta name="color-scheme" content="dark">' not in INDEX
    assert '<meta name="color-scheme" content="light dark">' in INDEX


def test_the_shell_reads_the_page_s_key_before_the_first_paint():
    head = INDEX.split("</head>", 1)[0]
    assert 'var KEY = "ai-manager-theme";' in SCRIPT and head.index("<script>") < head.index('rel="stylesheet"')
    assert 'v === "light" || v === "dark"' in SCRIPT, "only the page's two values count"
    assert 'prefers-color-scheme: dark' in SCRIPT and 'addEventListener("storage"' in SCRIPT


def test_the_bar_uses_home_assistant_s_colors_in_both_modes():
    light = CSS.split(":root {", 1)[1].split("}", 1)[0]
    dark = CSS.split(':root[data-theme="dark"] {', 1)[1].split("}", 1)[0]
    for token in ("--bar: #ffffff", "--ink: #212121", "--blue: #009ac7"):
        assert token in light, token
    for token in ("--bar: #1c1c1c", "--ink: #e1e1e1", "--page: #111111"):
        assert token in dark, token
    assert "@media (prefers-color-scheme: dark)" in CSS and ":root:not([data-theme])" in CSS
    assert "#03a9f4" not in CSS and "#f3f5f8" not in CSS and "#fff7e0" not in CSS, "nothing left from the light-only bar"
    assert ".tabs button[aria-selected=\"true\"] { color: var(--ink); border-bottom-color: var(--blue);" in CSS


def test_the_terminal_keeps_its_own_dark_background():
    assert "#terminal { background: var(--term); }" in CSS and "--term: #111318;" in CSS
    assert "--term" not in CSS.split(':root[data-theme="dark"]', 1)[1].split("}", 1)[0]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the script")
def test_the_script_follows_the_choice_then_the_browser_and_the_storage_event():
    """Runs the head script against stand-ins for the page: no key follows the browser, a key wins, and a storage
    event for the key changes the mode live."""
    harness = r"""
const vm = require("vm");
const code = process.argv[1];
function run(stored, dark) {
  const attrs = {}; const listeners = {}; let mql = { matches: dark, addEventListener: (t, f) => { mql.fn = f; } };
  const store = { value: stored };
  const win = { localStorage: { getItem: () => store.value }, matchMedia: () => mql,
                addEventListener: (type, fn) => { listeners[type] = fn; } };
  win.window = win;
  const doc = { documentElement: { setAttribute: (k, v) => { attrs[k] = v; } } };
  vm.runInNewContext(code, { window: win, document: doc, localStorage: win.localStorage, matchMedia: win.matchMedia });
  return { attrs, store, listeners, mql };
}
const out = {};
out.noneLight = run(null, false).attrs["data-theme"];
out.noneDark = run(null, true).attrs["data-theme"];
out.storedLight = run("light", true).attrs["data-theme"];
out.storedDark = run("dark", false).attrs["data-theme"];
out.junk = run("sepia", false).attrs["data-theme"];
const live = run("light", false);
live.store.value = "dark"; live.listeners.storage({ key: "ai-manager-theme" });
out.afterStorage = live.attrs["data-theme"];
live.store.value = null; live.mql.matches = true; live.listeners.storage({ key: "ai-manager-theme" });
out.afterClear = live.attrs["data-theme"];
live.store.value = "light"; live.listeners.storage({ key: "something-else" });
out.otherKey = live.attrs["data-theme"];
console.log(JSON.stringify(out));
"""
    done = subprocess.run(["node", "-e", harness, SCRIPT], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == {"noneLight": "light", "noneDark": "dark", "storedLight": "light",
                                       "storedDark": "dark", "junk": "light", "afterStorage": "dark",
                                       "afterClear": "dark", "otherKey": "dark"}
