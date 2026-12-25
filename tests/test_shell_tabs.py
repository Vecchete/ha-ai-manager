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
CSS = (SHELL / "shell.css").read_text(encoding="utf-8")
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


def test_the_chat_and_the_admin_have_a_line_and_a_dot_that_a_screen_reader_hears():
    # The line is always in the document, and empty, so that its change is heard.
    assert re.findall(r'<section id="view-(\w+)"[^>]*>\s*<p class="notice" role="status"></p>', INDEX) == ["chat", "admin"]
    dot = r'id="tab-(\w+)"[^>]*>\w+<span class="dot" role="img" aria-label="starting" hidden></span></button>'
    assert re.findall(dot, INDEX) == ["chat", "admin"]


def test_the_line_lies_over_the_frame_and_the_dot_shows_under_a_contrast_theme():
    assert "section { position: relative;" in CSS
    assert ".notice { position: absolute; top: 0; left: 0; right: 0; margin: 0;" in CSS
    # Nothing to say, nothing to see.
    assert ".notice:not(:empty) { padding:" in CSS and CSS.count("padding: 12px 16px") == 1
    # A border of a box without size: a contrast theme paints every background the same.
    assert ".dot { display: inline-block; width: 0; height: 0; border: 4px solid var(--warn);" in CSS
    assert ".dot.bad { border-color: var(--bad); }" in CSS


def test_under_a_contrast_theme_only_the_open_tab_has_the_line():
    """It draws a transparent border too, so every tab had one."""
    rules = CSS[CSS.index("@media (forced-colors: active) {"):]
    assert re.findall(r"\.tabs button(\S*) \{ border-bottom-color: (\w+); \}", rules[:rules.index("\n}")]) == [
        ("", "Canvas"), ('[aria-selected="true"]', "Highlight")]
    # After the rules it changes, or they would win.
    assert CSS.index("@media (forced-colors: active)") > CSS.index('.tabs button[aria-selected="true"] {')


def test_a_phone_with_its_keyboard_open_gets_the_whole_height():
    height = int(re.search(r"@media \(max-height: (\d+)px\) and \(pointer: coarse\) \{ \.bar \{ display: none; \} \}", CSS)[1])
    # About 200 px are left with the keyboard open, about 253 without it, where the tabs have to stay.
    assert 200 <= height < 253 and height == 220


# Stand-ins for the page, the storage, the history, the network and the clock. An answer is the status of an address,
# and of "busy" what it says, or a status, or "later": the question then waits for a step ["say", what]. An address
# without one does not get through. A step is ["answer", {address: status}],
# ["tick", times] (the timers run), ["click", tab], ["key", tab, key] or ["back", tab] (the browser goes to the history
# entry of that tab); after each, and at the start, the page is written down.
HARNESS = r"""
const vm = require("vm");
const { code, stored, answers, steps } = JSON.parse(process.argv[1]);
const settle = () => new Promise(setImmediate);
function element(extra) {
  const listeners = {}, attrs = {};
  return Object.assign({ hidden: false, listeners, attrs, addEventListener: (type, fn) => { listeners[type] = fn; },
                         setAttribute: (name, value) => { attrs[name] = value; },
                         getAttribute: (name) => (name in attrs ? attrs[name] : null) }, extra);
}
const byId = {}, tabs = [], loads = [], asked = [], history = [], said = [], events = {}, waiting = [];
const heard = (said) => (typeof said === "number" ? { ok: false, status: said }
                         : { ok: true, json: () => Promise.resolve(said) });
let timers = [], focused = null;
for (const name of ["chat", "admin", "terminal"]) {
  const classes = new Set();
  const dot = name === "terminal" ? null : element({ hidden: true, classes,
    classList: { toggle: (word, on) => (on ? classes.add(word) : classes.delete(word)) } });
  let text = "";
  const line = name === "terminal" ? null : element({});
  if (line) Object.defineProperty(line, "textContent", { get: () => text, set: (v) => { text = v; said.push(v); } });
  const label = name[0].toUpperCase() + name.slice(1);
  const tab = element({ id: "tab-" + name, textContent: label, dot, querySelector: () => dot,
                        focus: () => { focused = name; } });
  tab.attrs["aria-controls"] = "view-" + name;
  tabs.push(tab);
  byId["tab-" + name] = tab;
  byId["view-" + name] = element({ line, querySelector: () => line });
  byId[name] = frame(name);
}
// A frame that gets its address in the document, and not before it stands there, is written down as late.
function frame(name) {
  const made = element({ cloneNode: () => frame(name), replaceWith: (other) => { byId[name] = other; } });
  Object.defineProperty(made, "src", { set(value) {
    made.attrs.src = value;
    loads.push(byId[name] === made ? value + " late" : value);
  } });
  return made;
}
const context = {
  document: { querySelectorAll: () => tabs, getElementById: (id) => byId[id] || null },
  window: { addEventListener: (type, fn) => { events[type] = fn; } },
  history: { pushState: (state) => history.push(["push", state.tab]),
             replaceState: (state) => history.push(["replace", state.tab]) },
  localStorage: { getItem: (key) => stored[key] ?? null, setItem: (key, value) => { stored[key] = value; },
                  removeItem: (key) => { delete stored[key]; } },
  fetch: (url) => {
    asked.push(url);
    if (answers[url] === undefined) return Promise.reject(new Error("no answer"));
    if (url === "busy" && answers[url] === "later") return new Promise((resolve) => waiting.push(resolve));
    if (url === "busy") return Promise.resolve(heard(answers[url]));
    return Promise.resolve({ status: answers[url], ok: answers[url] < 300 });
  },
  setTimeout: (fn, ms) => { timers.push({ fn, ms }); },
};
function now() {
  const withLine = ["chat", "admin"];
  return { selected: tabs.filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.id.slice(4)),
           shown: ["chat", "admin", "terminal"].filter((n) => !byId["view-" + n].hidden),
           reachable: tabs.filter((t) => t.tabIndex === 0).map((t) => t.id.slice(4)),
           loads: [...loads], stored: { ...stored }, history: [...history], focused,
           busy: asked.filter((url) => url === "busy").length, said: said.length,
           lines: Object.fromEntries(withLine.map((n) => [n, byId["view-" + n].line.textContent])),
           dots: Object.fromEntries(withLine.map((n) => {
             const dot = byId["tab-" + n].dot;
             return [n, dot.hidden ? "" : [dot.attrs["aria-label"], dot.classes.has("bad") ? "bad" : ""].join(" ").trim()];
           })),
           waits: timers.map((t) => t.ms).sort((a, b) => a - b) };
}
(async () => {
  vm.runInNewContext(code, context);
  await settle();
  const seen = [now()];
  for (const [what, arg, key] of steps) {
    if (what === "answer") for (const [url, to] of Object.entries(arg)) {
      if (to === null) delete answers[url]; else answers[url] = to;
    }
    if (what === "tick") for (let i = 0; i < arg; i++) {
      const due = timers; timers = []; due.forEach((t) => t.fn()); await settle();
    }
    if (what === "say") waiting.splice(0).forEach((resolve) => resolve(heard(arg)));
    if (what === "click") byId["tab-" + arg].listeners.click();
    if (what === "key") byId["tab-" + arg].listeners.keydown({ key, preventDefault() {} });
    if (what === "back") events.popstate({ state: arg && { tab: "tab-" + arg } });
    await settle();
    seen.push(now());
  }
  console.log(JSON.stringify(seen));
})();
"""

PRESSED = "ai-manager-tab-pressed"
UP = {"health": 200, "chat/health": 200}
STARTING = "Chat is starting. It opens here by itself. The first start takes about ten minutes."
AGAIN = "Chat is starting again. It goes on here by itself."
STUCK = "Chat does not start. In Settings > Apps > AI Manager, restart the app or read its log."
node = pytest.mark.skipif(shutil.which("node") is None, reason="node runs the script")


def run(*steps, stored=None, answers=UP):
    given = json.dumps({"code": SCRIPT, "stored": stored or {}, "answers": answers, "steps": steps})
    done = subprocess.run(["node", "-e", HARNESS, given], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(done.stdout)


def chat(*statuses):
    """The steps in which Yep Anywhere answers one status after the other; None is a request that does not get through."""
    return [step for status in statuses for step in (["answer", {"chat/health": status}], ["tick", 1])]


@node
def test_a_browser_that_remembers_no_tab_starts_on_the_chat_and_a_load_remembers_nothing():
    first, = run()
    assert first["selected"] == first["shown"] == first["reachable"] == ["chat"]
    assert first["stored"] == {}
    # The admin page loads unseen, the terminal only once it is shown.
    assert sorted(first["loads"]) == ["admin/", "chat/"]
    assert first["lines"] == first["dots"] == {"chat": "", "admin": ""} and first["waits"] == [30000, 30000]


@node
@pytest.mark.parametrize("remembered, tab, loads", [
    ("tab-terminal", "terminal", ["terminal/", "admin/"]), ("tab-admin", "admin", ["admin/"]),
    ("tab-chat", "chat", ["chat/", "admin/"]), ("tab-gone", "chat", ["chat/", "admin/"]),
    ("view-admin", "chat", ["chat/", "admin/"])])
def test_a_browser_starts_on_the_tab_pressed_last(remembered, tab, loads):
    first, = run(stored={PRESSED: remembered})
    assert first["selected"] == first["shown"] == [tab]
    assert sorted(first["loads"]) == sorted(loads)


@node
def test_what_every_load_used_to_write_is_taken_away():
    first, = run(stored={"ai-manager-tab": "tab-terminal"})
    assert first["selected"] == ["chat"] and first["stored"] == {}


@node
def test_a_press_is_remembered_and_is_a_step_of_the_history():
    first, admin, again, terminal = run(["click", "admin"], ["click", "admin"], ["key", "admin", "ArrowRight"])
    assert first["history"] == [["replace", "tab-chat"]]
    assert admin["stored"] == {PRESSED: "tab-admin"}
    # A press on the open tab does nothing.
    assert again["history"] == admin["history"] == [["replace", "tab-chat"], ["push", "tab-admin"]]
    assert terminal["history"][2:] == [["push", "tab-terminal"]] and terminal["stored"] == {PRESSED: "tab-terminal"}


@node
def test_back_shows_the_tab_before_and_remembers_and_adds_nothing():
    _, admin, back, elsewhere = run(["click", "admin"], ["back", "chat"], ["back", None])
    assert back["selected"] == back["shown"] == elsewhere["shown"] == ["chat"]
    assert back["history"] == admin["history"] and back["stored"] == {PRESSED: "tab-admin"}
    assert back["focused"] == admin["focused"]


@node
def test_the_first_answer_of_a_start_says_so_over_an_empty_frame():
    first, later, _, up = run(["tick", 1], ["answer", {"chat/health": 200}], ["tick", 1],
                              answers={"health": 200, "chat/health": 503})
    for seen in (first, later):
        assert seen["lines"] == {"chat": STARTING, "admin": ""} and seen["dots"] == {"chat": "starting", "admin": ""}
        assert seen["loads"] == ["admin/"] and seen["waits"] == [5000, 30000]
        assert seen["said"] == 1, "a screen reader hears it once"
    assert up["lines"]["chat"] == up["dots"]["chat"] == "" and up["loads"] == ["admin/", "chat/"]
    assert up["waits"] == [30000, 30000]


SHORT = "Chat is starting. It opens here by itself."


@node
@pytest.mark.parametrize("said, line", [({"setup": True}, STARTING), ({"setup": False}, SHORT),
                                        ({"busy": False}, STARTING), (502, STARTING), (None, STARTING)])
def test_the_ten_minutes_are_left_out_only_once_the_first_setup_is_over(said, line):
    """An engine that does not know the word, or a page that does not answer, leaves the line whole."""
    answers = {"health": 200, "chat/health": 503} | ({} if said is None else {"busy": said})
    first, later = run(["tick", 3], answers=answers)
    assert first["lines"]["chat"] == later["lines"]["chat"] == line and later["said"] == 1


@node
def test_each_drawing_of_the_line_asks_anew_and_an_open_page_asks_nothing():
    seen = run(["tick", 1], ["answer", {"busy": {"setup": False}}], ["tick", 1], ["answer", {"chat/health": 200}],
               ["tick", 1], ["answer", {"chat/health": 503}], ["tick", 2],
               answers={"health": 200, "chat/health": 503, "busy": {"setup": True}})
    during, over, up, again = seen[1], seen[3], seen[5], seen[7]
    assert during["lines"]["chat"] == STARTING and over["lines"]["chat"] == SHORT and over["said"] == 2
    assert again["lines"]["chat"] == AGAIN and again["busy"] == up["busy"]


@node
@pytest.mark.parametrize("status", [502, 503, 504])
def test_an_open_page_rides_out_one_missed_answer_and_tells_from_the_second(status):
    seen = run(*chat(status, status, 200, status))
    one, two, up, after = seen[2], seen[4], seen[6], seen[8]
    assert one["lines"]["chat"] == one["dots"]["chat"] == "" and one["waits"] == [5000, 30000]
    assert two["lines"]["chat"] == AGAIN and two["dots"]["chat"] == "starting"
    # The page stays as it is, and an ok ends it: the count starts again.
    assert up["lines"]["chat"] == up["dots"]["chat"] == "" and up["loads"] == seen[0]["loads"]
    assert after["lines"]["chat"] == ""


@node
@pytest.mark.parametrize("other", [401, None, 404])
def test_any_other_answer_says_nothing_and_counts_nothing(other):
    seen = run(*chat(other, other, 503, other, 503, other))
    assert [step["lines"]["chat"] for step in seen[2::2]] == ["", "", "", "", AGAIN, AGAIN]
    empty = run(["tick", 3], answers={"health": 200} if other is None else {"health": 200, "chat/health": other})[-1]
    assert empty["lines"]["chat"] == empty["dots"]["chat"] == "" and empty["loads"] == ["admin/"]


def stuck(busy, more=()):
    """A Yep Anywhere that never starts: the first question and 179 ticks make 180 answers of 503."""
    answers = {"health": 200, "chat/health": 503} | ({} if busy is None else {"busy": {"busy": busy}})
    return run(["tick", 178], ["tick", 1], *more, answers=answers)


@node
@pytest.mark.parametrize("busy", [False, None])
def test_after_fifteen_minutes_it_says_that_it_does_not_start(busy):
    _, before, at, later, _, up = stuck(busy, [["tick", 200], ["answer", {"chat/health": 200}], ["tick", 1]])
    asked = before["busy"]  # for the welcome at the start, and for the words of the line
    assert before["lines"]["chat"] == STARTING
    assert at["lines"]["chat"] == STUCK and at["dots"]["chat"] == "does not start bad" and at["busy"] == asked + 1
    # The questions go on, "busy" is not asked again, and an ok ends it.
    assert later["lines"]["chat"] == STUCK and later["waits"] == [5000, 30000] and later["busy"] == asked + 1
    assert up["lines"]["chat"] == up["dots"]["chat"] == "" and up["loads"] == ["admin/", "chat/"]


@node
def test_while_an_update_runs_nothing_is_told_to_restart():
    seen = stuck(True, [["tick", 179], ["tick", 1], ["answer", {"busy": {"busy": False}}], ["tick", 180]])
    at, before_next, next_, idle = seen[2], seen[3], seen[4], seen[6]
    # Once for the welcome at the start, once for each of the 179 lines, and once to ask whether to tell.
    assert at["lines"]["chat"] == STARTING and at["dots"]["chat"] == "starting" and at["busy"] == 181
    # The count starts again.
    assert before_next["busy"] == 360 and next_["busy"] == 361 and next_["lines"]["chat"] == STARTING
    assert idle["lines"]["chat"] == STUCK and idle["busy"] == 541


@node
def test_an_open_page_that_never_comes_back_is_told_the_same():
    seen = run(["answer", {"chat/health": 503, "busy": {"busy": False}}], ["tick", 40], ["tick", 200])
    assert seen[2]["lines"]["chat"] == AGAIN and seen[3]["lines"]["chat"] == STUCK


@node
def test_the_admin_has_the_same_with_its_own_name():
    first, _, up = run(["answer", {"health": 200}], ["tick", 1], answers={"chat/health": 200, "health": 502})
    assert first["lines"] == {"chat": "", "admin": STARTING.replace("Chat", "Admin")}
    assert first["dots"] == {"chat": "", "admin": "starting"} and first["loads"] == ["chat/"]
    # Unseen: the chat is the tab in sight.
    assert up["loads"] == ["chat/", "admin/"] and up["shown"] == ["chat"] and up["lines"]["admin"] == ""


@node
def test_the_chat_is_not_loaded_before_it_is_shown():
    first, shown, back = run(["click", "chat"], ["click", "terminal"], stored={PRESSED: "tab-terminal"})
    assert "chat/" not in first["loads"]
    assert shown["loads"][-1] == "chat/" and shown["shown"] == ["chat"]
    # Back and forth loads nothing again.
    assert back["loads"] == shown["loads"] and back["shown"] == ["terminal"]


@node
def test_the_arrow_keys_go_through_the_tabs_in_their_order():
    seen = run(["key", "chat", "ArrowRight"], ["key", "admin", "ArrowRight"], ["key", "terminal", "ArrowRight"],
               ["key", "chat", "ArrowLeft"], ["key", "terminal", "ArrowLeft"])[1:]
    assert [step["selected"] for step in seen] == [["admin"], ["terminal"], ["chat"], ["terminal"], ["admin"]]
    assert [step["focused"] for step in seen] == ["admin", "terminal", "chat", "terminal", "admin"]


WELCOME = {"busy": False, "welcome": True}


@node
@pytest.mark.parametrize("remembered, tab", [(None, "chat"), ("tab-terminal", "terminal"), ("tab-admin", "admin")])
def test_a_new_install_opens_on_admin_and_remembers_nothing(remembered, tab):
    stored = {PRESSED: remembered} if remembered else {}
    first, = run(stored=dict(stored), answers=UP | {"busy": WELCOME})
    assert first["selected"] == first["shown"] == first["reachable"] == ["admin"]
    assert "admin/" in first["loads"] and first["focused"] is None
    # In place of the entry it began with, so that Back leads to no empty tab.
    assert first["history"] == [["replace", "tab-" + tab], ["replace", "tab-admin"]]
    assert first["stored"] == stored and first["busy"] == 1


@node
@pytest.mark.parametrize("said, asked", [({"busy": False}, 1), ({"busy": True, "welcome": False}, 1),
                                         (502, 2), (None, 2)])
def test_without_the_word_welcome_the_tab_stays(said, asked):
    """An install with an account, an engine that knows no welcome, and a page that does not answer "busy". The last
    two are asked once more when the admin page first answers, and never after that."""
    answers = UP | ({} if said is None else {"busy": said})
    first, later = run(["tick", 3], stored={PRESSED: "tab-terminal"}, answers=answers)
    for seen in (first, later):
        assert seen["selected"] == seen["shown"] == ["terminal"] and seen["busy"] == asked
        assert seen["history"] == [["replace", "tab-terminal"]] and seen["stored"] == {PRESSED: "tab-terminal"}


@node
def test_a_page_that_does_not_answer_yet_is_asked_again_once_admin_answers():
    first, waiting, _, up = run(["tick", 3], ["answer", {"health": 200, "busy": WELCOME}], ["tick", 1],
                                answers={"chat/health": 200, "health": 502, "busy": 502})
    assert first["selected"] == waiting["selected"] == ["chat"] and first["busy"] == waiting["busy"] == 1
    assert up["selected"] == up["shown"] == ["admin"] and up["busy"] == 2 and "admin/" in up["loads"]
    assert up["history"] == [["replace", "tab-chat"], ["replace", "tab-admin"]] and up["stored"] == {}


@node
def test_admin_answering_first_asks_nothing_beside_the_question_of_the_load():
    first, account = run(["say", {"busy": False}], answers=UP | {"busy": "later"})
    assert first["busy"] == account["busy"] == 1 and account["selected"] == ["chat"]
    # A question that got nothing is asked again, with the admin page answering by then.
    _, again, new = run(["say", 502], ["say", WELCOME], answers=UP | {"busy": "later"})
    assert again["busy"] == 2 and again["selected"] == ["chat"] and new["selected"] == ["admin"]


@node
@pytest.mark.parametrize("step, tab", [(["click", "terminal"], "terminal"), (["click", "chat"], "chat"),
                                       (["key", "chat", "ArrowLeft"], "terminal"), (["back", "chat"], "chat")])
def test_a_press_before_the_answer_wins(step, tab):
    _, pressed, answered = run(step, ["say", WELCOME], answers=UP | {"busy": "later"})
    assert answered["selected"] == answered["shown"] == [tab] and answered["history"] == pressed["history"]
    assert answered["busy"] == 1


@node
@pytest.mark.parametrize("said, tab", [({"welcome": False}, "chat"), (WELCOME, "admin")])
def test_only_the_first_answer_of_a_load_decides(said, tab):
    seen = run(["answer", {"busy": WELCOME, "health": 502}], ["tick", 2], ["answer", {"health": 200}], ["tick", 2],
               answers=UP | {"busy": said})
    assert seen[0]["selected"] == seen[-1]["selected"] == [tab]
    assert seen[-1]["busy"] == 1 and seen[-1]["history"] == seen[0]["history"]
