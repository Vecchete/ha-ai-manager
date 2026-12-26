// The app's screen in Home Assistant: the chat, the admin page and the terminal, each in its tab.
// A frame stays loaded, so switching tabs keeps the conversation, the page and the terminal session as they were.

// Each tab's frame and address. A tab with a "health" address loads once that answers, and tells with a line over its
// frame and a dot on the tab when it starts. "unseen": the frame loads before the tab is shown. The chat does not: Yep
// Anywhere is a big page.
const views = {
  "tab-chat": { frame: "chat", src: "chat/", health: "chat/health", asks: true },
  "tab-admin": { frame: "admin", src: "admin/", health: "health", unseen: true, welcomes: true },
  "tab-terminal": { frame: "terminal", src: "terminal/" },
};
// What the line says, with the word of the tab in it: "starting" over an empty frame, "again" over a page that is open,
// "stuck" when it should have started long ago.
const words = {
  starting: (name, first) =>
    `${name} is starting. It opens here by itself.${first ? " The first start takes about ten minutes." : ""}`,
  again: (name) => `${name} is starting again. It goes on here by itself.`,
  stuck: (name) => `${name} does not start. In Settings > Apps > AI Manager, restart the app or read its log.`,
};
// Fifteen minutes of one question every five seconds. Counted and not timed: a phone that slept asked nothing.
const TOO_MANY = 180;
const PRESSED = "ai-manager-tab-pressed";
const tabs = [...document.querySelectorAll('[role="tab"]')];
// Whether this load may still open Admin for a new install's welcome.
let undecided = true;

// The dot on the tab Terminal: an agent there waits for a person. The admin page knows it, and keeps when somebody last
// saw the Terminal, so that every browser knows the same. "open" tells it that the person sees the Terminal now: its tab
// chosen and the page in sight.
const terminal = document.getElementById("tab-terminal");
let open = false;
// Counts what changed what the person sees: an answer to a question from before says nothing about now.
let turn = 0;
// The last "open" of a Terminal that was left. No question may overtake it.
let leaving = null;

function load(tab) {
  const view = views[tab.id];
  const frame = document.getElementById(view.frame);
  if (frame.getAttribute("src")) return; // the page inside reconnects by itself
  if (view.health && !view.ok) return; // opened by the health check below
  // A new frame, made with its address: one that gets it later leaves its first, empty page in Safari's history, and Back
  // ended there.
  const page = frame.cloneNode();
  page.src = view.src;
  frame.replaceWith(page);
}

function show(tab, focus) {
  for (const t of tabs) {
    const on = t === tab;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
  }
  load(tab);
  if (focus) tab.focus();
  look();
}

function inSight() {
  return document.visibilityState !== "hidden";
}

function mark(waits) {
  terminal.querySelector(".dot").hidden = !waits;
  const heard = document.getElementById("heard");
  const text = waits ? "An agent in the Terminal waits for you." : "";
  if (heard.textContent !== text) heard.textContent = text; // a screen reader hears it once
}

async function ask() {
  await leaving;
  if (!inSight()) return;
  const at = turn;
  const said = await busy(open ? "?terminal=open" : "?terminal=closed");
  if (said && at === turn) mark(said.terminal === true);
}

// What the person sees may have changed. gone: the page is being closed.
function look(gone) {
  const before = open;
  open = !gone && inSight() && terminal.getAttribute("aria-selected") === "true";
  turn += 1;
  if (open) mark(false);
  // What was on the screen up to now is seen. The question gets through though the page goes away.
  else if (before) leaving = busy("?terminal=open", true);
  if (!gone) ask();
}

// A person's choice, and only that, is remembered. Each one is a step of the history, so that a phone's Back shows the
// tab before.
function press(tab, focus) {
  undecided = false; // a tab the person chose is never taken from them, the open one neither
  if (tab.getAttribute("aria-selected") === "true") return;
  history.pushState({ tab: tab.id }, "");
  show(tab, focus);
  try { localStorage.setItem(PRESSED, tab.id); } catch { /* private mode */ }
}

tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => press(tab, false));
  tab.addEventListener("keydown", (e) => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (step) { e.preventDefault(); press(tabs[(i + step + tabs.length) % tabs.length], true); }
  });
});

window.addEventListener("popstate", (e) => {
  const tab = tabs.find((t) => t.id === e.state?.tab);
  if (!tab) return;
  undecided = false;
  show(tab, false);
});

let remembered = null;
try {
  // Written at every load, so it says nothing about what anybody chose.
  localStorage.removeItem("ai-manager-tab");
  remembered = localStorage.getItem(PRESSED);
} catch { /* private mode */ }
const first = tabs.find((t) => t.id === remembered) || document.getElementById("tab-chat");
history.replaceState({ tab: first.id }, "");
show(first, false);

// Puts the words of a state on a tab, or takes them away.
function say(tab, state, first) {
  const view = views[tab.id];
  const line = document.getElementById(tab.getAttribute("aria-controls")).querySelector(".notice");
  const text = state ? words[state](tab.textContent.trim(), first) : "";
  view.said = state;
  if (line.textContent !== text) line.textContent = text; // a screen reader hears each change once
  const dot = tab.querySelector(".dot");
  dot.hidden = !state;
  dot.classList.toggle("bad", state === "stuck");
  dot.setAttribute("aria-label", state === "stuck" ? "does not start" : "starting");
}

// What the admin page says about itself, or null when it does not answer. keepalive: a question that a page being
// closed still sends.
async function busy(about = "", keepalive = false) {
  try {
    const res = await fetch("busy" + about, { cache: "no-store", keepalive });
    return res.ok ? await res.json() : null;
  } catch { return null; }
}

// A new install without an AI account opens on Admin, where its welcome is. The first answer decides, and the tab is
// shown before it comes, so nobody waits for it. Not remembered and no step of the history: nobody pressed anything,
// and Back must not lead to a Chat that can't answer yet.
async function welcome() {
  const said = await busy();
  if (!said || !undecided) return;
  undecided = false;
  if (said.welcome !== true) return;
  const tab = document.getElementById("tab-admin");
  history.replaceState({ tab: tab.id }, "");
  show(tab, false);
}
const atLoad = welcome();

// The web server said that nothing answers behind it.
async function missed(tab) {
  const view = views[tab.id];
  view.ok = false;
  view.missed += 1;
  if (view.said === "stuck") return;
  if (view.missed === TOO_MANY) {
    // An update or the first installation runs: a slow one must not be told to restart.
    if ((await busy())?.busy === true) view.missed = 0;
    else return say(tab, "stuck");
  }
  // A page that is open rides out one missed answer.
  const open = document.getElementById(view.frame).getAttribute("src");
  if (view.missed < (open ? 2 : 1)) return;
  if (open) return say(tab, "again");
  // The ten minutes are the first setup's: left out only when AI Manager says, each time anew, that it is over. The
  // Admin's own line asks nothing: what would answer is what is missing.
  say(tab, "starting", !view.asks || (await busy())?.setup !== false);
}

async function check(tab) {
  const view = views[tab.id];
  let status = 0;
  try {
    status = (await fetch(view.health, { cache: "no-store" })).status;
  } catch { /* the request did not get through */ }
  const ok = status >= 200 && status < 300;
  if (ok) {
    view.ok = true;
    view.missed = 0;
    say(tab, "");
    // On a new install the admin page may not have answered at the load: asked once more, when it first answers.
    if (view.welcomes) {
      view.welcomes = false;
      atLoad.then(() => undecided && welcome());
    }
    if (view.unseen || tab.getAttribute("aria-selected") === "true") load(tab);
  } else if (status === 502 || status === 503 || status === 504) {
    await missed(tab);
  } // anything else, such as a session that ran out, says nothing about a start
  setTimeout(() => check(tab), ok ? 30000 : 5000);
}
tabs.filter((tab) => views[tab.id].health).forEach((tab) => {
  views[tab.id].missed = 0;
  check(tab);
});

document.addEventListener("visibilitychange", () => look());
window.addEventListener("pagehide", () => look(true));
window.addEventListener("pageshow", (e) => { if (e.persisted) look(); });
(function again() {
  setTimeout(() => { ask(); again(); }, 10000);
})();
