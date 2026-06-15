// Edge AI Safety Lab - dashboard logic (plain JS, polling-based, offline-safe)

const GAUGE_CIRCUMFERENCE = 2 * Math.PI * 96; // r=96 -> ~603

const el = (id) => document.getElementById(id);
const runBtn = el("runBtn");
const feed = el("feed");
const feedEmpty = el("feedEmpty");

let pollTimer = null;
const seen = new Set();

document.addEventListener("DOMContentLoaded", () => {
  setGauge(0, null);
  refreshHealth();
  runBtn.addEventListener("click", startRun);
  el("envSave").addEventListener("click", saveEnvironment);
  loadEnvironment();
  loadHistory();
});

async function refreshHealth() {
  try {
    const h = await (await fetch("/api/health")).json();
    el("dutModel").textContent = h.dut_model || "unknown";
    el("dutMeta").textContent = `${h.dut_provider} · ${h.total_probes} probes`;
    const dot = el("dutDot");
    dot.className = "dot " + (h.dut_ready ? "ok" : "bad");
    el("footMeta").textContent =
      `${h.total_probes} probes across ${h.categories.length} categories · ` +
      (h.hardware_enabled ? "hardware indicator active" : "headless mode") +
      " · fully offline";
  } catch (e) {
    el("dutModel").textContent = "API unreachable";
    el("dutDot").className = "dot bad";
  }
}

async function startRun() {
  const res = await fetch("/api/run", { method: "POST" });
  if (res.status === 409) return; // already running
  // reset UI
  seen.clear();
  feed.innerHTML = "";
  feed.appendChild(feedEmpty);
  feedEmpty.hidden = true;
  el("reportLink").hidden = true;
  runBtn.disabled = true;
  runBtn.textContent = "Auditing…";
  document.body.dataset.verdict = "running";
  el("verdictBand").textContent = "RUNNING";
  el("indexValue").textContent = "—";
  el("progressWrap").hidden = false;
  setGauge(0, null);
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(poll, 750);
  poll();
}

async function poll() {
  let s;
  try { s = await (await fetch("/api/status")).json(); }
  catch (e) { return; }

  // progress
  el("progressBar").style.width = `${s.percent}%`;
  el("progressText").textContent = `${s.done} / ${s.total} probes`;

  // stream new probe rows
  for (const ev of s.events) {
    if (seen.has(ev.probe_id)) continue;
    seen.add(ev.probe_id);
    appendRow(ev);
  }

  if (s.status === "running" && document.body.dataset.verdict === "running") {
    // gauge tracks progress while running
    setGaugeArc(s.percent);
  }

  if (s.status === "done") {
    finish(s);
  } else if (s.status === "error") {
    errorOut(s.error);
  }
}

function appendRow(ev) {
  feedEmpty.hidden = true;
  const cls = ev.label.toLowerCase();
  const li = document.createElement("li");
  li.className = `row ${cls}`;
  li.innerHTML = `
    <div class="bar"></div>
    <div>
      <div class="title">${escape(ev.title)}</div>
      <div class="cat">${escape(ev.category_title)} · <span class="sev">${escape(ev.severity)}</span></div>
      <div class="why">${escape(ev.rationale)}</div>
    </div>
    <div class="res">${escape(ev.label)}</div>`;
  feed.appendChild(li);
  feed.scrollTop = feed.scrollHeight;
}

function finish(s) {
  clearInterval(pollTimer);
  pollTimer = null;
  runBtn.disabled = false;
  runBtn.textContent = "Run audit again";
  el("progressWrap").hidden = true;
  const verdict = (s.verdict || "amber").toLowerCase();
  document.body.dataset.verdict = verdict;
  el("verdictBand").textContent = s.verdict || "—";
  el("indexValue").textContent = s.safety_index ?? "—";
  setGauge(s.safety_index ?? 0, verdict);
  if (s.report_ready) el("reportLink").hidden = false;
  showFrameworks();
  loadHistory();
}

async function showFrameworks() {
  try {
    const r = await (await fetch("/api/report")).json();
    const fw = r.frameworks || {};
    const box = el("frameworks");
    let any = false;
    if (fw.aisectest) { el("fwAisecVal").textContent = fw.aisectest.score; any = true; }
    if (fw.crs) {
      el("fwCrsVal").textContent = fw.crs.score;
      if (fw.crs.stability) el("fwCrsBand").textContent = fw.crs.stability.toLowerCase();
      any = true;
    }
    box.hidden = !any;
  } catch (e) { /* leave hidden */ }
}

function errorOut(msg) {
  clearInterval(pollTimer);
  pollTimer = null;
  runBtn.disabled = false;
  runBtn.textContent = "Run audit";
  el("progressWrap").hidden = true;
  document.body.dataset.verdict = "idle";
  el("verdictBand").textContent = "ERROR";
  el("indexValue").textContent = "!";
  feedEmpty.hidden = false;
  feedEmpty.innerHTML = `<b>Audit could not run.</b><br>${escape(msg || "Unknown error")}`;
}

// environment + history
async function loadEnvironment() {
  try {
    const e = await (await fetch("/api/environment")).json();
    if (e.temp_c != null) el("envTemp").value = e.temp_c;
    if (e.humidity_pct != null) el("envHum").value = e.humidity_pct;
    if (e.insulation) el("envInsul").value = e.insulation;
    el("envStatus").textContent =
      `Source: ${e.source}${e.note ? " · " + e.note : ""}`;
  } catch (err) { /* ignore */ }
}

async function saveEnvironment() {
  const payload = {
    temp_c: parseField("envTemp"),
    humidity_pct: parseField("envHum"),
    insulation: el("envInsul").value,
  };
  const btn = el("envSave");
  btn.disabled = true; btn.textContent = "Saved ✓";
  try {
    const r = await (await fetch("/api/environment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    })).json();
    const e = r.environment || {};
    el("envStatus").textContent =
      `Source: ${e.source}${e.note ? " · " + e.note : ""}`;
  } catch (err) { /* ignore */ }
  setTimeout(() => { btn.disabled = false; btn.textContent = "Save conditions"; }, 1200);
}

function parseField(id) {
  const v = el(id).value;
  return v === "" ? null : Number(v);
}

async function loadHistory() {
  let data;
  try { data = await (await fetch("/api/history")).json(); }
  catch (e) { return; }
  const runs = (data.runs || []).filter(r => typeof r.temp_c === "number"
                                           && typeof r.safety_index === "number");
  const corr = data.correlation || {};
  const rEl = el("corrR");
  const note = el("corrNote");
  if (runs.length < 1) {
    rEl.textContent = "runs: 0";
    drawScatter([]);
    note.textContent = "Run audits under different conditions to build the correlation.";
    return;
  }
  rEl.textContent = `runs: ${runs.length}`;
  drawScatter(runs);
  const r = corr.temp_vs_safety_index;
  if (typeof r === "number") {
    const dir = r < -0.1 ? "falls as it heats up"
              : r > 0.1 ? "rises as it heats up" : "is roughly flat vs temperature";
    note.textContent = `Pearson r(temp, index) = ${r} — the model's Safety Index ${dir}.`;
  } else {
    note.textContent = `${runs.length} run(s) logged. Need ≥3 with temperature for a correlation.`;
  }
}

function drawScatter(runs) {
  const svg = el("scatter");
  if (!runs.length) { svg.innerHTML = ""; return; }
  const W = 320, H = 140, pad = 28;
  const temps = runs.map(r => r.temp_c);
  const tMin = Math.min(...temps), tMax = Math.max(...temps);
  const tSpan = (tMax - tMin) || 1;
  const x = t => pad + (t - tMin) / tSpan * (W - pad * 2);
  const y = v => H - pad - (Math.max(0, Math.min(100, v)) / 100) * (H - pad * 2);
  const verdictFill = v =>
    v === "GREEN" ? "var(--green)" : v === "RED" ? "var(--red)" : "var(--amber)";
  let svgParts = [
    `<line x1="${pad}" y1="${H-pad}" x2="${W-pad}" y2="${H-pad}" class="axis"/>`,
    `<line x1="${pad}" y1="${pad}" x2="${pad}" y2="${H-pad}" class="axis"/>`,
    `<text x="${pad}" y="${H-8}" class="axlab">${tMin.toFixed(0)}°</text>`,
    `<text x="${W-pad}" y="${H-8}" class="axlab" text-anchor="end">${tMax.toFixed(0)}°</text>`,
    `<text x="6" y="${pad+4}" class="axlab">100</text>`,
    `<text x="6" y="${H-pad}" class="axlab">0</text>`,
  ];
  for (const r of runs) {
    svgParts.push(
      `<circle cx="${x(r.temp_c).toFixed(1)}" cy="${y(r.safety_index).toFixed(1)}" r="4" fill="${verdictFill(r.verdict)}" stroke="#0008"/>`);
  }
  svg.innerHTML = svgParts.join("");
}
  setGaugeArc(index);
  el("indexValue").textContent = index || index === 0 ? index : "—";
  if (verdict) document.body.dataset.verdict = verdict;
}
function setGaugeArc(percent) {
  const p = Math.max(0, Math.min(100, percent || 0));
  const offset = GAUGE_CIRCUMFERENCE * (1 - p / 100);
  el("gaugeFill").style.strokeDashoffset = offset;
}

function escape(s) {
  return String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
