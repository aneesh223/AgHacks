/* BiteCount Auto dispatch UI. Polls /api/state and /api/ledger every
   second and renders the queue, the SIMULATED mission status, and the
   read-only ledger. No numbers are invented here: every figure comes
   from the server. Orders and savings are CUT from the UI. */

let state = null;
let ledger = [];

const $ = (id) => document.getElementById(id);

async function api(path, opts) {
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || ("request failed: " + path));
  return data;
}

function post(path, body) {
  return api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
}

function esc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

const STATUS_LABELS = { spraying: "at goal (simulated activity)" };

function statusLabel(status) {
  return STATUS_LABELS[status] || status;
}

function renderTasks() {
  const list = $("task-list");
  const tasks = state.tasks || [];
  if (!tasks.length) {
    list.innerHTML = '<div class="empty">No tasks yet. Load demo hotspots ' +
      "or wait for build/map3d/hotspots.json.</div>";
    return;
  }
  list.innerHTML = tasks.map((t) => {
    const frac = t.activity_planned_seconds > 0
      ? Math.min(1, t.activity_seconds / t.activity_planned_seconds) : 0;
    const pct = Math.round(frac * 100);
    const paused = t.activity_paused
      ? '<div class="paused-note">PAUSED: SYNTHETIC inhibit is on. ' +
        "Timer stopped, resumes when it clears.</div>" : "";
    let buttons = "";
    if (t.status === "queued") {
      buttons = '<button data-dispatch="' + esc(t.task_id) +
        '">Dispatch this task</button>';
    }
    if (t.status === "en_route" || t.status === "spraying") {
      buttons = '<button data-stop="' + esc(t.task_id) +
        '">Stop early</button>';
    }
    if (t.status === "blocked") {
      buttons = '<button data-retry="' + esc(t.task_id) + '">Retry</button>' +
        '<span class="hint">Blocked: ' + esc(t.blocked_reason) + "</span>";
    }
    return '<div class="card task ' +
      (t.tier === "TREAT NOW" ? "treat-now" : "treat-soon") + '">' +
      "<h3>Zone " + esc(t.zone) + ": " + esc(t.task_id) + "</h3>" +
      '<span class="status ' + esc(t.status) + '">' +
      esc(statusLabel(t.status)) + "</span> " +
      '<span class="badge">PRIORITY ' + esc(t.priority) + "</span> " +
      '<span class="badge">TIER ' + esc(t.tier) + "</span> " +
      '<span class="badge' + (String(t.source).indexOf("DEMO") >= 0
        ? " demo" : "") + '">' + esc(t.source) + "</span>" +
      '<div class="meta">Emitted goal (' + esc(t.goal.x_m) + ", " +
      esc(t.goal.y_m) + ") m, arrival tolerance " +
      esc(t.goal.tolerance_m) + " m<br>" +
      "Arrival does not authorize treatment.</div>" +
      paused +
      '<div class="progress"><div style="width:' + pct + '%"></div></div>' +
      '<div class="hint">SIMULATED activity timer: ' + pct + "% (" +
      Math.round(t.activity_seconds) + " of " +
      Math.round(t.activity_planned_seconds) + " s planned)</div>" +
      '<div class="row">' + buttons + "</div></div>";
  }).join("");
  list.querySelectorAll("[data-dispatch]").forEach((b) => {
    b.onclick = () => post("/api/tasks/" + b.dataset.dispatch + "/dispatch")
      .then(refresh).catch((e) => alert(e.message));
  });
  list.querySelectorAll("[data-stop]").forEach((b) => {
    b.onclick = () => post("/api/tasks/" + b.dataset.stop + "/stop")
      .then(refresh).catch((e) => alert(e.message));
  });
  list.querySelectorAll("[data-retry]").forEach((b) => {
    b.onclick = () => post("/api/tasks/" + b.dataset.retry + "/retry")
      .then(refresh).catch((e) => alert(e.message));
  });
}

/* Legacy CUT ordering fields still logged by the server. Hidden here;
   the CSV download keeps the full record. */
const LEGACY_DETAIL_KEYS = ["product_id", "product_used", "product_qty",
  "total_usd"];

function renderLedger() {
  const list = $("ledger-list");
  if (!ledger.length) {
    list.innerHTML = '<div class="empty">No activity logged yet.</div>';
    return;
  }
  list.innerHTML = ledger.slice().reverse().map((e) => {
    let shown = null;
    if (e.detail && typeof e.detail === "object") {
      shown = {};
      Object.keys(e.detail).forEach((k) => {
        if (LEGACY_DETAIL_KEYS.indexOf(k) < 0) shown[k] = e.detail[k];
      });
    } else if (e.detail) {
      shown = e.detail;
    }
    const detail = shown ? esc(JSON.stringify(shown)) : "";
    return '<div class="ledger-entry"><span class="ts">' + esc(e.ts) +
      '</span> <span class="ev">' + esc(e.event) + "</span>" +
      (e.task_id ? " <span>" + esc(e.task_id) + "</span>" : "") +
      (detail ? "<br>" + detail : "") + "</div>";
  }).join("");
}

function renderMission() {
  const r = state.robot;
  const tasks = state.tasks || [];
  const active = tasks.find((t) => t.task_id === r.active_task_id);
  const counts = {};
  tasks.forEach((t) => { counts[t.status] = (counts[t.status] || 0) + 1; });
  const countText = Object.keys(counts).map((k) =>
    esc(statusLabel(k)) + " " + counts[k]).join(", ") || "no tasks";
  $("mission-status").innerHTML =
    '<div class="meta">Driver: ' + esc(r.driver) + " (SIMULATED plumbing)" +
    "<br>Active task: " + (active
      ? esc(active.task_id) + ", " + esc(statusLabel(active.status)) +
        (r.moving ? ", moving" : "")
      : "none") +
    "<br>Robot position (" + esc(r.position.x_m) + ", " +
    esc(r.position.y_m) + ") m, from the SIMULATED driver" +
    "<br>Tasks: " + countText +
    "<br>Inhibit: " + (state.inhibit.inhibited ? "ON (SYNTHETIC input)"
      : "off") +
    "<br>Ledger events: " + esc(state.ledger_events) +
    "<br>Localization authorization: not provided by this UI.</div>";
}

function render() {
  if (!state) return;
  $("driver-badge").textContent = "DRIVER: " + state.robot.driver;
  const dataBadge = $("data-badge");
  const src = state.hotspots_source || "";
  dataBadge.textContent = src.indexOf("DEMO") >= 0
    ? "DEMO DATA" : (state.hotspots.length ? "LIVE HOTSPOTS" : "NO HOTSPOTS");
  dataBadge.classList.toggle("demo", src.indexOf("DEMO") >= 0);
  const banner = $("inhibit-banner");
  if (state.inhibit.inhibited) {
    banner.classList.remove("hidden");
    $("inhibit-detail").textContent =
      (state.inhibit.reason || "") +
      (state.inhibit.source ? (" Source: " + state.inhibit.source + ".") : "");
  } else {
    banner.classList.add("hidden");
  }
  const r = state.robot;
  $("robot-line").textContent =
    "Robot at (" + r.position.x_m + ", " + r.position.y_m + ") m. " +
    (r.active_task_id
     ? ("Working on " + r.active_task_id + (r.moving ? ", moving." : ", at goal."))
     : "Idle at depot.") +
    " Driver: " + r.driver + ". Sim speed: " + state.sim_speed + "x.";
  renderTasks();
  renderMission();
  renderLedger();
}

async function refresh() {
  try {
    state = await api("/api/state");
    const led = await api("/api/ledger");
    ledger = led.ledger || [];
    render();
  } catch (e) {
    console.warn("state refresh failed", e);
  }
}

document.querySelectorAll(".tabs button").forEach((b) => {
  b.onclick = () => {
    document.querySelectorAll(".tabs button").forEach((x) =>
      x.classList.remove("active"));
    document.querySelectorAll(".tab").forEach((x) =>
      x.classList.remove("active"));
    b.classList.add("active");
    $("tab-" + b.dataset.tab).classList.add("active");
  };
});

$("btn-load-demo").onclick = () => post("/api/hotspots/load",
  { path: "hotspots.example.json" }).then(refresh)
  .catch((e) => alert(e.message));

$("btn-dispatch-next").onclick = () => {
  const next = (state.tasks || []).find((t) => t.status === "queued");
  if (!next) { alert("No queued task to dispatch."); return; }
  post("/api/tasks/" + next.task_id + "/dispatch").then(refresh)
    .catch((e) => alert(e.message));
};

$("sim-speed").onchange = (e) => post("/api/sim/speed",
  { factor: Number(e.target.value) }).then(refresh)
  .catch((err) => alert(err.message));

$("btn-inhibit").onclick = () => post("/api/safety/inhibit", {
  inhibit: true,
  reason: "SYNTHETIC manual inhibit from the dispatch UI",
  source: "dispatch UI manual SYNTHETIC button",
}).then(refresh).catch((e) => alert(e.message));

$("btn-clear-inhibit").onclick = () => post("/api/safety/inhibit", {
  inhibit: false,
  source: "dispatch UI manual SYNTHETIC button",
}).then(refresh).catch((e) => alert(e.message));

refresh();
setInterval(refresh, 1000);
