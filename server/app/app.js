// BiteCount app: mic capture, live spectrogram, impulse counting,
// wingbeat ID, pest map, and the spray decision card.
//
// Audio honesty notes:
// - Mic is requested with echoCancellation, noiseSuppression, and
//   autoGainControl all OFF. That is the web equivalent of iOS Wide
//   Spectrum mode: the least-processed signal. Voice Isolation would
//   distort ML features and must never be used for this app.
// - Mic access needs a secure context. On an iPhone that means HTTPS
//   (see server.py --https) or the page will not get mic permission.
//   Demo mode and file playback work over plain HTTP as a fallback.
// - The impulse counter is a real energy detector running on live
//   audio. Species ID comes only from /api/wingbeat; until the model
//   is connected the UI says so instead of guessing.

import {
  FEEDING_BAND, WINGBEAT_BAND, DISPLAY_MAX_HZ,
  bandEnergy, dominantFrequency, ImpulseDetector,
  ratePerMinute, rateInterval, activityLevel, LEVEL_META,
  DEFAULT_THRESHOLDS, savingsEstimate, formatMoney, formatRate, formatHz,
  backendStatus, newSession, freezeSession, sessionElapsedMs, sessionZoneRecord,
  zoneSourceLabel, isMeasuredSource,
} from "./core.js";
import { classifyWingbeat, analyzeJar, getForecast } from "./api.js";
import {
  DEMO_SCENARIOS, DEMO_ZONES, ZONE_LAYOUT, ZONE_CROPS,
  startWingbeatTone, startFeedingBursts,
} from "./demo.js";

const $ = (id) => document.getElementById(id);

// ---------------- state ----------------
const state = {
  view: "listen",
  // source: "idle" | "live" | "demo" | "file"
  source: "idle",
  demoScenario: null,
  listening: false,
  audioCtx: null,
  analyser: null,
  micStream: null,
  inputNode: null,
  recorder: null,
  recordedChunks: [],
  demoStop: null,
  fileSource: null,
  detector: new ImpulseDetector({ thresholdMult: 3.0 }),
  session: null, // { source, startedAt, endedAt, impulses, lastHz } from newSession
  selectedZone: "A3",
  zones: {}, // id -> { ratePerMin, count, durationMs, ts, source, lastSprayed }
  thresholds: { ...DEFAULT_THRESHOLDS },
  acresPerZone: 2,
  sprayCostPerAcre: 25,
  product: "",
  backend: false,
  rafId: null,
  lastFrameMs: 0,
  lastUiMs: 0,
  lastHzMs: 0,
};

// ---------------- persistence ----------------
const STORE_KEY = "bitecount-zones-v1";
function loadZones() {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (raw) state.zones = JSON.parse(raw) || {};
  } catch (e) { state.zones = {}; }
}
function saveZones() {
  try { localStorage.setItem(STORE_KEY, JSON.stringify(state.zones)); } catch (e) { /* private mode */ }
}

// ---------------- helpers ----------------
function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}

function setSourceBadge() {
  const badge = $("source-badge");
  const map = {
    idle: ["IDLE", "badge-idle", "Not listening. Start the mic, a demo, or a file."],
    live: ["LIVE MIC", "badge-live", "Microphone, unprocessed audio (Wide Spectrum equivalent)."],
    demo: ["SIMULATED AUDIO", "badge-demo", "Synthesized audio. Measurements are real, computed live from the synthetic signal."],
    file: ["RECORDED FILE", "badge-file", "Uploaded recording, analyzed by the live pipeline."],
  };
  const [label, cls, note] = map[state.source] || map.idle;
  badge.textContent = label;
  badge.className = "badge " + cls;
  $("source-note").textContent = note;
}

function toast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2600);
}

// ---------------- views ----------------
function showView(name) {
  state.view = name;
  for (const v of ["listen", "map", "decide"]) {
    $("view-" + v).classList.toggle("active", v === name);
    $("nav-" + v).classList.toggle("active", v === name);
  }
  if (name === "map") renderMap();
  if (name === "decide") renderDecide();
  window.scrollTo({ top: 0 });
}

// ---------------- audio graph ----------------
async function ensureAudioContext() {
  if (!state.audioCtx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    state.audioCtx = new AC({ sampleRate: 48000 });
    state.analyser = state.audioCtx.createAnalyser();
    state.analyser.fftSize = 2048;
    state.analyser.smoothingTimeConstant = 0.0;
    state.analyser.connect(state.audioCtx.destination);
  }
  if (state.audioCtx.state === "suspended") {
    await state.audioCtx.resume();
  }
  return state.audioCtx;
}

function connectSource(node) {
  disconnectSource();
  state.inputNode = node;
  node.connect(state.analyser);
}

function disconnectSource() {
  if (state.inputNode) {
    try { state.inputNode.disconnect(); } catch (e) { /* noop */ }
    state.inputNode = null;
  }
  if (state.demoStop) { state.demoStop(); state.demoStop = null; }
  if (state.fileSource) {
    try { state.fileSource.stop(); } catch (e) { /* already stopped */ }
    state.fileSource = null;
  }
}

function startSession() {
  state.detector.reset();
  state.session = newSession(state.source, performance.now());
  state.listening = true;
  $("btn-start").disabled = true;
  $("btn-stop").disabled = false;
  $("btn-demo-start").disabled = true;
  $("btn-file").disabled = true;
  $("btn-wingbeat").disabled = false;
  $("btn-clip").disabled = false;
  startLoop();
}

function stopSession() {
  state.listening = false;
  if (state.rafId) cancelAnimationFrame(state.rafId);
  state.rafId = null;
  $("btn-start").disabled = false;
  $("btn-stop").disabled = true;
  $("btn-demo-start").disabled = false;
  $("btn-file").disabled = false;
  $("btn-wingbeat").disabled = true;
  $("btn-clip").disabled = true;
  freezeSession(state.session, performance.now());
  renderSessionSummary();
}

async function startMic() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    toast("This browser cannot access the mic. Use Safari on iPhone over HTTPS.");
    return;
  }
  try {
    const ctx = await ensureAudioContext();
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: false,
        noiseSuppression: false,
        autoGainControl: false,
        channelCount: 1,
      },
      video: false,
    });
    state.micStream = stream;
    const src = ctx.createMediaStreamSource(stream);
    connectSource(src);
    state.source = "live";
    setSourceBadge();
    startSession();
    toast("Listening. Unprocessed mic audio.");
  } catch (err) {
    toast("Mic blocked. Check permission, and use HTTPS on iPhone (see README).");
  }
}

async function startDemo() {
  const sel = $("demo-select").value;
  const scenario = DEMO_SCENARIOS.find((s) => s.id === sel) || DEMO_SCENARIOS[0];
  const ctx = await ensureAudioContext();
  const bus = ctx.createGain();
  bus.gain.value = 1.0;
  connectSource(bus);
  if (scenario.kind === "wingbeat") {
    state.demoStop = startWingbeatTone(ctx, bus, scenario.freqHz);
  } else if (scenario.kind === "feeding") {
    state.demoStop = startFeedingBursts(ctx, bus, scenario.ratePerMin);
  } else {
    // Quiet control: a barely audible noise floor so the pipeline runs.
    const len = ctx.sampleRate;
    const buffer = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * 0.004;
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;
    const gain = ctx.createGain();
    gain.gain.value = 0.5;
    src.connect(gain);
    gain.connect(bus);
    src.start();
    state.fileSource = src;
    state.demoStop = () => { try { src.stop(); } catch (e) { /* noop */ } };
  }
  state.demoScenario = scenario;
  state.source = "demo";
  setSourceBadge();
  startSession();
  toast("Demo: " + scenario.name + ". Measurements are live.");
}

async function handleFile(file) {
  if (!file) return;
  const ctx = await ensureAudioContext();
  try {
    const buf = await file.arrayBuffer();
    const audioBuf = await ctx.decodeAudioData(buf);
    const src = ctx.createBufferSource();
    src.buffer = audioBuf;
    src.loop = false;
    connectSource(src);
    state.fileSource = src;
    src.start();
    src.onended = () => { if (state.listening) stopListening(); };
    state.source = "file";
    setSourceBadge();
    startSession();
    toast("Playing file through the live pipeline.");
  } catch (err) {
    toast("Could not decode that audio file. Try WAV, MP3, or M4A.");
  }
}

function stopListening() {
  stopSession();
  disconnectSource();
  if (state.micStream) {
    state.micStream.getTracks().forEach((t) => t.stop());
    state.micStream = null;
  }
  state.source = "idle";
  setSourceBadge();
}

// ---------------- live loop: spectrogram + detector ----------------
const specCanvas = $("spectrogram");
const specCtx = specCanvas.getContext("2d");

function fitCanvas() {
  const w = specCanvas.clientWidth || 320;
  const h = specCanvas.clientHeight || 180;
  const dpr = window.devicePixelRatio || 1;
  if (specCanvas.width !== w * dpr) {
    specCanvas.width = w * dpr;
    specCanvas.height = h * dpr;
  }
}

// Simple blue to green to yellow to red heat ramp.
function heatColor(v) {
  const t = Math.max(0, Math.min(255, v)) / 255;
  const stops = [
    [10, 14, 39], [30, 60, 150], [20, 140, 160],
    [40, 180, 90], [240, 200, 40], [235, 90, 30],
  ];
  const x = t * (stops.length - 1);
  const i = Math.min(stops.length - 2, Math.floor(x));
  const f = x - i;
  const a = stops[i], b = stops[i + 1];
  return `rgb(${Math.round(a[0] + (b[0] - a[0]) * f)},${Math.round(a[1] + (b[1] - a[1]) * f)},${Math.round(a[2] + (b[2] - a[2]) * f)})`;
}

function drawSpectrogramColumn(freqData) {
  const w = specCanvas.width;
  const h = specCanvas.height;
  specCtx.drawImage(specCanvas, -2, 0);
  specCtx.fillStyle = "#0a0e27";
  specCtx.fillRect(w - 2, 0, 2, h);
  const sr = state.audioCtx.sampleRate;
  const binHz = sr / state.analyser.fftSize;
  const maxBin = Math.min(freqData.length - 1, Math.floor(DISPLAY_MAX_HZ / binHz));
  const rowH = h / maxBin;
  for (let bin = 0; bin <= maxBin; bin++) {
    const y = h - (bin + 1) * rowH;
    specCtx.fillStyle = heatColor(freqData[bin]);
    specCtx.fillRect(w - 2, y, 2, Math.max(1, rowH));
  }
  // Band markers: wingbeat band (100-1000 Hz) and feeding band (1.5-6 kHz).
  const yFor = (hz) => h - (hz / DISPLAY_MAX_HZ) * h;
  specCtx.fillStyle = "rgba(255,255,255,0.25)";
  specCtx.fillRect(0, yFor(WINGBEAT_BAND.hiHz), w, 1);
  specCtx.fillRect(0, yFor(FEEDING_BAND.loHz), w, 1);
  specCtx.fillRect(0, yFor(FEEDING_BAND.hiHz), w, 1);
}

function frameLoop(nowMs) {
  if (!state.listening) return;
  state.rafId = requestAnimationFrame(frameLoop);
  const analyser = state.analyser;
  const freqData = new Uint8Array(analyser.frequencyBinCount);
  analyser.getByteFrequencyData(freqData);
  const sr = state.audioCtx.sampleRate;

  drawSpectrogramColumn(freqData);

  // Impulse detection on the feeding band.
  const energy = bandEnergy(freqData, sr, analyser.fftSize, FEEDING_BAND.loHz, FEEDING_BAND.hiHz);
  if (state.detector.push(energy, nowMs)) {
    state.session.impulses += 1;
    flashImpulse();
  }

  // Dominant tone in the wingbeat band, refreshed twice a second.
  if (nowMs - state.lastHzMs > 500) {
    state.lastHzMs = nowMs;
    state.session.lastHz = dominantFrequency(freqData, sr, analyser.fftSize, WINGBEAT_BAND.loHz, WINGBEAT_BAND.hiHz);
  }

  // UI refresh, four times a second.
  if (nowMs - state.lastUiMs > 250) {
    state.lastUiMs = nowMs;
    updateLiveStats();
  }
}

function startLoop() {
  fitCanvas();
  state.lastFrameMs = performance.now();
  state.lastUiMs = 0;
  state.lastHzMs = 0;
  state.rafId = requestAnimationFrame(frameLoop);
}

function flashImpulse() {
  const dot = $("impulse-dot");
  dot.classList.add("hit");
  setTimeout(() => dot.classList.remove("hit"), 120);
}

function updateLiveStats() {
  const s = state.session;
  if (!s) return;
  const elapsed = sessionElapsedMs(s, performance.now());
  const { rate, low, high } = rateInterval(s.impulses, elapsed);
  $("stat-count").textContent = s.impulses;
  $("stat-rate").textContent = formatRate(rate);
  $("stat-rate-ci").textContent = `95% interval ${low.toFixed(1)} to ${high.toFixed(1)}/min`;
  $("stat-time").textContent = (elapsed / 1000).toFixed(0) + " s";
  $("stat-hz").textContent = formatHz(s.lastHz);
  const level = activityLevel(rate);
  const meta = LEVEL_META[level];
  const levelEl = $("stat-level");
  levelEl.textContent = meta.label;
  levelEl.style.background = meta.color;
}

// ---------------- session summary ----------------
function renderSessionSummary() {
  const s = state.session;
  const panel = $("session-summary");
  if (!s) { panel.classList.add("hidden"); return; }
  const elapsed = sessionElapsedMs(s, performance.now());
  const { rate, low, high } = rateInterval(s.impulses, elapsed);
  const level = activityLevel(rate);
  const meta = LEVEL_META[level];
  $("sum-count").textContent = s.impulses;
  $("sum-rate").textContent = `${formatRate(rate)} (95% interval ${low.toFixed(1)} to ${high.toFixed(1)}/min)`;
  $("sum-time").textContent = (elapsed / 1000).toFixed(0) + " seconds";
  $("sum-level").textContent = meta.label;
  $("sum-level").style.background = meta.color;
  $("sum-advice").textContent = meta.advice;
  $("sum-source").textContent =
    s.source === "demo"
      ? "Source: simulated audio. The count is a real measurement of the synthetic signal."
      : s.source === "file"
      ? "Source: uploaded recording."
      : s.source === "live"
      ? "Source: live microphone."
      : "Source: unknown.";
  panel.classList.remove("hidden");
}

function saveSessionToZone() {
  const s = state.session;
  if (!s) return;
  const zoneId = $("zone-select").value;
  const record = sessionZoneRecord(s, performance.now());
  const prev = state.zones[zoneId] || {};
  state.zones[zoneId] = { ...prev, ...record, ts: Date.now() };
  saveZones();
  toast(`Saved to zone ${zoneId}: ${formatRate(record.ratePerMin)}`);
  renderMap();
}

// ---------------- recording and model calls ----------------
function recordClip(durationMs) {
  return new Promise((resolve, reject) => {
    if (!state.audioCtx || !state.analyser) { reject(new Error("audio not started")); return; }
    const dest = state.audioCtx.createMediaStreamDestination();
    state.analyser.connect(dest);
    const chunks = [];
    let mime = "";
    for (const m of ["audio/webm", "audio/mp4", "audio/ogg"]) {
      if (window.MediaRecorder && MediaRecorder.isTypeSupported(m)) { mime = m; break; }
    }
    const rec = new MediaRecorder(dest.stream, mime ? { mimeType: mime } : undefined);
    rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    rec.onstop = () => {
      try { state.analyser.disconnect(dest); } catch (e) { /* noop */ }
      resolve(new Blob(chunks, { type: mime || "audio/webm" }));
    };
    rec.onerror = () => reject(new Error("recorder error"));
    rec.start();
    setTimeout(() => { try { rec.stop(); } catch (e) { /* noop */ } }, durationMs);
  });
}

async function identifyWingbeat() {
  const btn = $("btn-wingbeat");
  btn.disabled = true;
  btn.textContent = "Recording 2 s...";
  try {
    const blob = await recordClip(2000);
    btn.textContent = "Identifying...";
    const measuredHz = state.session ? state.session.lastHz : null;
    const res = await classifyWingbeat(blob, measuredHz);
    renderWingbeatResult(res);
  } catch (err) {
    toast("Recording failed. Is the mic or demo running?");
  } finally {
    btn.disabled = false;
    btn.textContent = "Identify wingbeat";
  }
}

const WINGBEAT_CAVEAT = "Experimental mosquito hypothesis and model score, not a calibrated probability or a validated crop-pest ID. Non-insect background can receive a label; confirm with recordings and scouting.";

function renderWingbeatResult(res) {
  const panel = $("wingbeat-result");
  panel.classList.remove("hidden");
  $("wb-source").textContent = res.source === "model" ? "MODEL" : "STUB, NO MODEL CONNECTED";
  $("wb-source").className = "mini-badge " + (res.source === "model" ? "badge-live" : "badge-demo");
  $("wb-heading").textContent = "Experimental mosquito model hypothesis";
  $("wb-caveat").textContent = WINGBEAT_CAVEAT;
  $("wb-hz").textContent = "Dominant tone: " + formatHz(res.dominantFrequencyHz)
    + (res.source === "model" ? " (measured from the clip)" : " (measured in the browser)");
  if (res.species) {
    $("wb-species").textContent = "Model hypothesis: " + (res.speciesCommon
      ? `${res.speciesCommon} (${res.species})`
      : res.species);
    // res.confidence is the raw ensemble softmax; show it as a model score.
    $("wb-conf").textContent = res.confidence !== null && res.confidence !== undefined
      ? `Model score ${(res.confidence * 100).toFixed(0)}% (not a calibrated probability)`
      : "";
  } else {
    // Model connected but unsure (confidence below 0.50) is NOT the same
    // as no model at all; say so. The message line carries the detail.
    $("wb-species").textContent = res.source === "model"
      ? "Species: uncertain, re-record"
      : "Species: awaiting wingbeat model";
    $("wb-conf").textContent = "";
  }
  $("wb-note").textContent = res.message || "";
}

async function analyzeClip() {
  const btn = $("btn-clip");
  btn.disabled = true;
  btn.textContent = "Recording 10 s...";
  try {
    const blob = await recordClip(10000);
    btn.textContent = "Analyzing...";
    const s = state.session;
    const elapsed = s ? sessionElapsedMs(s, performance.now()) : 1;
    const browserRate = s ? ratePerMinute(s.impulses, elapsed) : 0;
    const res = await analyzeJar(blob, s ? s.impulses : 0, browserRate);
    renderJarResult(res);
  } catch (err) {
    toast("Recording failed. Is the mic or demo running?");
  } finally {
    btn.disabled = false;
    btn.textContent = "Analyze 10 s clip";
  }
}

function renderJarResult(res) {
  const panel = $("jar-result");
  panel.classList.remove("hidden");
  $("jar-source").textContent = res.source === "model" ? "JAR MODEL" : "BROWSER DETECTOR";
  $("jar-source").className = "mini-badge " + (res.source === "model" ? "badge-live" : "badge-demo");
  const ci = res.ciLow !== null && res.ciLow !== undefined
    ? ` (95% interval ${res.ciLow.toFixed(1)} to ${res.ciHigh.toFixed(1)}/min)`
    : "";
  $("jar-rate").textContent = `${formatRate(res.impulsesPerMinute)}${ci} from ${res.impulses} impulses`;
  $("jar-note").textContent = res.message || "";
}

// ---------------- map ----------------
function zoneLevel(zone) {
  if (!zone || zone.ratePerMin === undefined) return null;
  return activityLevel(zone.ratePerMin, state.thresholds);
}

function renderMap() {
  const grid = $("zone-grid");
  grid.innerHTML = "";
  for (const id of ZONE_LAYOUT) {
    const z = state.zones[id];
    const level = zoneLevel(z);
    const meta = level ? LEVEL_META[level] : null;
    const cell = el("button", "zone-cell" + (id === state.selectedZone ? " selected" : ""));
    cell.onclick = () => { state.selectedZone = id; renderMap(); renderZoneDetail(); };
    const top = el("div", "zone-id", id + "  " + ZONE_CROPS[id]);
    const mid = el("div", "zone-rate", z ? formatRate(z.ratePerMin) : "no data");
    const bot = el("div", "zone-level", meta ? meta.label : "Listen first");
    if (meta) {
      cell.style.borderColor = meta.color;
      bot.style.color = meta.color;
    }
    const src = el("div", "zone-src", z ? zoneSourceLabel(z.source) : "");
    cell.append(top, mid, bot, src);
    grid.appendChild(cell);
  }
  renderZoneDetail();
  const measured = Object.values(state.zones).filter((z) => z && isMeasuredSource(z.source)).length;
  const demoCount = Object.values(state.zones).filter((z) => z && z.source === "demo").length;
  $("map-note").textContent =
    `${measured} zones with real measurements, ${demoCount} zones with demo data. Tap a zone for detail.`;
}

function renderZoneDetail() {
  const id = state.selectedZone;
  const z = state.zones[id];
  $("detail-title").textContent = `Zone ${id}, ${ZONE_CROPS[id]}`;
  if (!z) {
    $("detail-body").textContent = "No measurement yet. Listen in this zone, then save the session here.";
    $("detail-sprayed").value = "";
    return;
  }
  const level = activityLevel(z.ratePerMin, state.thresholds);
  const meta = LEVEL_META[level];
  const when = z.ts ? new Date(z.ts).toLocaleString() : "unknown";
  $("detail-body").textContent =
    `${formatRate(z.ratePerMin)} from ${z.count} impulses over ${(z.durationMs / 1000).toFixed(0)} s. ` +
    `Level: ${meta.label}. ${meta.action} Measured ${when}. Source: ${zoneSourceLabel(z.source)}.`;
  $("detail-sprayed").value = z.lastSprayed || "";
}

function saveSprayedDate() {
  const id = state.selectedZone;
  const val = $("detail-sprayed").value;
  state.zones[id] = { ...(state.zones[id] || {}), lastSprayed: val || null };
  saveZones();
  toast(val ? `Zone ${id} last sprayed ${val}` : `Zone ${id} spray date cleared`);
}

function loadDemoMap() {
  for (const dz of DEMO_ZONES) {
    const prev = state.zones[dz.id] || {};
    state.zones[dz.id] = { ...prev, ratePerMin: dz.ratePerMin, count: dz.count, durationMs: dz.durationMs, ts: Date.now(), source: "demo" };
  }
  saveZones();
  renderMap();
  toast("Demo map loaded. Labeled DEMO DATA on every zone.");
}

function clearMap() {
  state.zones = {};
  saveZones();
  renderMap();
  toast("Map cleared.");
}

// ---------------- decision card ----------------
async function renderDecide() {
  const zones = ZONE_LAYOUT.map((id) => ({ id, crop: ZONE_CROPS[id], ...(state.zones[id] || {}) }))
    .filter((z) => z.ratePerMin !== undefined);
  const list = $("decide-list");
  list.innerHTML = "";
  if (zones.length === 0) {
    $("decide-empty").classList.remove("hidden");
    $("decide-content").classList.add("hidden");
    return;
  }
  $("decide-empty").classList.add("hidden");
  $("decide-content").classList.remove("hidden");

  let treat = 0, skipped = 0;
  for (const z of zones) {
    const level = activityLevel(z.ratePerMin, state.thresholds);
    const meta = LEVEL_META[level];
    const row = el("div", "decide-row");
    const left = el("div", null);
    left.appendChild(el("div", "decide-zone", `${z.id}  ${z.crop}`));
    left.appendChild(el("div", "decide-rate", `${formatRate(z.ratePerMin)}  ${meta.label}`));
    const right = el("div", "decide-action", meta.action);
    right.style.color = meta.color;
    row.append(left, right);
    list.appendChild(row);
    if (level === "high") treat += 1;
    if (level === "clear") skipped += 1;
  }

  const product = state.product.trim();
  $("decide-product").textContent = product
    ? `Spray product on hand: ${product}`
    : "Spray product: not set. Pick with your agronomist; the audio says where, not what.";

  const savings = savingsEstimate({
    zonesSkipped: skipped,
    acresPerZone: state.acresPerZone,
    sprayCostPerAcre: state.sprayCostPerAcre,
  });
  $("decide-savings").textContent = treat === 0 && skipped === 0
    ? "No zones without impulses yet, so no ASSUMED planning comparison."
    : `ASSUMED planning comparison: the cost of spraying ${skipped} no-impulse zone${skipped === 1 ? "" : "s"} at your entered inputs is ${formatMoney(savings.amount)}. Not realized savings and not a treatment plan.`;
  $("decide-formula").textContent = savings.formula + ` (inputs below, edit them)`;
  $("decide-headline").textContent =
    treat > 0
      ? `Inspect first: ${treat} high-activity zone${treat === 1 ? "" : "s"}. ${skipped} with no impulses detected. No localization authorization; nothing here approves treatment.`
      : `No high-activity zones in these recordings. ${skipped} with no impulses detected. Keep rechecking. No localization authorization; nothing here approves treatment.`;

  const fc = await getForecast(zones.map((z) => ({ id: z.id, ratePerMin: z.ratePerMin })));
  $("forecast-line").textContent = fc.yieldImpactPct !== null && fc.yieldImpactPct !== undefined
    ? `Forecast yield impact: ${fc.yieldImpactPct.toFixed(1)}% (interval ${fc.ciLow.toFixed(1)} to ${fc.ciHigh.toFixed(1)}%)`
    : fc.message;
}

// ---------------- wiring ----------------
function init() {
  loadZones();
  setSourceBadge();
  $("btn-start").onclick = startMic;
  $("btn-stop").onclick = stopListening;
  $("btn-demo-start").onclick = startDemo;
  $("btn-file").onclick = () => $("file-input").click();
  $("file-input").onchange = (e) => handleFile(e.target.files[0]);
  $("btn-wingbeat").onclick = identifyWingbeat;
  $("btn-clip").onclick = analyzeClip;
  $("btn-save-zone").onclick = saveSessionToZone;
  $("btn-demo-map").onclick = loadDemoMap;
  $("btn-clear-map").onclick = clearMap;
  $("btn-sprayed").onclick = saveSprayedDate;
  $("btn-goto-listen").onclick = () => showView("listen");
  $("nav-listen").onclick = () => showView("listen");
  $("nav-map").onclick = () => showView("map");
  $("nav-decide").onclick = () => showView("decide");

  // Demo scenario picker.
  const sel = $("demo-select");
  for (const s of DEMO_SCENARIOS) {
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = s.name;
    sel.appendChild(opt);
  }
  sel.onchange = () => {
    const s = DEMO_SCENARIOS.find((x) => x.id === sel.value);
    $("demo-detail").textContent = s ? s.detail : "";
  };
  $("demo-detail").textContent = DEMO_SCENARIOS[0].detail;

  // Zone picker for saving sessions.
  const zs = $("zone-select");
  for (const id of ZONE_LAYOUT) {
    const opt = document.createElement("option");
    opt.value = id;
    opt.textContent = `${id}  ${ZONE_CROPS[id]}`;
    zs.appendChild(opt);
  }
  zs.value = state.selectedZone;

  // Sensitivity slider: detector threshold multiplier.
  $("sensitivity").oninput = (e) => {
    state.detector.thresholdMult = parseFloat(e.target.value);
    $("sensitivity-val").textContent = state.detector.thresholdMult.toFixed(1) + "x baseline";
  };

  // Decision inputs.
  $("input-acres").value = state.acresPerZone;
  $("input-cost").value = state.sprayCostPerAcre;
  $("input-threshold-monitor").value = state.thresholds.monitor;
  $("input-threshold-treat").value = state.thresholds.treat;
  $("input-acres").onchange = (e) => { state.acresPerZone = parseFloat(e.target.value) || 0; renderDecide(); };
  $("input-cost").onchange = (e) => { state.sprayCostPerAcre = parseFloat(e.target.value) || 0; renderDecide(); };
  $("input-threshold-monitor").onchange = (e) => { state.thresholds.monitor = parseFloat(e.target.value) || 0; renderMap(); renderDecide(); };
  $("input-threshold-treat").onchange = (e) => { state.thresholds.treat = parseFloat(e.target.value) || 0; renderMap(); renderDecide(); };
  $("input-product").onchange = (e) => { state.product = e.target.value; renderDecide(); };

  // Backend check (does not block anything).
  fetch("/api/health")
    .then((res) => (res.ok ? res.json() : null))
    .catch(() => null)
    .then((health) => {
      const status = backendStatus(health);
      state.backend = status.apiReachable;
      $("backend-note").textContent = status.text;
    });

  // Initial canvas paint.
  fitCanvas();
  specCtx.fillStyle = "#0a0e27";
  specCtx.fillRect(0, 0, specCanvas.width, specCanvas.height);
  specCtx.fillStyle = "rgba(255,255,255,0.55)";
  specCtx.font = "14px system-ui";
  specCtx.fillText("Spectrogram appears here once listening starts.", 12, specCanvas.height / 2);

  window.addEventListener("resize", fitCanvas);
  renderMap();
  showView("listen");
}

document.addEventListener("DOMContentLoaded", init);
