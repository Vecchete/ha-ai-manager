// The app's screen in Home Assistant: the chat, the admin page and the terminal, each in its tab.
// A frame stays loaded, so switching tabs keeps the conversation, the page and the terminal session as they were.

// Each tab's frame and address. A tab with a "health" address loads once that answers, and until then, or any more (an
// update restarts what is behind it), a dot on the tab and a line above its frame say so. "unseen": the frame loads
// before the tab is shown. The chat does not: Yep Anywhere is a big page.
const views = {
  "tab-chat": { frame: "chat", src: "chat/", health: "chat/health" },
  "tab-admin": { frame: "admin", src: "admin/", health: "health", unseen: true },
  "tab-terminal": { frame: "terminal", src: "terminal/" },
};
const tabs = [...document.querySelectorAll('[role="tab"]')];

function load(tab) {
  const view = views[tab.id];
  const frame = document.getElementById(view.frame);
  if (frame.getAttribute("src")) return; // the page inside reconnects by itself
  if (view.health && !view.ok) return; // opened by the health check below
  frame.src = view.src;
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
  try { localStorage.setItem("ai-manager-tab", tab.id); } catch { /* private mode */ }
}

tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => show(tab, false));
  tab.addEventListener("keydown", (e) => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (step) { e.preventDefault(); show(tabs[(i + step + tabs.length) % tabs.length], true); }
  });
});

let first = document.getElementById("tab-chat");
try { first = document.getElementById(localStorage.getItem("ai-manager-tab")) || first; } catch { /* private mode */ }
show(first, false);

async function check(tab) {
  const view = views[tab.id];
  let ok = false;
  try {
    const res = await fetch(view.health, { cache: "no-store" });
    ok = res.ok;
  } catch { /* it is starting */ }
  view.ok = ok;
  const dot = tab.querySelector(".dot");
  document.getElementById(tab.getAttribute("aria-controls")).querySelector(".starting").hidden = ok;
  dot.hidden = ok;
  dot.classList.toggle("bad", !ok);
  if (view.unseen || tab.getAttribute("aria-selected") === "true") load(tab);
  setTimeout(() => check(tab), ok ? 30000 : 5000);
}
tabs.filter((tab) => views[tab.id].health).forEach(check);
