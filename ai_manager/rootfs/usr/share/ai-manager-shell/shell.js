// The app's screen in Home Assistant: the terminal and the admin page, each in its tab.
// Both frames stay loaded, so switching tabs keeps the terminal session and the page as they were.
// The admin page is AI Manager's own, behind nginx. Until it answers /health, the Admin tab says it is starting.

const tabs = [...document.querySelectorAll('[role="tab"]')];
const frames = { "tab-terminal": ["terminal", "terminal/"], "tab-admin": ["admin", "admin/"] };
const starting = document.getElementById("starting");
const dot = document.getElementById("admin-dot");
let healthy = false;

function load(tab) {
  const [id, src] = frames[tab.id];
  const frame = document.getElementById(id);
  if (frame.getAttribute("src")) return;
  if (id === "admin" && !healthy) return; // opened by the health check below
  frame.src = src;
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

let first = document.getElementById("tab-terminal");
try { first = document.getElementById(localStorage.getItem("ai-manager-tab")) || first; } catch { /* private mode */ }
show(first, false);

// The page answers /health with "ok" once it runs. A dot on Admin and a line above its frame say it does not yet,
// or any more (an update restarts it).
async function check() {
  let ok = false;
  try {
    const res = await fetch("health", { cache: "no-store" });
    ok = res.ok;
  } catch { /* the page is starting */ }
  healthy = ok;
  starting.hidden = ok;
  dot.hidden = ok;
  dot.classList.toggle("bad", !ok);
  if (ok) load(document.getElementById("tab-admin"));
  setTimeout(check, ok ? 30000 : 5000);
}
check();
