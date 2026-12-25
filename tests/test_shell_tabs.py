"""The app's screen in Home Assistant: the tabs Chat, Admin and Terminal, what each frame loads and when."""

import json
import re
import shutil
import subprocess

import pytest

from conftest import APP

SHELL = APP / "rootfs" / "usr" / "share" / "ai-manager-shell"
INDEX = (SHELL / "index.html").read_text(encoding="utf-8")
SCRIPT = (SHELL / "shell.js").read_text(encoding="utf-8")
ORDER = ["chat", "admin", "terminal"]


def test_the_tabs_stand_in_the_order_chat_admin_terminal():
    assert re.findall(r'role="tab" id="tab-(\w+)" aria-controls="view-\1"', INDEX) == ORDER
    assert re.findall(r'<section id="view-(\w+)" role="tabpanel" aria-labelledby="tab-\1"', INDEX) == ORDER
    # Before the script runs, the first one is the one in sight.
    assert re.findall(r'aria-selected="(\w+)"', INDEX) == ["true", "false", "false"]
    assert re.findall(r'<section id="view-(\w+)"[^>]*\shidden>', INDEX) == ["admin", "terminal"]


def test_a_new_page_never_meets_an_old_script():
    """A browser that kept the script of before the Chat tab showed an empty screen with the new page: that script knows
    no such tab. The files are asked for under a name no older copy has, and are asked for again each time."""
    assert re.findall(r'(?:href|src)="(shell\.\w+)([^"]*)"', INDEX) == [("shell.css", "?v=2"), ("shell.js", "?v=2")]
    nginx = (APP / "rootfs" / "etc" / "nginx" / "nginx.conf").read_text(encoding="utf-8")
    for where in ("location = / {", r"location ~ ^/shell\.(css|js)$ {"):
        block = nginx[nginx.index(where):]
        assert 'add_header Cache-Control "no-cache";' in block[:block.index("}")], where


def test_the_chat_frame_may_do_what_yep_anywhere_needs():
    assert '<iframe id="chat" title="Chat" allow="clipboard-read; clipboard-write; fullscreen; microphone">' in INDEX
    assert not re.search(r"<iframe[^>]*\ssrc=", INDEX), "the script decides when a frame loads"


def test_the_chat_and_the_admin_say_that_they_are_starting():
    said = dict(re.findall(r'<section id="view-(\w+)"[^>]*>\s*<p class="starting" hidden>([^<]*)</p>', INDEX))
    assert said == {
        "chat": "Chat is starting. The first start installs the agents and the servers, which takes a few minutes. This "
                "page opens as soon as it answers.",
        "admin": "AI Manager is starting. The first start installs the agents and the servers, which takes a few "
                 "minutes. This page opens as soon as AI Manager answers."}
    assert re.findall(r'id="tab-(\w+)"[^>]*>\w+<span class="dot" hidden></span></button>', INDEX) == ["chat", "admin"]


# Stand-ins for the page, the storage, the network and the clock. A step is ["answer", {address: true}], ["tick"] (the
# timers run), ["click", tab] or ["key", tab, key]; after each, and at the start, the page is written down.
HARNESS = r"""
const vm = require("vm");
const { code, remembered, answers, steps } = JSON.parse(process.argv[1]);
const settle = () => new Promise(setImmediate);
function element(extra) {
  const listeners = {}, attrs = {};
  return Object.assign({ hidden: false, listeners, attrs, addEventListener: (type, fn) => { listeners[type] = fn; },
                         setAttribute: (name, value) => { attrs[name] = value; },
                         getAttribute: (name) => (name in attrs ? attrs[name] : null) }, extra);
}
const byId = {}, tabs = [], loads = [], store = remembered ? { "ai-manager-tab": remembered } : {};
let timers = [], focused = null;
for (const name of ["chat", "admin", "terminal"]) {
  const classes = new Set();
  const dot = name === "terminal" ? null : element({ hidden: true, classes,
    classList: { toggle: (word, on) => (on ? classes.add(word) : classes.delete(word)) } });
  const line = name === "terminal" ? null : element({ hidden: true });
  const tab = element({ id: "tab-" + name, dot, querySelector: () => dot, focus: () => { focused = name; } });
  tab.attrs["aria-controls"] = "view-" + name;
  tabs.push(tab);
  byId["tab-" + name] = tab;
  byId["view-" + name] = element({ line, querySelector: () => line });
  const frame = byId[name] = element({});
  Object.defineProperty(frame, "src", { set(value) { frame.attrs.src = value; loads.push(value); } });
}
const context = {
  document: { querySelectorAll: () => tabs, getElementById: (id) => byId[id] || null },
  localStorage: { getItem: (key) => store[key] ?? null, setItem: (key, value) => { store[key] = value; } },
  fetch: (url) => (answers[url] === undefined ? Promise.reject(new Error("no answer"))
                                              : Promise.resolve({ ok: answers[url] })),
  setTimeout: (fn, ms) => { timers.push({ fn, ms }); },
};
function now() {
  return { selected: tabs.filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.id.slice(4)),
           shown: ["chat", "admin", "terminal"].filter((n) => !byId["view-" + n].hidden),
           reachable: tabs.filter((t) => t.tabIndex === 0).map((t) => t.id.slice(4)),
           loads: [...loads], remembered: store["ai-manager-tab"], focused,
           dots: tabs.filter((t) => t.dot && !t.dot.hidden).map((t) => t.id.slice(4)),
           bad: tabs.filter((t) => t.dot && t.dot.classes.has("bad")).map((t) => t.id.slice(4)),
           lines: ["chat", "admin"].filter((n) => !byId["view-" + n].line.hidden),
           waits: timers.map((t) => t.ms).sort((a, b) => a - b) };
}
(async () => {
  vm.runInNewContext(code, context);
  await settle();
  const seen = [now()];
  for (const [what, arg, key] of steps) {
    if (what === "answer") Object.assign(answers, arg);
    if (what === "tick") { const due = timers; timers = []; due.forEach((t) => t.fn()); }
    if (what === "click") byId["tab-" + arg].listeners.click();
    if (what === "key") byId["tab-" + arg].listeners.keydown({ key, preventDefault() {} });
    await settle();
    seen.push(now());
  }
  console.log(JSON.stringify(seen));
})();
"""

UP = {"health": True, "chat/health": True}
node = pytest.mark.skipif(shutil.which("node") is None, reason="node runs the script")


def run(*steps, remembered=None, answers=UP):
    given = json.dumps({"code": SCRIPT, "remembered": remembered, "answers": answers, "steps": steps})
    done = subprocess.run(["node", "-e", HARNESS, given], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(done.stdout)


@node
def test_a_browser_that_remembers_no_tab_starts_on_the_chat():
    first, = run()
    assert first["selected"] == first["shown"] == first["reachable"] == ["chat"]
    assert first["remembered"] == "tab-chat"
    # The admin page loads unseen, the terminal only once it is shown.
    assert sorted(first["loads"]) == ["admin/", "chat/"]
    assert first["dots"] == first["lines"] == [] and first["waits"] == [30000, 30000]


@node
@pytest.mark.parametrize("remembered, tab, loads", [
    ("tab-terminal", "terminal", ["terminal/", "admin/"]), ("tab-admin", "admin", ["admin/"]),
    ("tab-chat", "chat", ["chat/", "admin/"]), ("tab-gone", "chat", ["chat/", "admin/"])])
def test_a_browser_starts_on_the_tab_it_remembers(remembered, tab, loads):
    first, = run(remembered=remembered)
    assert first["selected"] == first["shown"] == [tab]
    assert sorted(first["loads"]) == sorted(loads)


@node
def test_a_chat_that_does_not_answer_yet_says_so_and_loads_once_it_does():
    first, still, _, up = run(["tick"], ["answer", {"chat/health": True}], ["tick"],
                              answers={"health": True, "chat/health": False})
    assert first["loads"] == still["loads"] == ["admin/"]
    for seen in (first, still):
        assert seen["dots"] == seen["bad"] == seen["lines"] == ["chat"]
        assert seen["waits"] == [5000, 30000]
    assert up["loads"] == ["admin/", "chat/"]
    assert up["dots"] == up["bad"] == up["lines"] == []


@node
def test_the_chat_is_not_loaded_before_it_is_shown():
    first, shown, back = run(["click", "chat"], ["click", "terminal"], remembered="tab-terminal")
    assert "chat/" not in first["loads"]
    assert shown["loads"][-1] == "chat/" and shown["shown"] == ["chat"] and shown["remembered"] == "tab-chat"
    # Back and forth loads nothing again.
    assert back["loads"] == shown["loads"] and back["shown"] == ["terminal"]


@node
def test_a_chat_that_starts_while_another_tab_is_shown_waits_for_its_tab():
    first, later, shown = run(["tick"], ["click", "chat"], remembered="tab-admin", answers={"health": True,
                                                                                           "chat/health": True})
    assert first["loads"] == later["loads"] == ["admin/"]
    assert shown["loads"] == ["admin/", "chat/"]


@node
def test_a_loaded_chat_stays_while_the_server_restarts():
    first, _, down, _, up = run(["answer", {"chat/health": False}], ["tick"], ["answer", {"chat/health": True}],
                                ["tick"])
    assert down["dots"] == down["lines"] == ["chat"]
    assert up["dots"] == up["lines"] == []
    assert first["loads"] == down["loads"] == up["loads"]


@node
def test_the_admin_loads_and_says_it_is_starting_as_before():
    first, _, up = run(["answer", {"health": True}], ["tick"], answers={"chat/health": True})
    assert first["loads"] == ["chat/"] and first["dots"] == first["bad"] == first["lines"] == ["admin"]
    assert first["waits"] == [5000, 30000]
    # Unseen: the chat is the tab in sight.
    assert up["loads"] == ["chat/", "admin/"] and up["shown"] == ["chat"] and up["dots"] == up["lines"] == []


@node
def test_the_arrow_keys_go_through_the_tabs_in_their_order():
    seen = run(["key", "chat", "ArrowRight"], ["key", "admin", "ArrowRight"], ["key", "terminal", "ArrowRight"],
               ["key", "chat", "ArrowLeft"], ["key", "terminal", "ArrowLeft"])[1:]
    assert [step["selected"] for step in seen] == [["admin"], ["terminal"], ["chat"], ["terminal"], ["admin"]]
    assert [step["focused"] for step in seen] == ["admin", "terminal", "chat", "terminal", "admin"]
