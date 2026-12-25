"""The tab shell's bar follows the admin page's light or dark choice (Lucas, 2026-12-15): it reads the same
localStorage key, takes the mode of the Home Assistant around it without one, else the browser's, and switches live
when one of them changes, so that the bar and the page always agree."""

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
    for token in ("--bar: #ffffff", "--ink: #141414", "--ink-soft: #5e5e5e", "--blue: #009ac7", "--link: #006787"):
        assert token in light, token
    # A frame that is not loaded yet, or still loading, has the page's ground, not a white one in the dark.
    assert "#chat, #admin { background: var(--page); }" in CSS
    # A tab's dot is Home Assistant's amber while it starts and its red when it does not answer, in both modes.
    assert "--warn: #ffa600" in light and "--bad: #db4437" in light
    assert "--notice: rgba(255, 166, 0, 0.12)" in light and CSS.count("--notice:") == 1
    for token in ("--bar: #1c1c1c", "--ink: #e1e1e1", "--page: #111111", "--link: #37c8fd"):
        assert token in dark, token
    assert "@media (prefers-color-scheme: dark)" in CSS and ":root:not([data-theme])" in CSS
    assert "#03a9f4" not in CSS and "#f3f5f8" not in CSS and "#fff7e0" not in CSS, "nothing left from the light-only bar"
    # The tab in sight has the words of a link, as the page in sight in the sidebar and Home Assistant's own tabs.
    assert ".tabs button[aria-selected=\"true\"] { color: var(--link); border-bottom-color: var(--blue);" in CSS
    assert CSS.count("--link: #37c8fd") == 2, "the dark one, also before the script"


@pytest.mark.parametrize("name", ["yep-starting.html", "genieacs-not-running.html"])
def test_the_page_of_a_stopped_program_has_the_bar_s_colors(name):
    page = (SHELL / name).read_text(encoding="utf-8")
    light, dark = (re.findall(r"(--[a-z-]+): ([^;]+);", block) for block in re.findall(r":root \{([^}]*)\}", page))
    assert light and [name for name, _ in light] == [name for name, _ in dark]
    shell = (CSS.split(":root {", 1)[1].split("}", 1)[0], CSS.split(':root[data-theme="dark"] {', 1)[1].split("}", 1)[0])
    for own, there in zip((light, dark), shell):
        for name, color in own:
            assert f"{name}: {color}" in there, name


def test_the_terminal_keeps_its_own_dark_background():
    assert "#terminal { background: var(--term); }" in CSS and "--term: #111318;" in CSS
    assert "--term" not in CSS.split(':root[data-theme="dark"]', 1)[1].split("}", 1)[0]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the script")
def test_without_a_choice_the_bar_takes_the_mode_of_the_home_assistant_around_it():
    """The same rule as the admin page's: a kept choice, then Home Assistant, then the browser."""
    harness = r"""
const vm = require("vm");
const code = process.argv[1];
function run({ above = null, dark = false, stored = null }) {
  const attrs = {}; const listeners = {}; const watchers = [];
  const win = { localStorage: { getItem: () => stored }, matchMedia: () => ({ matches: dark, addEventListener() {} }),
                addEventListener: (type, fn) => { listeners[type] = fn; } };
  win.window = win;
  win.MutationObserver = function (fn) {
    this.observe = (node, options) => watchers.push({ node, filter: options.attributeFilter.join(), fn, on: true });
    this.disconnect = () => watchers.forEach((w) => { w.on = false; });
  };
  const ha = above && { spec: above, document: { documentElement: {},
    querySelector: () => above.meta ? { getAttribute: () => above.meta } : null },
    CSS: { supports: (name, value) => name === "color" && !/gradient|url/.test(value) },
    getComputedStyle: () => ({ backgroundColor: above.ground || "rgba(0, 0, 0, 0)",
                               getPropertyValue: () => above.variable || "#fafafa" }) };
  if (ha) ha.parent = ha;
  if (above && above.foreign) Object.defineProperty(ha, "document", { get() { throw new Error("SecurityError"); } });
  win.parent = ha || win;
  const doc = { documentElement: { setAttribute: (k, v) => { attrs[k] = v; } } };
  vm.runInNewContext(code, { window: win, document: doc, localStorage: win.localStorage, matchMedia: win.matchMedia });
  return { mode: () => attrs["data-theme"], watchers, listeners, above };
}
const LIGHT = "rgb(250, 250, 250)", DARK = "rgb(17, 17, 17)";
const out = {};
out.haDark = run({ above: { ground: DARK } }).mode();
out.haLight = run({ above: { ground: LIGHT }, dark: true }).mode();
out.ownNavy = run({ above: { ground: "rgb(10, 20, 80)" } }).mode();
out.meta = run({ above: { meta: "dark" } }).mode();
// No plain color: half transparent, or a gradient, under which the root keeps the color of the theme before.
out.halfTransparent = run({ above: { ground: "rgba(250, 250, 250, 0.9)" }, dark: true }).mode();
out.gradient = run({ above: { ground: LIGHT, variable: "linear-gradient(red, blue)" }, dark: true }).mode();
out.darkGradient = run({ above: { ground: LIGHT, variable: "linear-gradient(red, blue)", meta: "dark" } }).mode();
out.foreign = run({ above: { foreign: true }, dark: true }).mode();
out.kept = run({ above: { ground: DARK }, stored: "light" }).mode();
const live = run({ above: { ground: LIGHT } });
live.above.ground = DARK; live.watchers[0].fn();
out.after = live.mode();
out.watched = live.watchers[0].filter;
live.listeners.pagehide();
out.off = live.watchers.every((w) => !w.on);
console.log(JSON.stringify(out));
"""
    done = subprocess.run(["node", "-e", harness, SCRIPT], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == {"haDark": "dark", "haLight": "light", "ownNavy": "dark", "meta": "dark",
                                       "halfTransparent": "dark", "gradient": "dark", "darkGradient": "dark",
                                       "foreign": "dark", "kept": "light", "after": "dark", "watched": "style",
                                       "off": True}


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
