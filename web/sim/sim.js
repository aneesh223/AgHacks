// BiteCount Auto / UIUC field rehearsal: replay viewer.
// Plays back recorded pocketnav outputs (assets/replays.json) over
// OSM and NAIP geography (assets/site.json). Never recomputes a
// decision. Pure logic lives in sim-core.js (tested in test.mjs).
import * as core from './sim-core.js';

const $ = (id) => document.getElementById(id);
const life = new AbortController();
const on = (el, ev, fn, opts = {}) => el.addEventListener(ev, fn, { ...opts, signal: life.signal });

const motionMq = window.matchMedia('(prefers-reduced-motion: reduce)');
const smallMq = window.matchMedia('(max-width: 760px)');
let reduceMotion = motionMq.matches;

const ui = {
  stage: $('stage'), labels: $('labels'), sceneMsg: $('sceneMsg'),
  siteLabel: $('siteLabel'), scenTitle: $('scenTitle'),
  decision: $('decision'), decWord: $('decWord'), decIcon: $('decIcon'), decReason: $('decReason'),
  calWarning: $('calWarning'), calBadge: $('calBadge'), calCoverage: $('calCoverage'), calWrongTarget: $('calWrongTarget'),
  err95: $('err95'), naiveErr95: $('naiveErr95'), trueErr: $('trueErr'),
  meterFill: $('meterFill'), meterTol: $('meterTol'), tolText: $('tolText'), tolState: $('tolState'),
  quarState: $('quarState'), faultState: $('faultState'), detectState: $('detectState'),
  targets: $('targets'), targetCounts: $('targetCounts'), outcome: $('outcome'),
  north: $('north'), scaleBar: $('scaleBar'), scaleText: $('scaleText'), coord: $('coord'),
  playBtn: $('playBtn'), playIcon: $('playIcon'), playText: $('playText'), restartBtn: $('restartBtn'),
  scenario: $('scenario'), speed: $('speed'), clock: $('clock'),
  runs: $('runs'), faultBand: $('faultBand'), faultBandText: $('faultBandText'), ticks: $('ticks'),
  scrub: $('scrub'), faultLine: $('faultLine'),
  transport: $('transport'), more: $('more'), moreToggle: $('moreToggle'),
  mission: $('mission'), missionToggle: $('missionToggle'),
  attrib: $('attrib'), errorCard: $('errorCard'), errorText: $('errorText'), retryBtn: $('retryBtn'),
  live: $('live'), help: $('help'), helpBtn: $('helpBtn'), helpClose: $('helpClose'), helpSources: $('helpSources'),
};

const FAULT_WORDS = {
  gps_denial: 'GPS denial',
  wheel_slip: 'wheel slip on odometry',
  imu_drift: 'drift ramp on propagation increments (stands in for IMU drift)',
};

const state = {
  site: null,
  siteNote: '',
  imageryOk: null,
  replays: null,
  scenario: null,
  scenarioId: ui.scenario.value,
  clock: core.createClock(0, 0),
  wantPlay: false,
  userTouchedPlay: false,
  speed: Number(ui.speed.value) || 4,
  cam: 'course',
  layers: { truth: true, naive: true, uncertainty: true, buildings: true },
  snap: true,
  scrubbing: false,
  shown: { index: -1, scen: null, second: -1, targets: '' },
  recovery: null,
  lastAnnounce: { decision: null, at: 0, timer: 0 },
};

let scene = null;
let raf = 0;
let lastNow = 0;
let disposed = false;

function invalidate() {
  if (!raf && !disposed && document.visibilityState !== 'hidden') raf = requestAnimationFrame(frame);
}

const fmtM = (v) => (typeof v === 'number' && Number.isFinite(v) ? `${v.toFixed(2)} m` : 'unavailable');
const fmtS = (v) => `${v.toFixed(1)} s`;
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const srcName = (q) => String(q).toUpperCase();

/* ---------- Transport and controls (work before data and without WebGL) ---------- */

function playing() {
  return state.scenario ? state.clock.playing : state.wantPlay;
}

function setPlay(want) {
  state.wantPlay = want;
  if (state.scenario) state.clock = core.setPlaying(state.clock, want);
  renderPlayButton();
  invalidate();
}

function togglePlay() {
  state.userTouchedPlay = true;
  setPlay(!playing());
}

function renderPlayButton() {
  const p = playing();
  ui.playBtn.setAttribute('aria-pressed', String(p));
  ui.playText.textContent = p ? 'Pause' : 'Play';
  ui.playIcon.setAttribute('href', p ? '#i-pause' : '#i-play');
}

function restart() {
  if (!state.scenario) return;
  state.clock = core.resetClock(state.clock, state.clock.start, state.clock.end);
  state.snap = true;
  announce(`Restarted ${state.scenario.title} at ${fmtS(state.clock.start)}.`, true);
  invalidate();
}

function selectScenario(id) {
  state.scenarioId = id;
  if (ui.scenario.value !== id) ui.scenario.value = id;
  if (state.replays) applyScenario();
}

function setCam(mode) {
  state.cam = mode;
  document.querySelectorAll('[data-cam]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cam === mode)));
  if (scene && scene.ready) scene.setCam(mode, !reduceMotion);
  invalidate();
}

on(ui.playBtn, 'click', togglePlay);
on(ui.restartBtn, 'click', restart);
on(ui.scenario, 'change', () => selectScenario(ui.scenario.value));
on(ui.speed, 'change', () => { state.speed = Number(ui.speed.value) || 1; invalidate(); });
document.querySelectorAll('[data-cam]').forEach((b) => on(b, 'click', () => setCam(b.dataset.cam)));
document.querySelectorAll('[data-layer]').forEach((c) => on(c, 'change', () => {
  state.layers[c.dataset.layer] = c.checked;
  if (scene) scene.setLayers(state.layers);
  invalidate();
}));
on(ui.scrub, 'input', () => {
  if (!state.scenario) return;
  state.clock = core.seekClock(state.clock, Number(ui.scrub.value));
  state.snap = true;
  invalidate();
});
on(ui.scrub, 'pointerdown', () => { state.scrubbing = true; });
on(window, 'pointerup', () => { state.scrubbing = false; });
function syncTransportHeight() {
  if (ui.transport) {
    const h = ui.transport.offsetHeight;
    if (h > 0) {
      document.documentElement.style.setProperty('--transport-h', `${h}px`);
      document.documentElement.style.setProperty('--sheet-h', `${h}px`);
    }
  }
}

on(ui.moreToggle, 'click', () => {
  const open = !ui.transport.classList.contains('open');
  ui.transport.classList.toggle('open', open);
  ui.moreToggle.setAttribute('aria-expanded', String(open));
  syncTransportHeight();
});
on(ui.missionToggle, 'click', () => {
  const open = !ui.mission.classList.contains('open');
  ui.mission.classList.toggle('open', open);
  ui.missionToggle.setAttribute('aria-expanded', String(open));
  ui.missionToggle.textContent = open ? 'Less' : 'Details';
  syncTransportHeight();
});
on(ui.helpBtn, 'click', openHelp);
on(ui.helpClose, 'click', () => ui.help.close());
on(ui.retryBtn, 'click', () => loadAll());

function openHelp() {
  if (ui.help.open) return;
  if (typeof ui.help.showModal === 'function') ui.help.showModal();
  else ui.help.setAttribute('open', '');
}

on(document, 'keydown', (e) => {
  if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || ui.help.open) return;
  const t = e.target;
  const tag = t && t.tagName;
  const formField = /^(INPUT|SELECT|TEXTAREA|BUTTON)$/.test(tag) || (t && t.isContentEditable);
  if (e.key === ' ' || e.code === 'Space') {
    if (formField) return;
    e.preventDefault();
    togglePlay();
  } else if (e.key === 'r' || e.key === 'R') {
    const typing = tag === 'SELECT' || tag === 'TEXTAREA' || (tag === 'INPUT' && !['range', 'checkbox'].includes(t.type)) || (t && t.isContentEditable);
    if (typing) return;
    e.preventDefault();
    restart();
  } else if (e.key === '?') {
    e.preventDefault();
    openHelp();
  }
});

// Keep the mobile sheet height available to CSS so the scene stays visible.
if ('ResizeObserver' in window) {
  const ro = new ResizeObserver(() => {
    syncTransportHeight();
    if (scene && scene.layout) scene.layout();
  });
  ro.observe(ui.transport);
  ro.observe(ui.mission);
  on(window, 'pagehide', () => ro.disconnect());
}

on(motionMq, 'change', () => { reduceMotion = motionMq.matches; if (scene) scene.reduceMotion(reduceMotion); });

function announce(text, force) {
  const a = state.lastAnnounce;
  clearTimeout(a.timer);
  const now = performance.now();
  const wait = force ? 0 : Math.max(0, 1500 - (now - a.at));
  a.timer = setTimeout(() => { ui.live.textContent = text; a.at = performance.now(); }, wait);
}

/* ---------- Data loading at the trust boundary ---------- */

async function fetchJson(url) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 15000);
  try {
    const r = await fetch(url, { cache: 'no-cache', signal: ctl.signal });
    if (!r.ok) throw new Error(`${url} returned HTTP ${r.status}.`);
    const text = await r.text();
    try { return JSON.parse(text); } catch (err) { throw new Error(`${url} is not valid JSON (${err.message}).`); }
  } catch (err) {
    if (err.name === 'AbortError') throw new Error(`${url} did not respond within 15 s.`);
    if (err instanceof TypeError) throw new Error(`${url} could not be fetched. Serve the repo over HTTP (for example python3 -m http.server from the repo root) instead of opening the file directly.`);
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

let loading = false;
async function loadAll() {
  if (loading) return;
  loading = true;
  ui.errorCard.hidden = true;
  ui.faultLine.textContent = 'Loading recorded replay.';

  const needs = core.loadNeeds(state);
  const fetches = [
    needs.site ? fetchJson('assets/site.json') : Promise.resolve(null),
    needs.replays ? fetchJson('assets/replays.json') : Promise.resolve(null),
  ];
  const [siteRes, repRes] = await Promise.allSettled(fetches);
  loading = false;
  if (disposed) return;

  const res = core.resolveLoad(
    {
      site: state.site,
      siteNote: state.siteNote,
      replays: state.replays,
      siteBuilt: scene ? scene.siteBuilt : false,
      courseBuilt: scene ? scene.courseBuilt : false,
      introStarted: scene ? scene.introStarted : false,
    },
    needs.site ? siteRes : null,
    needs.replays ? repRes : null
  );

  state.site = res.site;
  state.siteNote = res.siteNote;
  state.replays = res.replays;

  renderSiteLabel();
  if (scene) {
    if (res.buildSite) scene.buildSite(state.site);
    if (res.buildCourse) scene.buildCourse(state.replays);
    if (res.repose) scene.setCam(state.cam, false);
  }
  if (state.replays) {
    applyScenario();
    renderHelpSources();
  } else {
    ui.errorText.textContent = `${res.replayError} The reference scene stays visible; nothing is simulated without the recorded data.`;
    ui.errorCard.hidden = false;
    ui.faultLine.textContent = 'No recorded replay loaded.';
    ui.scenTitle.textContent = 'Replay unavailable';
  }
  if (res.retry) {
    ui.errorCard.hidden = false;
    if (state.replays) ui.errorText.textContent = `${state.siteNote} The replay is loaded; retry to restore its geographic reference.`;
  }
  if (scene && !scene.introStarted) scene.startIntro(() => {
    if (!state.userTouchedPlay && !reduceMotion && state.scenario) setPlay(true);
  });
  if (!scene && state.replays && !state.userTouchedPlay && !reduceMotion) setPlay(true);
  if (!scene) renderDataOnlySummary();
  syncTransportHeight();
  invalidate();
}

// The landmark the scene is built around (generate_replays.py SITE).
const SITE_RE = /^armory\b/i;

function originOf() {
  return (state.site && state.site.origin) || (state.replays && state.replays.origin) || null;
}

function renderSiteLabel() {
  const o = originOf();
  const site = state.site && state.site.landmarks.find((m) => SITE_RE.test(m.name));
  const parts = [];
  if (o) parts.push(`<span class="num">${o.lat.toFixed(5)}, ${o.lon.toFixed(5)}</span> origin`);
  if (site) parts.push(`at the ${esc(site.name)}`);
  parts.push('course on the west lawn is SYNTHETIC; lawn choice ASSUMED');
  if (state.siteNote) parts.push(esc(state.siteNote));
  ui.siteLabel.innerHTML = parts.join(' &middot; ');
  ui.siteLabel.title = ui.siteLabel.textContent;
  renderAttribution();
}

function renderAttribution() {
  const bits = [];
  const im = state.site && state.site.imagery;
  if (state.imageryOk === false || (state.site && !im)) bits.push('<b>Aerial imagery unavailable:</b> OSM land use shown instead.');
  else if (im && state.imageryOk) bits.push('Imagery: USDA, USGS The National Map, historical NAIP, not current crop condition.');
  const osm = state.site && state.site.provenance.osm;
  bits.push(osm && osm.attribution ? `Map data ${esc(osm.attribution)}.` : 'Map data (c) OpenStreetMap contributors, ODbL.');
  if (state.site) bits.push('Heights, Armory vault and facades ASSUMED. Tree positions OSM or SYNTHETIC; grass detail and tree forms SYNTHETIC.');
  ui.attrib.innerHTML = bits.join(' ');
}

function renderHelpSources() {
  const p = state.replays.provenance || {};
  const osm = state.site && state.site.provenance.osm;
  const parts = [];
  const im = state.site && state.site.imagery;
  if (im) parts.push(`Imagery: ${esc(im.attribution)}. ${esc(im.source || '')}`);
  if (p.engine) parts.push(`Engine: ${esc(p.engine)}`);
  if (p.validation) parts.push(esc(p.validation));
  if (osm && osm.fetched_utc) parts.push(`OSM fetched ${esc(osm.fetched_utc)}`);
  ui.helpSources.innerHTML = parts.join('<br>');
}

/* ---------- Scenario application and readouts ---------- */

function applyScenario() {
  const list = state.replays.scenarios;
  const sc = list.find((s) => s.id === state.scenarioId) || list[0];
  state.scenarioId = sc.id;
  if (ui.scenario.value !== sc.id) ui.scenario.value = sc.id;
  // Show the data's own titles in the selector.
  for (const opt of ui.scenario.options) {
    const s = list.find((x) => x.id === opt.value);
    if (s) opt.textContent = s.title;
    opt.disabled = !s;
  }
  state.scenario = sc;
  const start = sc.samples[0].t;
  const end = sc.samples[sc.samples.length - 1].t;
  const wasPlaying = playing();
  state.clock = core.resetClock({ ...state.clock, playing: wasPlaying }, start, end);
  state.recovery = core.recoveryInfo(sc);
  state.snap = true;
  state.shown = { index: -1, scen: null, second: -1, targets: '' };
  ui.scrub.min = String(start);
  ui.scrub.max = String(end);
  ui.scrub.value = String(start);
  ui.scenTitle.textContent = sc.title;
  ui.tolText.textContent = `Tolerance ${state.replays.tolerance_m.toFixed(1)} m`;
  buildTimeline(sc);
  buildTargets(sc);
  updateCalibrationWarning(sc);
  renderOutcome(sc);
  renderDetection(sc);
  if (scene && scene.ready) scene.setScenario(sc, state.replays.tolerance_m);
  renderPlayButton();
  announce(`${sc.title} loaded. Recording restarts at ${fmtS(start)}.`, true);
  invalidate();
}

function pct(t) {
  const { start, end } = state.clock;
  return end > start ? ((t - start) / (end - start)) * 100 : 0;
}

function buildTimeline(sc) {
  ui.runs.textContent = '';
  for (const r of core.decisionRuns(sc.samples)) {
    const d = document.createElement('div');
    d.className = 'run';
    d.dataset.d = r.decision;
    d.style.left = `${pct(r.start)}%`;
    d.style.width = `${Math.max(0.2, pct(r.end) - pct(r.start))}%`;
    d.title = `${r.decision} ${fmtS(r.start)} to ${fmtS(r.end)}`;
    ui.runs.appendChild(d);
  }
  const f = sc.fault;
  const hasFault = f && Number.isFinite(f.start_s) && Number.isFinite(f.end_s);
  ui.faultBand.hidden = !hasFault;
  if (hasFault) {
    ui.faultBand.style.left = `${pct(f.start_s)}%`;
    ui.faultBand.style.width = `${pct(f.end_s) - pct(f.start_s)}%`;
    ui.faultBandText.textContent = `FAULT ${f.start_s.toFixed(0)} to ${f.end_s.toFixed(0)} s`;
  }
  ui.ticks.textContent = '';
  for (const g of sc.targets) {
    if (!Number.isFinite(g.t_s)) continue;
    const k = document.createElement('div');
    k.className = 'tick';
    k.style.left = `${pct(g.t_s)}%`;
    ui.ticks.appendChild(k);
  }
}

function buildTargets(sc) {
  ui.targets.textContent = '';
  for (const g of sc.targets) {
    const li = document.createElement('li');
    li.dataset.id = g.id;
    li.innerHTML = `${esc(g.id)}<b>pending</b>`;
    ui.targets.appendChild(li);
  }
}

function faultLabel(sc) {
  const kinds = (sc.fault && Array.isArray(sc.fault.kinds) && sc.fault.kinds.length) ? sc.fault.kinds : [];
  if (kinds.length) return kinds.map((k) => FAULT_WORDS[k] || k).join(' plus ');
  return sc.fault && sc.fault.sensor && sc.fault.sensor !== 'none' ? `${sc.fault.sensor} fault` : '';
}

function renderDetection(sc) {
  const det = sc.metrics && sc.metrics.detection;
  const lines = [];
  if (det && typeof det === 'object') {
    for (const [kind, d] of Object.entries(det)) {
      if (!d || typeof d !== 'object') continue;
      const name = FAULT_WORDS[kind] || kind;
      if (d.detected === true && Number.isFinite(d.latency_s)) lines.push(`Engine flagged ${srcName(d.source)} ${d.latency_s.toFixed(1)} s after the ${name} began${d.cause ? ` (${String(d.cause).replace(/_/g, ' ')})` : ''}.`);
      else if (d.detected === false) lines.push(`Engine did not flag the ${name}.`);
    }
  }
  ui.detectState.textContent = lines.join(' ');
}

function updateCalibrationWarning(sc) {
  if (!sc || !sc.metrics) return;
  const q = sc.metrics.quarantine || {};
  const cal = core.calibration(q);
  const wt = core.wrongTarget(q);
  const tol = (state.replays && state.replays.tolerance_m ? state.replays.tolerance_m : 5.0).toFixed(1);

  if (ui.calWarning) {
    if (cal.available) {
      ui.calWarning.hidden = false;
      if (ui.calBadge) {
        ui.calBadge.textContent = cal.overconfident ? 'OVERCONFIDENT (NOT CALIBRATED)' : 'NOMINAL COVERAGE MET ON THIS REPLAY';
        ui.calBadge.className = `cal-badge ${cal.overconfident ? 'overconfident' : 'calibrated'}`;
      }
      if (ui.calCoverage) {
        ui.calCoverage.textContent = `Nominal 95% error: observed coverage ${cal.pct} over ${cal.n} scored steps (${cal.overconfident ? 'OVERCONFIDENT, not calibrated' : 'this replay only, not field calibration'}).`;
      }
      if (ui.calWrongTarget) {
        const totalTargets = wt.n_targets !== null ? wt.n_targets : (sc.targets ? sc.targets.length : '--');
        ui.calWrongTarget.textContent = `Wrong target: ${wt.text} (total ${totalTargets} targets, DESIGN ${tol} m tolerance).`;
      }
    } else {
      ui.calWarning.hidden = true;
    }
  }
}

function renderOutcome(sc) {
  const m = sc.metrics || {};
  const a = m.quarantine || {};
  const n = m.naive_baseline || {};
  const num = (v, d = 0) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '--');
  const wtA = core.wrongTarget(a);
  const wtN = core.wrongTarget(n);
  const covA = core.calibration(a);
  const covN = core.calibration(n);
  const rows = [
    ['Total targets', num(a.n_targets), num(n.n_targets)],
    ['TREAT decisions', num(a.n_treat), num(n.n_treat)],
    ['STOP decisions', num(a.n_stop), num(n.n_stop)],
    ['HOLD retries', num(a.n_holds_total), num(n.n_holds_total)],
    ['Wrong target fraction (TREAT denom)', wtA.text, wtN.text],
    ['Calibration coverage (nominal 95%)', covA.available ? `${covA.pct} (n=${covA.n})` : '--', covN.available ? `${covN.pct} (n=${covN.n})` : '--'],
    ['Horizontal RMSE, m', num(a.horizontal_rmse_m, 2), num(n.horizontal_rmse_m, 2)],
  ];
  const tol = (state.replays && state.replays.tolerance_m ? state.replays.tolerance_m : 5.0).toFixed(1);
  ui.outcome.innerHTML = `<table><thead><tr><th scope="col">SYNTHETIC</th><th scope="col">Health-aware</th><th scope="col">Naive</th></tr></thead><tbody>${
    rows.map((r) => `<tr><th scope="row">${r[0]}</th><td>${r[1]}</td><td>${r[2]}</td></tr>`).join('')
  }</tbody></table><p>Recorded engine output on SYNTHETIC inputs. Wrong target counts TREATs whose true error exceeded the ${tol} m DESIGN tolerance, divided by n TREAT (displaying n/a when 0 TREAT). Total targets n shown separately. Not a field result.</p>`;
}

function renderFaultLine(sc, t) {
  const f = sc.fault;
  const ph = core.faultPhase(f, t);
  const label = faultLabel(sc);
  const rec = state.recovery;
  let html;
  if (ph.phase === 'none') {
    html = '<b>No fault injected</b> in this recording.';
  } else if (ph.phase === 'before') {
    html = `<b>Before fault.</b> Recorded ${esc(label)} starts at ${f.start_s.toFixed(0)} s, in ${ph.in_s.toFixed(0)} s.`;
  } else if (ph.phase === 'active') {
    const q = rec.onset_s !== null && t >= rec.onset_s ? ` Recorded samples show ${rec.sources.map(srcName).join(', ')} quarantined from ${rec.onset_s.toFixed(0)} s.` : '';
    html = `<b>Fault active.</b> ${esc(label)}, ${ph.left_s.toFixed(0)} s left.${q}`;
  } else {
    let r;
    if (rec.onset_s === null) r = 'The engine did not quarantine a source for this fault.';
    else if (rec.cleared_s !== null && t >= rec.cleared_s) r = `Recorded quarantine cleared at ${rec.cleared_s.toFixed(0)} s.`;
    else if (rec.cleared_s !== null) r = `Quarantine clears at ${rec.cleared_s.toFixed(0)} s.`;
    else r = 'Quarantine never cleared in this recording.';
    html = `<b>Recovery.</b> Fault ended at ${f.end_s.toFixed(0)} s. ${r}`;
  }
  ui.faultLine.innerHTML = html;
  ui.faultState.textContent = ph.phase === 'none' ? 'No injected fault.' : ph.phase === 'active' ? `Injected: ${label} (active).` : ph.phase === 'before' ? `Injected later: ${label}.` : `Injected: ${label} (ended).`;
}

function currentSample() {
  return state.scenario ? core.sampleAt(state.scenario.samples, state.clock.t) : null;
}

function updateReadouts(s) {
  const sc = state.scenario;
  const t = s.t;
  ui.clock.textContent = `${fmtS(t)} / ${fmtS(state.clock.end)}`;
  if (!state.scrubbing) ui.scrub.value = String(t);
  const sec = Math.floor(t);
  const shown = state.shown;
  if (sec !== shown.second || shown.scen !== sc.id) {
    shown.second = sec;
    renderFaultLine(sc, t);
    ui.scrub.setAttribute('aria-valuetext', `${fmtS(t)} of ${fmtS(state.clock.end)}, gate ${s.decision}`);
  }
  // Targets: recorded outcomes revealed at their decision times.
  const states = sc.targets.map((g) => core.targetStateAt(g, t));
  const key = states.join(',');
  if (key !== shown.targets || shown.scen !== sc.id) {
    shown.targets = key;
    let treat = 0; let stop = 0; let pending = 0;
    ui.targets.querySelectorAll('li').forEach((li, i) => {
      const st = states[i];
      li.dataset.state = st;
      li.querySelector('b').textContent = st === 'pending' ? 'pending' : st;
      li.setAttribute('aria-label', `${sc.targets[i].id}: ${st === 'pending' ? 'not decided yet' : st}`);
      if (st === 'TREAT') treat++; else if (st === 'STOP') stop++; else pending++;
    });
    ui.targetCounts.textContent = `Recorded so far: ${treat} TREAT, ${stop} STOP, ${pending} pending.`;
  }
  if (s.index === shown.index && shown.scen === sc.id) return;
  shown.index = s.index;
  shown.scen = sc.id;

  ui.decision.dataset.decision = s.decision;
  ui.decWord.textContent = s.decision;
  ui.decIcon.setAttribute('href', `#i-${s.decision.toLowerCase()}`);
  ui.decReason.textContent = s.reason;
  const tol = state.replays.tolerance_m;
  ui.err95.textContent = fmtM(s.err95_m);
  ui.naiveErr95.textContent = fmtM(s.naive_err95_m);
  ui.trueErr.textContent = fmtM(s.true_error_m);
  const over = typeof s.err95_m === 'number' && s.err95_m > tol;
  ui.meterFill.style.width = typeof s.err95_m === 'number' ? `${Math.min(100, (s.err95_m / (2 * tol)) * 100)}%` : '0%';
  ui.meterFill.classList.toggle('over', over);
  ui.tolState.textContent = typeof s.err95_m !== 'number' ? 'uncertainty unavailable' : over ? 'exceeds tolerance' : 'within tolerance';
  if (s.quarantined.length) {
    ui.quarState.textContent = `Quarantined: ${s.quarantined.map(srcName).join(', ')}`;
    ui.quarState.classList.add('out');
  } else {
    ui.quarState.textContent = 'No source quarantined';
    ui.quarState.classList.remove('out');
  }
  if (state.lastAnnounce.decision !== s.decision) {
    state.lastAnnounce.decision = s.decision;
    announce(`Gate ${s.decision} at ${fmtS(t)}: ${s.reason}.`);
  }
}

function renderDataOnlySummary() {
  if (!state.replays) return;
  const rows = state.replays.scenarios.map((sc) => {
    const a = (sc.metrics && sc.metrics.quarantine) || {};
    const n = (sc.metrics && sc.metrics.naive_baseline) || {};
    const v = (x) => (Number.isFinite(x) ? x : '--');
    return `<tr><td>${esc(sc.title)}</td><td>${v(a.n_treat)} / ${v(a.n_stop)}</td><td>${v(n.n_treat)} / ${v(n.n_stop)}</td><td>${core.wrongTarget(a).text} vs ${core.wrongTarget(n).text}</td></tr>`;
  }).join('');
  const box = ui.sceneMsg.querySelector('.summary');
  if (box) box.innerHTML = `<table><thead><tr><th>SYNTHETIC scenario</th><th>Aware TREAT / STOP</th><th>Naive TREAT / STOP</th><th>Wrong target, aware vs naive</th></tr></thead><tbody>${rows}</tbody></table>`;
}

function showSceneUnavailable(reason) {
  ui.sceneMsg.hidden = false;
  ui.sceneMsg.innerHTML = `<h2>3D view unavailable</h2><p>${esc(reason)} The replay readouts, timeline, and controls still work from the recorded data.</p><div class="summary"></div>`;
  document.querySelector('.instruments').hidden = true;
  renderDataOnlySummary();
}

/* ---------- Main loop ---------- */

function frame(now) {
  raf = 0;
  if (disposed) return;
  const dt = lastNow ? Math.min(0.1, (now - lastNow) / 1000) : 0;
  lastNow = now;
  let busy = false;
  if (state.scenario) {
    const wasPlaying = state.clock.playing;
    state.clock = core.stepClock(state.clock, dt, state.speed);
    if (state.clock.playing) busy = true;
    if (wasPlaying && !state.clock.playing) {
      state.wantPlay = false;
      renderPlayButton();
      announce(`End of recording at ${fmtS(state.clock.end)}. Press Play to watch again.`, true);
    }
  }
  const s = currentSample();
  if (s) updateReadouts(s);
  if (scene && scene.ready) busy = scene.frame(dt, s) || busy;
  state.snap = false;
  if (busy) invalidate();
  else lastNow = 0;
}

on(document, 'visibilitychange', () => {
  if (document.visibilityState === 'hidden') {
    cancelAnimationFrame(raf);
    raf = 0;
    lastNow = 0;
  } else {
    invalidate();
  }
});

on(window, 'pagehide', (e) => {
  if (e.persisted) return;
  disposed = true;
  cancelAnimationFrame(raf);
  if (scene) scene.dispose();
  life.abort();
});

/* ---------- 3D scene ---------- */

function createScene() {
  const T = window.THREE;
  if (!T || !T.WebGLRenderer || !T.OrbitControls) return { error: 'The bundled Three.js files did not load from ../map3d/vendor/.' };
  let renderer;
  try {
    renderer = new T.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    if (!renderer.getContext()) throw new Error('no context');
  } catch (err) {
    return { error: 'WebGL could not start in this browser.' };
  }

  const small = smallMq.matches;
  const disposables = [];
  const keep = (x) => { disposables.push(x); return x; };
  const col = (hex) => new T.Color(hex).convertSRGBToLinear();
  const rng = mulberry32(20261114);

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, small ? 1.75 : 2));
  renderer.outputEncoding = T.sRGBEncoding;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.domElement.setAttribute('aria-hidden', 'true');
  ui.stage.insertBefore(renderer.domElement, ui.labels);

  const HAZE = 0xdcd8cc;
  const S = new T.Scene();
  S.background = new T.Color(HAZE);
  S.fog = new T.Fog(HAZE, 700, 4200); // fog mixes after output encoding in r128, so raw sRGB

  const camera = new T.PerspectiveCamera(small ? 50 : 38, 1, 0.5, 20000);
  const controls = new T.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = !reduceMotion;
  controls.dampingFactor = 0.08;
  controls.maxPolarAngle = Math.PI * 0.47;
  controls.minDistance = 2;
  controls.maxDistance = 2600;
  controls.zoomSpeed = 0.9;

  // Sky dome: raw sRGB gradient, follows the camera.
  const sky = new T.Mesh(
    keep(new T.SphereGeometry(9000, 32, 16)),
    keep(new T.ShaderMaterial({
      side: T.BackSide, depthWrite: false, fog: false,
      uniforms: { top: { value: new T.Color(0x8ea7bd) }, horizon: { value: new T.Color(HAZE) }, ground: { value: new T.Color(0xb7b29f) } },
      vertexShader: 'varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform vec3 top; uniform vec3 horizon; uniform vec3 ground; varying vec3 vDir; void main(){ float h = vDir.y; vec3 c = h > 0.0 ? mix(horizon, top, pow(h, 0.55)) : mix(horizon, ground, min(-h * 5.0, 1.0)); gl_FragColor = vec4(c, 1.0); }',
    })),
  );
  sky.renderOrder = -10;
  sky.frustumCulled = false;
  S.add(sky);

  // Late autumn afternoon light: low sun from the south west (DESIGN look, not an ephemeris).
  const hemi = new T.HemisphereLight(col(0xdde4ea), col(0x6a5c40), 0.82);
  S.add(hemi);
  const sun = new T.DirectionalLight(col(0xffe0b8), 1.45);
  const sunEl = (26 * Math.PI) / 180;
  const sunAz = (218 * Math.PI) / 180; // clockwise from north
  const sunDir = new T.Vector3(Math.sin(sunAz) * Math.cos(sunEl), Math.sin(sunEl), -Math.cos(sunAz) * Math.cos(sunEl));
  sun.castShadow = true;
  sun.shadow.mapSize.set(small ? 1024 : 2048, small ? 1024 : 2048);
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.03;
  S.add(sun);
  S.add(sun.target);

  // Base terrain beyond imagery: muted autumn ground with fine variation.
  const groundTex = keep(canvasTex(T, 256, 256, (g, w, h) => {
    g.fillStyle = '#8b8462'; g.fillRect(0, 0, w, h);
    const tones = ['#7e7756', '#968e69', '#857d58', '#a09772', '#77714f'];
    for (let i = 0; i < 2600; i++) { g.globalAlpha = 0.25 + rng() * 0.3; g.fillStyle = tones[(rng() * tones.length) | 0]; const r = 1 + rng() * 3; g.fillRect(rng() * w, rng() * h, r, r); }
  }));
  groundTex.repeat.set(12000 / 48, 12000 / 48);
  const ground = new T.Mesh(keep(new T.PlaneGeometry(12000, 12000)), keep(new T.MeshLambertMaterial({ map: groundTex })));
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -0.3;
  ground.receiveShadow = true;
  S.add(ground);

  const groups = {
    site: new T.Group(), buildings: new T.Group(), course: new T.Group(),
    truth: new T.Group(), naive: new T.Group(), estimate: new T.Group(), uncertainty: new T.Group(), targets: new T.Group(),
  };
  Object.values(groups).forEach((g) => S.add(g));

  const labelItems = [];
  function addLabel(html, pos, cls, near, far) {
    const el = document.createElement('div');
    el.className = `label ${cls || ''}`;
    el.innerHTML = html;
    ui.labels.appendChild(el);
    const item = { el, pos, near, far, visible: true };
    labelItems.push(item);
    return item;
  }

  /* ----- Cart: physical push cart, local +x forward, axle along z ----- */
  const cart = new T.Group();
  const WHEEL_R = 0.17;
  const wheels = [];
  {
    const m = {
      frame: keep(new T.MeshStandardMaterial({ color: col(0x34373c), roughness: 0.45, metalness: 0.35 })),
      alu: keep(new T.MeshStandardMaterial({ color: col(0xb9bcbf), roughness: 0.35, metalness: 0.4 })),
      deck: keep(new T.MeshStandardMaterial({ color: col(0xa7865c), roughness: 0.8 })),
      tire: keep(new T.MeshStandardMaterial({ color: col(0x1d1e20), roughness: 0.92 })),
      hub: keep(new T.MeshStandardMaterial({ color: col(0x8d9094), roughness: 0.4, metalness: 0.5 })),
      tank: keep(new T.MeshStandardMaterial({ color: col(0xe6e1d5), roughness: 0.55 })),
      accent: keep(new T.MeshStandardMaterial({ color: col(0xe84a27), roughness: 0.5 })),
      dark: keep(new T.MeshStandardMaterial({ color: col(0x141518), roughness: 0.35, metalness: 0.2 })),
      grip: keep(new T.MeshStandardMaterial({ color: col(0x202124), roughness: 0.95 })),
    };
    const screenTex = keep(canvasTex(T, 128, 96, (g, w, h) => {
      g.fillStyle = '#1d2a31'; g.fillRect(0, 0, w, h);
      g.strokeStyle = '#e84a27'; g.lineWidth = 3; g.beginPath(); g.moveTo(10, 80); g.bezierCurveTo(40, 20, 80, 90, 118, 24); g.stroke();
      g.fillStyle = '#f7e8c6'; g.fillRect(8, 8, 38, 12);
    }, false));
    m.screen = keep(new T.MeshBasicMaterial({ map: screenTex, toneMapped: false }));
    const unitCyl = keep(new T.CylinderGeometry(1, 1, 1, 12));
    const box = keep(new T.BoxGeometry(1, 1, 1));
    const up = new T.Vector3(0, 1, 0);
    const part = (geo, mat, sx, sy, sz, x, y, z) => {
      const p = new T.Mesh(geo, mat);
      p.scale.set(sx, sy, sz); p.position.set(x, y, z);
      p.castShadow = true; p.receiveShadow = true;
      cart.add(p);
      return p;
    };
    const tube = (a, b, r, mat) => {
      const va = new T.Vector3(...a); const vb = new T.Vector3(...b);
      const d = vb.clone().sub(va);
      const p = part(unitCyl, mat, r, d.length(), r, 0, 0, 0);
      p.position.copy(va).addScaledVector(d, 0.5);
      p.quaternion.setFromUnitVectors(up, d.normalize());
      return p;
    };
    // deck and frame
    part(box, m.deck, 0.96, 0.025, 0.56, 0, 0.45, 0);
    for (const z of [-0.28, 0.28]) tube([-0.5, 0.43, z], [0.5, 0.43, z], 0.017, m.frame);
    for (const x of [-0.48, 0.48]) tube([x, 0.43, -0.29], [x, 0.43, 0.29], 0.017, m.frame);
    // wheel struts
    for (const x of [-0.42, 0.42]) for (const z of [-0.31, 0.31]) tube([x, WHEEL_R, z], [x, 0.43, z * 0.92], 0.016, m.frame);
    // handle
    for (const z of [-0.25, 0.25]) tube([-0.48, 0.44, z], [-0.78, 1.02, z], 0.016, m.frame);
    tube([-0.78, 1.02, -0.27], [-0.78, 1.02, 0.27], 0.02, m.grip);
    // tablet on the handle, facing the operator
    const tab = new T.Group();
    tab.add(new T.Mesh(box, m.dark)); tab.children[0].scale.set(0.014, 0.19, 0.28);
    const scr = new T.Mesh(keep(new T.PlaneGeometry(0.17, 0.26)), m.screen);
    scr.rotation.y = -Math.PI / 2; scr.position.x = -0.008; scr.rotation.order = 'YXZ';
    tab.add(scr);
    tab.position.set(-0.7, 0.93, 0); tab.rotation.z = -0.55;
    tab.children.forEach((c) => { c.castShadow = true; });
    cart.add(tab);
    // spray tank
    part(unitCyl, m.tank, 0.15, 0.34, 0.15, 0.02, 0.635, 0);
    part(unitCyl, m.accent, 0.045, 0.03, 0.045, 0.02, 0.82, 0);
    // sensor mast with LiDAR phone and GPS puck
    tube([0.4, 0.45, 0], [0.4, 1.55, 0], 0.014, m.alu);
    part(box, m.dark, 0.012, 0.16, 0.078, 0.425, 1.38, 0);
    part(unitCyl, m.tank, 0.055, 0.022, 0.055, 0.4, 1.57, 0);
    part(unitCyl, m.accent, 0.057, 0.006, 0.057, 0.4, 1.56, 0);
    // DESIGN phone clamp, rear lenses and forward-facing sonar bracket.
    part(box, m.alu, 0.05, 0.025, 0.115, 0.4, 1.31, 0);
    const lensGeo = keep(new T.CylinderGeometry(0.009, 0.009, 0.006, 12));
    lensGeo.rotateZ(Math.PI / 2);
    for (const [y, z] of [[1.425, -0.022], [1.402, -0.022], [1.414, 0.002]]) part(lensGeo, m.hub, 1, 1, 1, 0.436, y, z);
    part(box, m.accent, 0.025, 0.07, 0.15, 0.5, 0.93, 0);
    const sonarGeo = keep(new T.CylinderGeometry(0.022, 0.022, 0.028, 18));
    sonarGeo.rotateZ(Math.PI / 2);
    for (const z of [-0.04, 0.04]) { part(sonarGeo, m.alu, 1, 1, 1, 0.527, 0.93, z); part(lensGeo, m.dark, 1.8, 1, 1.8, 0.543, 0.93, z); }
    tube([0.4, 0.8, 0], [0.5, 0.93, 0], 0.008, m.dark);
    // Tank straps, electronics enclosure and hose keep the cart grounded at close range.
    for (const y of [0.54, 0.73]) part(unitCyl, m.frame, 0.153, 0.018, 0.153, 0.02, y, 0);
    part(box, m.dark, 0.24, 0.09, 0.16, -0.28, 0.51, -0.1);
    tube([0.16, 0.55, -0.05], [0.46, 0.38, -0.22], 0.009, m.grip);
    // second phone clipped near the handle
    part(box, m.dark, 0.075, 0.008, 0.155, -0.58, 0.47, 0.16);
    // wheels with spokes so rotation reads
    const tireGeo = keep(new T.TorusGeometry(WHEEL_R - 0.035, 0.035, 10, 28));
    const hubGeo = keep(new T.CylinderGeometry(0.05, 0.05, 0.05, 16));
    hubGeo.rotateX(Math.PI / 2);
    const spokeGeo = keep(new T.BoxGeometry(0.014, WHEEL_R * 1.75, 0.012));
    for (const x of [-0.42, 0.42]) for (const z of [-0.31, 0.31]) {
      const w = new T.Group();
      w.position.set(x, WHEEL_R, z);
      const tire = new T.Mesh(tireGeo, m.tire); tire.castShadow = true; w.add(tire);
      w.add(new T.Mesh(hubGeo, m.hub));
      for (let k = 0; k < 3; k++) { const sp = new T.Mesh(spokeGeo, m.hub); sp.rotation.z = (k * Math.PI) / 3; w.add(sp); }
      cart.add(w);
      wheels.push(w);
    }
  }
  S.add(cart);

  // Locator ring keeps the cart findable from far away.
  const locator = new T.Mesh(keep(new T.RingGeometry(0.86, 1, 64)), keep(new T.MeshBasicMaterial({ color: col(0xfffaf0), transparent: true, opacity: 0.9, depthWrite: false, toneMapped: false })));
  locator.rotation.x = -Math.PI / 2;
  locator.renderOrder = 5;
  S.add(locator);

  /* ----- Estimate, naive and uncertainty markers ----- */
  const ORANGE = 0xe84a27; const AMBER = 0xf1b437; const NAIVE = 0x7d93b8; const TRUTH = 0xfffaf0;
  const basic = (hex, extra = {}) => keep(new T.MeshBasicMaterial({ color: col(hex), toneMapped: false, ...extra }));
  const estMarker = new T.Mesh(keep(new T.OctahedronGeometry(0.13)), basic(ORANGE));
  estMarker.scale.y = 1.5;
  groups.estimate.add(estMarker);
  const naiveMarker = new T.Mesh(keep(new T.OctahedronGeometry(0.1)), basic(NAIVE));
  naiveMarker.scale.y = 1.5;
  groups.naive.add(naiveMarker);
  const stalkGeo = keep(new T.BufferGeometry().setFromPoints([new T.Vector3(0, 0, 0), new T.Vector3(0, 1, 0)]));
  const estStalk = new T.Line(stalkGeo, keep(new T.LineBasicMaterial({ color: col(ORANGE), toneMapped: false })));
  groups.estimate.add(estStalk);

  const discMat = basic(ORANGE, { transparent: true, opacity: 0.2, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
  const disc = new T.Mesh(keep(new T.CircleGeometry(1, 72)), discMat);
  disc.rotation.x = -Math.PI / 2;
  const discEdgeMat = basic(ORANGE, { transparent: true, opacity: 0.95, depthWrite: false });
  const discEdge = new T.Mesh(keep(new T.RingGeometry(0.975, 1, 96)), discEdgeMat);
  discEdge.rotation.x = -Math.PI / 2;
  const tolRing = new T.Mesh(keep(dashedRing(T, 36, 0.55)), basic(0x1b1d20, { transparent: true, opacity: 0.85, depthWrite: false, side: T.DoubleSide }));
  tolRing.rotation.x = -Math.PI / 2;
  const tether = new T.Line(keep(new T.BufferGeometry().setFromPoints([new T.Vector3(), new T.Vector3()])), keep(new T.LineBasicMaterial({ color: col(TRUTH), toneMapped: false, transparent: true, opacity: 0.85 })));
  for (const o of [disc, discEdge, tolRing]) { o.renderOrder = 4; groups.uncertainty.add(o); }
  groups.uncertainty.add(tether);

  /* ----- Path ribbons for the current scenario ----- */
  let paths = null;
  const pathMat = (opacity) => keep(new T.MeshBasicMaterial({ vertexColors: true, toneMapped: false, transparent: opacity < 1, opacity, depthWrite: opacity >= 1, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
  const pathSolid = pathMat(1);
  const pathGhost = pathMat(0.3);

  function buildPath(samples, key, y, widthFn, colorFn, dashed, group) {
    const pts = samples.map((s) => s[key]);
    const geo = ribbonGeometry(T, pts, y, widthFn, colorFn, dashed ? (i, dist) => Math.floor(dist / 0.9) % 2 === 0 : null, col);
    const ghost = new T.Mesh(geo.clone(), pathGhost);
    const trail = new T.Mesh(geo, pathSolid);
    const headGeo = new T.BufferGeometry();
    headGeo.setAttribute('position', new T.BufferAttribute(new Float32Array(12), 3));
    headGeo.setAttribute('color', new T.BufferAttribute(new Float32Array(12), 3));
    headGeo.setIndex([0, 1, 2, 1, 3, 2]);
    const head = new T.Mesh(headGeo, pathSolid);
    head.frustumCulled = false;
    for (const m of [ghost, trail, head]) { m.renderOrder = 3; group.add(m); }
    return { ghost, trail, head, key, y, widthFn, colorFn, pts };
  }

  function clearPaths() {
    if (!paths) return;
    for (const p of paths.list) for (const m of [p.ghost, p.trail, p.head]) { m.parent.remove(m); m.geometry.dispose(); }
    paths = null;
  }

  /* ----- Targets ----- */
  const targetMats = {
    pending: basic(0xfffaf0, { transparent: true, opacity: 0.95 }),
    TREAT: basic(0x3f8a49),
    STOP: basic(0xc0392b),
    HOLD: basic(0xe3a72f),
  };
  const ringGeo = keep(new T.RingGeometry(0.42, 0.58, 40));
  const postGeo = keep(new T.CylinderGeometry(0.025, 0.025, 1.2, 8));
  postGeo.translate(0, 0.6, 0);
  const flagGeo = keep(new T.BoxGeometry(0.02, 0.16, 0.26));
  let targetObjs = [];

  function clearTargets() {
    for (const o of targetObjs) { groups.targets.remove(o.group); o.label.el.remove(); labelItems.splice(labelItems.indexOf(o.label), 1); }
    targetObjs = [];
  }

  /* ----- Site build ----- */
  const self = {
    ready: true, siteBuilt: false, courseBuilt: false, introStarted: false,
    courseCenter: new T.Vector3(), venue: new T.Vector3(), courseInfo: null,
  };

  let grid = null;
  self.buildSite = (site) => {
    if (site) {
      self.siteBuilt = true;
      if (grid) { groups.site.remove(grid); grid = null; }
      buildLanduse(site);
      buildLawn(site);
      buildRoads(site);
      buildBuildings(site);
      buildImagery(site);
      self.site = site;
      for (const lm of site.landmarks) {
        if (/^SYNTHETIC/i.test(lm.name)) continue;
        const b = site.buildings.find((x) => x.name && lm.name.startsWith(x.name));
        const top = b ? b.height_m + ((b.roof && b.roof.rise_m) || 0) + 6 : 14;
        addLabel(esc(lm.name.replace(/ \(.*\)$/, '')), new T.Vector3(lm.east, top, -lm.north), 'landmark', 0, 3200);
      }
      const v = site.landmarks.find((m) => SITE_RE.test(m.name));
      if (v) self.venue.set(v.east, 0, -v.north);
      if (self.courseBuilt) buildVegetation();
    } else if (!grid) {
      grid = new T.GridHelper(3000, 60, col(0x5d5a4c), col(0x77735f));
      grid.position.y = -0.2;
      groups.site.add(grid);
      keep(grid.geometry); keep(grid.material);
    }
  };
  self.buildCourse = (replays) => {
    self.courseBuilt = true;
    buildCourse(replays);
    if (self.site) buildVegetation();
  };

  function buildLanduse(site) {
    const colors = { grass: 0x7e8a56, farmland: 0x9c8c5d, wood: 0x4f5d38, water: 0x5a7385, residential: 0xa29c8f, commercial: 0xa7a095, retail: 0xa7a095, farmyard: 0x9a8e70, cemetery: 0x7f8a5e, scrub: 0x77784e, religious: 0xa29c8f };
    const list = [];
    for (const l of site.landuse) {
      try {
        const g = new T.ShapeGeometry(new T.Shape(l.polygon.map(([e, n]) => new T.Vector2(e, n))));
        g.rotateX(-Math.PI / 2);
        list.push({ geo: g, color: col(colors[l.kind] || 0x8f8a72) });
      } catch (err) { /* skip a degenerate polygon */ }
    }
    if (!list.length) return;
    const geo = keep(mergeColored(T, list));
    const mesh = new T.Mesh(geo, keep(new T.MeshLambertMaterial({ vertexColors: true })));
    mesh.position.y = -0.15;
    mesh.receiveShadow = true;
    groups.site.add(mesh);
  }

  // SYNTHETIC grass detail on mapped grass: a tiling blade texture laid
  // over the aerial so lawns read as grass at cart height; from above
  // it averages to a light tint and the photo still shows through.
  const GRASS_KINDS = new Set(['grass', 'meadow', 'village_green', 'recreation_ground', 'park']);
  const lawnPolys = [];
  function buildLawn(site) {
    const list = [];
    for (const l of site.landuse) {
      if (!GRASS_KINDS.has(l.kind)) continue;
      lawnPolys.push(l.polygon);
      try {
        const g = new T.ShapeGeometry(new T.Shape(l.polygon.map(([e, n]) => new T.Vector2(e, n))));
        g.rotateX(-Math.PI / 2);
        list.push({ geo: g, color: col(0xffffff) });
      } catch (err) { /* skip a degenerate polygon */ }
    }
    if (!list.length) return;
    const tex = keep(canvasTex(T, 256, 256, (g, w, h) => {
      g.fillStyle = '#4f6a2c'; g.fillRect(0, 0, w, h);
      const tones = ['#3f5a22', '#5f7d34', '#6f8c3c', '#465f26', '#7e9446', '#57702e'];
      for (let i = 0; i < 5200; i++) {
        const x = rng() * w; const y = rng() * h; const len = 3 + rng() * 7; const a = -Math.PI / 2 + (rng() - 0.5) * 0.9;
        g.strokeStyle = tones[(rng() * tones.length) | 0]; g.globalAlpha = 0.55 + rng() * 0.4; g.lineWidth = 1 + rng();
        g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * len, y + Math.sin(a) * len); g.stroke();
      }
      g.globalAlpha = 1;
    }));
    tex.repeat.set(1 / 2.5, 1 / 2.5); // UVs in metres; one tile per 2.5 m
    tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    const geo = keep(mergeColored(T, list));
    const P = geo.attributes.position.array; const uv = new Float32Array((P.length / 3) * 2);
    for (let i = 0; i < P.length / 3; i++) { uv[i * 2] = P[i * 3]; uv[i * 2 + 1] = -P[i * 3 + 2]; }
    geo.setAttribute('uv', new T.BufferAttribute(uv, 2));
    const mesh = new T.Mesh(geo, keep(new T.MeshLambertMaterial({ map: tex, transparent: true, opacity: 0.5, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 })));
    mesh.position.y = 0.03;
    mesh.receiveShadow = true;
    groups.site.add(mesh);
  }

  function buildRoads(site) {
    const verts = [];
    for (const r of site.roads) {
      const color = r.width_m <= 2.5 ? col(0xb9b09c) : col(0x55534f);
      const g = ribbonGeometry(T, r.points, 0, () => r.width_m, () => color, null, null, true);
      verts.push({ geo: g, color: null });
    }
    if (!verts.length) return;
    const geo = keep(mergeColored(T, verts));
    const roadMat = keep(new T.MeshLambertMaterial({ vertexColors: true, transparent: true, opacity: 0.5, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
    const mesh = new T.Mesh(geo, roadMat);
    mesh.position.y = 0.06;
    mesh.receiveShadow = true;
    mesh.renderOrder = 1;
    self.roadMat = roadMat;
    groups.site.add(mesh);
  }

  function buildBuildings(site) {
    const caps = { p: [], n: [], u: [], c: [] };
    const aerialCaps = { p: [], n: [], u: [], c: [] };
    const sides = { p: [], n: [], u: [], c: [] };
    const wallTints = [0xf1ece2, 0xe6dfd1, 0xdcd6ca, 0xd2cab9, 0xebe6dc].map(col);
    const roofTints = [0xbab4a7, 0xa8a296, 0xc6bfb0, 0x9f9b92, 0xb3ab9a].map(col);
    const brick = col(0xb48a74);
    for (const b of site.buildings) {
      let g;
      try { g = new T.ExtrudeGeometry(new T.Shape(b.polygon.map(([e, n]) => new T.Vector2(e, n))), { depth: b.height_m, bevelEnabled: false }); } catch (err) { continue; }
      const P = g.attributes.position.array; const N = g.attributes.normal.array; const U = g.attributes.uv.array;
      const base = wallTints[(rng() * wallTints.length) | 0]; const roof = roofTints[(rng() * roofTints.length) | 0];
      const wall = b.material === 'brick' ? brick : base; // OSM building:material
      const inAerial = b.polygon.every(([e, n]) => core.aerialUV(e, n, site.imagery));
      for (const grp of g.groups) {
        const isCap = grp.materialIndex === 0;
        const d = isCap ? (inAerial ? aerialCaps : caps) : sides;
        const tint = isCap && inAerial ? col(0xffffff) : isCap ? roof : wall;
        for (let v = grp.start; v < grp.start + grp.count; v += 3) {
          if (isCap && P[v * 3 + 2] === 0 && P[v * 3 + 5] === 0 && P[v * 3 + 8] === 0) continue; // bottom cap
          for (let k = v; k < v + 3; k++) {
            d.p.push(P[k * 3], P[k * 3 + 1], P[k * 3 + 2]);
            d.n.push(N[k * 3], N[k * 3 + 1], N[k * 3 + 2]);
            d.u.push(...(isCap && inAerial ? core.aerialUV(P[k * 3], P[k * 3 + 1], site.imagery) : [U[k * 2], U[k * 2 + 1]]));
            d.c.push(tint.r, tint.g, tint.b);
          }
        }
      }
      g.dispose();
      if (b.roof && b.roof.shape === 'barrel') addVault(b, inAerial ? aerialCaps : caps, sides, inAerial ? col(0xffffff) : roof, wall, site.imagery);
    }
    if (!caps.p.length && !aerialCaps.p.length && !sides.p.length) return;
    const geo = keep(new T.BufferGeometry());
    const cat = (key) => new Float32Array(caps[key].concat(sides[key], aerialCaps[key]));
    geo.setAttribute('position', new T.BufferAttribute(cat('p'), 3));
    geo.setAttribute('normal', new T.BufferAttribute(cat('n'), 3));
    geo.setAttribute('uv', new T.BufferAttribute(cat('u'), 2));
    geo.setAttribute('color', new T.BufferAttribute(cat('c'), 3));
    const nCap = caps.p.length / 3;
    geo.addGroup(0, nCap, 0);
    geo.addGroup(nCap, sides.p.length / 3, 1);
    geo.addGroup(nCap + sides.p.length / 3, aerialCaps.p.length / 3, 2);
    geo.rotateX(-Math.PI / 2);
    const facade = keep(canvasTex(T, 256, 128, (g, w, h) => {
      g.fillStyle = '#ffffff'; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 500; i++) { g.globalAlpha = 0.06; g.fillStyle = rng() > 0.5 ? '#000' : '#fff'; g.fillRect(rng() * w, rng() * h, 2, 2); }
      g.globalAlpha = 1;
      g.fillStyle = '#4a5157'; g.fillRect(0, h * 0.3, w, h * 0.36);
      g.fillStyle = 'rgba(255,255,255,0.18)'; g.fillRect(0, h * 0.3, w, h * 0.06);
      g.fillStyle = '#c9c3b6'; for (let x = 0; x < w; x += w / 8) g.fillRect(x, h * 0.3, 3, h * 0.36);
      g.fillStyle = 'rgba(0,0,0,0.12)'; g.fillRect(0, h * 0.66, w, 3);
    }));
    facade.repeat.set(1 / 12, 1 / 3.5);
    facade.offset.set(0, -1 / 3.5);
    const roofTex = keep(canvasTex(T, 128, 128, (g, w, h) => {
      g.fillStyle = '#ffffff'; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 900; i++) { g.globalAlpha = 0.08; g.fillStyle = rng() > 0.5 ? '#000' : '#fff'; const r = 1 + rng() * 2; g.fillRect(rng() * w, rng() * h, r, r); }
    }));
    roofTex.repeat.set(1 / 24, 1 / 24);
    const mats = [
      keep(new T.MeshStandardMaterial({ vertexColors: true, map: roofTex, roughness: 0.94 })),
      keep(new T.MeshStandardMaterial({ vertexColors: true, map: facade, roughness: 0.84, metalness: 0.04 })),
      keep(new T.MeshStandardMaterial({ vertexColors: true, color: col(0xb9b4a7), roughness: 0.94 })),
    ];
    self.aerialRoofMat = mats[2];
    const mesh = new T.Mesh(geo, mats);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    groups.buildings.add(mesh);
    const edges = new T.LineSegments(keep(new T.EdgesGeometry(geo, 35)), keep(new T.LineBasicMaterial({ color: col(0x2f2e2b), transparent: true, opacity: 0.3 })));
    groups.buildings.add(edges);
  }

  // ASSUMED barrel vault (generate_replays.py BARREL_ROOFS) in the same
  // pre-rotation frame as ExtrudeGeometry: x east, y north, z up. Each
  // triangle is wound to face away from the vault's centre line.
  function addVault(b, roofOut, wallOut, roofTint, wallTint, imagery) {
    const v = core.barrelRoof(b.polygon, b.height_m, b.roof.rise_m, b.roof.axis, 24);
    if (!v) return;
    const es = b.polygon.map((q) => q[0]); const ns = b.polygon.map((q) => q[1]);
    const c = new T.Vector3((Math.min(...es) + Math.max(...es)) / 2, (Math.min(...ns) + Math.max(...ns)) / 2, b.height_m - b.roof.rise_m * 4);
    const A = new T.Vector3(); const B = new T.Vector3(); const C = new T.Vector3(); const nrm = new T.Vector3(); const out = new T.Vector3();
    const nRoof = v.tris.length / 2; // curved strip first, then the two end walls
    const alongEast = b.roof.axis === 'east';
    v.tris.forEach((t, i) => {
      const curved = i < nRoof;
      let [ia, ib, ic] = t;
      A.fromArray(v.pts[ia]); B.fromArray(v.pts[ib]); C.fromArray(v.pts[ic]);
      nrm.subVectors(B, A).cross(out.subVectors(C, A)).normalize();
      const away = A.clone().add(B).add(C).divideScalar(3).sub(c);
      if (curved) { if (alongEast) away.x = 0; else away.y = 0; } else { away.z = 0; if (alongEast) away.y = 0; else away.x = 0; }
      if (nrm.dot(away) < 0) { [ib, ic] = [ic, ib]; nrm.negate(); }
      const d = curved ? roofOut : wallOut; const tint = curved ? roofTint : wallTint;
      for (const k of [ia, ib, ic]) {
        const [e, n, h] = v.pts[k];
        d.p.push(e, n, h); d.n.push(nrm.x, nrm.y, nrm.z);
        d.u.push(...(curved && imagery && core.aerialUV(e, n, imagery) ? core.aerialUV(e, n, imagery) : curved ? [e, n] : [alongEast ? n : e, h]));
        d.c.push(tint.r, tint.g, tint.b);
      }
    });
  }

  function buildImagery(site) {
    const im = site.imagery;
    if (!im || !/^assets\/[\w.-]+\.(jpe?g|png|webp)$/i.test(im.file)) {
      state.imageryOk = false;
      renderAttribution();
      return;
    }
    const w = im.east - im.west; const h = im.north - im.south;
    const fade = keep(canvasTex(T, 256, 256, (g, cw, ch) => {
      g.fillStyle = '#000'; g.fillRect(0, 0, cw, ch);
      const m = 10;
      for (let i = 0; i < m; i++) { const a = (i + 1) / m; g.fillStyle = `rgb(${255 * a},${255 * a},${255 * a})`; g.fillRect(i, i, cw - 2 * i, ch - 2 * i); }
    }, false));
    new T.TextureLoader().load(im.file, (tex) => {
      if (disposed) { tex.dispose(); return; }
      keep(tex);
      tex.encoding = T.sRGBEncoding;
      tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
      // ponytail: drape historical orthophoto on flat OSM caps; a surveyed mesh is needed for real roof structure.
      if (self.aerialRoofMat) { self.aerialRoofMat.map = tex; self.aerialRoofMat.color.set(0xffffff); self.aerialRoofMat.needsUpdate = true; }
      const mat = keep(new T.MeshLambertMaterial({ map: tex, alphaMap: fade, transparent: true, color: col(0xf2e9d6) }));
      const plane = new T.Mesh(keep(new T.PlaneGeometry(w, h)), mat);
      plane.rotation.x = -Math.PI / 2;
      plane.position.set((im.west + im.east) / 2, 0, -(im.south + im.north) / 2);
      plane.receiveShadow = true;
      plane.renderOrder = -1;
      groups.site.add(plane);
      if (self.roadMat) self.roadMat.opacity = 0.22;
      state.imageryOk = true;
      renderAttribution();
      invalidate();
    }, undefined, () => {
      state.imageryOk = false;
      renderAttribution();
      invalidate();
    });
  }

  function buildCourse(replays) {
    // Extent of every recorded truth path plus targets.
    let minE = Infinity; let maxE = -Infinity; let minN = Infinity; let maxN = -Infinity;
    const truths = [];
    for (const sc of replays.scenarios) for (const s of sc.samples) {
      truths.push(s.true);
      minE = Math.min(minE, s.true[0]); maxE = Math.max(maxE, s.true[0]);
      minN = Math.min(minN, s.true[1]); maxN = Math.max(maxN, s.true[1]);
    }
    const cE = (minE + maxE) / 2; const cN = (minN + maxN) / 2;
    self.courseCenter.set(cE, 0, -cN);
    self.truths = truths;

    // Dashed boundary marks the overlay as illustrative; the ground inside
    // is the mapped lawn itself (aerial plus grass detail), not a plot.
    const pE0 = minE - 4; const pE1 = maxE + 4; const pN0 = minN - 4; const pN1 = maxN + 4;
    const dashGeo = keep(dashedRect(T, pE0, pE1, pN0, pN1, 1.4, 0.9, 0.2));
    const dashes = new T.Mesh(dashGeo, basic(TRUTH));
    dashes.position.y = 0.12;
    groups.course.add(dashes);
    self.courseBox = { west: pE0, east: pE1, south: pN0, north: pN1 };
    addLabel('SYNTHETIC test course<small>Illustrative overlay on an ASSUMED lawn, not a surveyed or approved route</small>', new T.Vector3(pE0, 3, -pN1), 'course', 8, 1600);
  }

  // Trees at OSM natural=tree points and at the generator's SYNTHETIC
  // canopy points, plus SYNTHETIC grass tufts on the lawn around the
  // course. Built once both the site and the course are loaded, so no
  // trunk stands in a recorded path.
  let vegetationBuilt = false;
  function buildVegetation() {
    if (vegetationBuilt || !self.site || !self.truths) return;
    vegetationBuilt = true;
    const truths = self.truths;
    const clear = (e, n, r) => truths.every((q) => (q[0] - e) ** 2 + (q[1] - n) ** 2 > r * r);
    const points = self.site.trees.map((t) => [t.east, t.north]);
    for (const r of self.site.tree_rows) points.push(...core.treeRowPoints(r.points, 8));
    const trees = points.filter(([e, n]) => clear(e, n, 4));
    plantTrees(trees, { r: [2.6, 4.2], h: [6.2, 9.0], squash: 0.9, trunk: [3.6, 5.0], trunkW: 2.6, tones: [0x51632f, 0x5c6c34, 0x6a7238, 0x7d7a3a, 0x8a6a2a, 0x9b5d2a, 0x5e6436] });
    if (self.courseBox) plantTufts(self.courseBox);
  }

  // ponytail: crossed alpha quads; a few thousand near the course is
  // enough to read as lawn at cart height without a phone frame drop.
  function plantTufts(box) {
    const pad = 16;
    const area = { west: box.west - pad, east: box.east + pad, south: box.south - pad, north: box.north + pad };
    const spots = core.scatterInPolygons(lawnPolys, area, small ? 7000 : 18000, rng);
    if (!spots.length) return;
    const tuftTex = keep(canvasTex(T, 64, 64, (g, w, h) => {
      g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 26; i++) {
        const x = w * (0.15 + rng() * 0.7); const lean = (rng() - 0.5) * w * 0.35; const top = h * (0.05 + rng() * 0.45);
        const shade = Math.round(150 + rng() * 105);
        g.strokeStyle = `rgb(${shade},${shade},${shade})`; g.lineWidth = 1.5 + rng() * 1.5;
        g.beginPath(); g.moveTo(x, h); g.quadraticCurveTo(x + lean * 0.3, h * 0.6, x + lean, top); g.stroke();
      }
    }, false));
    const quad = new T.PlaneGeometry(1, 1); quad.translate(0, 0.5, 0);
    const cross = quad.clone(); cross.rotateY(Math.PI / 2);
    const geo = keep(mergeColored(T, [{ geo: quad, color: col(0xffffff) }, { geo: cross, color: col(0xffffff) }]));
    const P = geo.attributes.position.array; const uv = new Float32Array((P.length / 3) * 2);
    for (let i = 0; i < P.length / 3; i++) { uv[i * 2] = P[i * 3] - P[i * 3 + 2] + 0.5; uv[i * 2 + 1] = P[i * 3 + 1]; }
    geo.setAttribute('uv', new T.BufferAttribute(uv, 2));
    // Unlit: a lit double sided quad turns black on its back face.
    const mat = keep(new T.MeshBasicMaterial({ alphaMap: tuftTex, alphaTest: 0.35, side: T.DoubleSide, color: col(0xffffff) }));
    const im = new T.InstancedMesh(geo, mat, spots.length);
    const m = new T.Matrix4(); const q = new T.Quaternion(); const sc = new T.Vector3(); const pp = new T.Vector3(); const up = new T.Vector3(0, 1, 0);
    const tones = [0x5d7a34, 0x6b8a3a, 0x7a9442, 0x667f36, 0x8a9a4c, 0x94985a].map(col);
    spots.forEach(([e, n], i) => {
      q.setFromAxisAngle(up, rng() * Math.PI);
      const s = 0.1 + rng() * 0.1; // mown lawn: tufts about 0.06 to 0.2 m tall (SYNTHETIC)
      m.compose(pp.set(e, 0, -n), q, sc.set(s * 1.6, s * (0.6 + rng() * 0.4), s * 1.6));
      im.setMatrixAt(i, m); im.setColorAt(i, tones[(rng() * tones.length) | 0]);
    });
    im.receiveShadow = true;
    groups.course.add(im);
  }

  const trunkGeo = keep(new T.CylinderGeometry(0.06, 0.09, 1, 7));
  trunkGeo.translate(0, 0.5, 0);
  const trunkMat = keep(new T.MeshStandardMaterial({ color: col(0x5a4a3a), roughness: 1 }));
  const leafTex = keep(canvasTex(T, 128, 128, (g, w, h) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 110; i++) {
      const a = rng() * Math.PI * 2; const r = Math.sqrt(rng()) * w * 0.44;
      const x = w / 2 + Math.cos(a) * r; const y = h / 2 + Math.sin(a) * r;
      g.save(); g.translate(x, y); g.rotate(rng() * Math.PI);
      const shade = Math.round(155 + rng() * 100);
      g.fillStyle = `rgb(${shade},${shade},${shade})`;
      g.beginPath(); g.ellipse(0, 0, 3 + rng() * 3, 1.5 + rng() * 2, 0, 0, Math.PI * 2); g.fill(); g.restore();
    }
  }, false));
  const leafGeo = keep(new T.PlaneGeometry(1, 1));
  leafTex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const leafMat = keep(new T.MeshStandardMaterial({ alphaMap: leafTex, alphaTest: 0.2, alphaToCoverage: true, side: T.DoubleSide, roughness: 1, emissive: col(0x283023), emissiveIntensity: 0.22 }));

  function plantTrees(list, o) {
    if (!list.length) return;
    // ponytail: instanced cutout leaf clusters, not botanically reconstructed trees.
    const sprays = small ? 80 : 150;
    const leaves = new T.InstancedMesh(leafGeo, leafMat, list.length * sprays);
    const trunks = new T.InstancedMesh(trunkGeo, trunkMat, list.length);
    const branches = new T.InstancedMesh(trunkGeo, trunkMat, list.length * 4);
    const m = new T.Matrix4(); const q = new T.Quaternion(); const sc = new T.Vector3(); const p = new T.Vector3();
    const up = new T.Vector3(0, 1, 0); const d = new T.Vector3();
    const lerp = (a) => a[0] + (a[1] - a[0]) * rng();
    list.forEach(([e, n], i) => {
      const r = lerp(o.r); const h = lerp(o.h); const th = lerp(o.trunk);
      q.setFromAxisAngle(new T.Vector3(0, 1, 0), rng() * Math.PI * 2);
      const tint = col(o.tones[(rng() * o.tones.length) | 0]);
      for (let j = 0; j < sprays; j++) {
        const a = rng() * Math.PI * 2; const y = rng() * 2 - 1; const radius = Math.cbrt(rng()) * r;
        const reach = Math.sqrt(1 - y * y) * radius * (0.85 + rng() * 0.2);
        q.setFromEuler(new T.Euler(rng() * Math.PI, a, rng() * Math.PI));
        const size = r * (0.34 + rng() * 0.25);
        m.compose(p.set(e + Math.cos(a) * reach, h + y * radius * o.squash, -n + Math.sin(a) * reach), q, sc.set(size, size, size));
        leaves.setMatrixAt(i * sprays + j, m); leaves.setColorAt(i * sprays + j, tint);
      }
      for (let j = 0; j < 4; j++) {
        const a = j * Math.PI / 2 + rng() * 0.7;
        d.set(Math.cos(a) * r * 0.62, h - th * 0.62, Math.sin(a) * r * 0.62);
        q.setFromUnitVectors(up, d.clone().normalize());
        m.compose(p.set(e, th * 0.62, -n), q, sc.set((o.trunkW || 1) * 0.5, d.length(), (o.trunkW || 1) * 0.5));
        branches.setMatrixAt(i * 4 + j, m);
      }
      q.identity();
      m.compose(p.set(e, 0, -n), q, sc.set(o.trunkW || 1, th, o.trunkW || 1));
      trunks.setMatrixAt(i, m);
    });
    for (const im of [leaves, trunks, branches]) { im.castShadow = true; im.receiveShadow = im !== leaves; im.frustumCulled = false; groups.course.add(im); }
  }

  /* ----- Scenario ----- */
  self.setScenario = (sc, tol) => {
    clearPaths();
    clearTargets();
    const s = sc.samples;
    const qColor = col(AMBER); const oColor = col(ORANGE); const tColor = col(TRUTH); const nColor = col(NAIVE);
    paths = { list: [
      buildPath(s, 'true', 0.16, () => 0.2, () => tColor, false, groups.truth),
      buildPath(s, 'naive', 0.18, () => 0.17, () => nColor, true, groups.naive),
      buildPath(s, 'estimate', 0.2, (i) => (s[i].quarantined.length ? 0.38 : 0.24), (i) => (s[i].quarantined.length ? qColor : oColor), false, groups.estimate),
    ] };
    tolRing.scale.setScalar(tol);
    for (const g of sc.targets) {
      const grp = new T.Group();
      grp.position.set(g.east, 0.14, -g.north);
      const ring = new T.Mesh(ringGeo, targetMats.pending); ring.rotation.x = -Math.PI / 2;
      const post = new T.Mesh(postGeo, targetMats.pending); post.castShadow = true;
      const flag = new T.Mesh(flagGeo, targetMats.pending); flag.position.set(0, 1.12, 0.13); flag.castShadow = true;
      grp.add(ring, post, flag);
      groups.targets.add(grp);
      const label = addLabel(esc(g.id), new T.Vector3(g.east, 1.5, -g.north), 'target', 0, 75);
      targetObjs.push({ g, group: grp, parts: [ring, post, flag], label, state: 'pending' });
    }
    self.yaw = core.headingAt(s, 'true', s[0].t, 0);
    self.prevTruth = s[0].true.slice();
  };

  /* ----- Camera ----- */
  let tween = null;
  const cartPos = new T.Vector3();
  const lastCart = new T.Vector3();
  let haveCart = false;
  self.yaw = 0;
  self.prevTruth = null;
  let wheelAngle = 0;

  function sph(r, phi, theta) { return new T.Vector3(r * Math.sin(phi) * Math.sin(theta), r * Math.cos(phi), r * Math.sin(phi) * Math.cos(theta)); }
  function awayTheta() {
    const d = self.courseCenter.clone().sub(self.venue);
    return d.lengthSq() > 1 ? Math.atan2(d.x, d.z) : 0.6;
  }
  const portrait = () => camera.aspect < 1;
  function pose(mode) {
    const th = awayTheta();
    const k = portrait() ? 1.3 : 1;
    if (mode === 'course') return { target: self.courseCenter.clone(), r: 56 * (portrait() ? 2.05 : 1), phi: 0.92, theta: th + 0.65 };
    if (mode === 'site') return { target: self.courseCenter.clone().lerp(self.venue, 0.6), r: 620 * k, phi: 0.78, theta: th + Math.PI / 2 };
    if (mode === 'follow') {
      const tgt = cartPos.clone(); tgt.y = 0.7;
      return { target: tgt, r: 7.5 * k, phi: 1.08, theta: Math.atan2(-Math.cos(self.yaw), Math.sin(self.yaw)) + 0.45 };
    }
    if (mode === 'intro') {
      const mid = self.courseCenter.clone().lerp(self.venue, 0.45);
      return { target: mid, r: 900 * k, phi: 0.42, theta: th - 0.9 };
    }
    return { target: self.courseCenter.clone().lerp(self.venue, 0.22), r: 230 * k, phi: 0.5, theta: th + 0.05 };
  }
  function applyPose(p) {
    controls.target.copy(p.target);
    camera.position.copy(p.target).add(sph(p.r, p.phi, p.theta));
    camera.lookAt(p.target);
  }
  function currentPose() {
    const off = camera.position.clone().sub(controls.target);
    const r = off.length();
    return { target: controls.target.clone(), r, phi: Math.acos(Math.min(1, Math.max(-1, off.y / r))), theta: Math.atan2(off.x, off.z) };
  }
  function moveTo(mode, animate, dur, done) {
    if (!animate) { applyPose(pose(mode)); tween = null; if (done) done(); return; }
    tween = { from: currentPose(), mode, t: 0, dur, done };
  }
  const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
  function stepTween(dt) {
    if (!tween) return false;
    tween.t = Math.min(1, tween.t + dt / tween.dur);
    const u = ease(tween.t);
    const a = tween.from; const b = pose(tween.mode);
    let dth = b.theta - a.theta;
    dth = Math.atan2(Math.sin(dth), Math.cos(dth));
    applyPose({
      target: a.target.clone().lerp(b.target, u),
      r: Math.exp(Math.log(a.r) + (Math.log(b.r) - Math.log(a.r)) * u),
      phi: a.phi + (b.phi - a.phi) * u,
      theta: a.theta + dth * u,
    });
    if (tween.t >= 1) { const d = tween.done; tween = null; if (d) d(); return false; }
    return true;
  }
  on(controls, 'start', () => { if (tween && tween.mode !== 'follow') { const d = tween.done; tween = null; if (d) d(); } });
  on(controls, 'change', invalidate);

  self.setCam = (mode, animate) => {
    if (!self.introStarted) return; // applied when the intro settles
    moveTo(mode, animate, mode === 'follow' ? 1.4 : 1.6);
  };
  self.startIntro = (done) => {
    self.introStarted = true;
    applyPose(pose('intro'));
    moveTo(state.cam, !reduceMotion, 5.2, done);
  };
  self.reduceMotion = (rm) => {
    controls.enableDamping = !rm;
    if (rm && tween) { const t = tween; tween = null; applyPose(pose(t.mode)); if (t.done) t.done(); }
  };

  applyPose(pose('intro'));

  /* ----- Per-frame ----- */
  const tmp = new T.Vector3();
  let shadowHalf = 0;
  self.frame = (dt, s) => {
    let busy = false;
    if (s && paths) {
      const sc = state.scenario;
      // cart pose from the recorded truth; heading from displacement
      const target = core.headingAt(sc.samples, 'true', s.t, self.yaw);
      let d = Math.atan2(Math.sin(target - self.yaw), Math.cos(target - self.yaw));
      if (state.snap || reduceMotion) self.yaw = target;
      else {
        const rate = 7 * Math.max(1, state.speed / 2);
        self.yaw += d * (1 - Math.exp(-dt * rate));
        d = Math.atan2(Math.sin(target - self.yaw), Math.cos(target - self.yaw));
        if (Math.abs(d) > 0.002) busy = true;
      }
      if (self.prevTruth) wheelAngle += core.wheelAngleDelta(self.prevTruth, s.true, self.yaw, WHEEL_R);
      self.prevTruth = s.true.slice();
      cartPos.set(s.true[0], 0, -s.true[1]);
      cart.position.copy(cartPos);
      cart.rotation.y = self.yaw;
      for (const w of wheels) w.rotation.z = -wheelAngle;

      estMarker.position.set(s.estimate[0], 1.9, -s.estimate[1]);
      estStalk.position.set(s.estimate[0], 0.2, -s.estimate[1]);
      estStalk.scale.y = 1.5;
      naiveMarker.position.set(s.naive[0], 1.5, -s.naive[1]);
      const hasErr = typeof s.err95_m === 'number';
      disc.visible = discEdge.visible = hasErr;
      if (hasErr) {
        disc.scale.setScalar(Math.max(0.05, s.err95_m));
        discEdge.scale.setScalar(Math.max(0.05, s.err95_m));
        const over = s.err95_m > state.replays.tolerance_m;
        const c = col(over ? AMBER : ORANGE);
        discMat.color.copy(c); discEdgeMat.color.copy(c);
        discMat.opacity = over ? 0.26 : 0.18;
      }
      for (const o of [disc, discEdge]) o.position.set(s.estimate[0], 0.22, -s.estimate[1]);
      tolRing.position.set(s.estimate[0], 0.23, -s.estimate[1]);
      const tp = tether.geometry.attributes.position;
      tp.setXYZ(0, s.estimate[0], 0.3, -s.estimate[1]);
      tp.setXYZ(1, s.true[0], 0.3, -s.true[1]);
      tp.needsUpdate = true;
      tether.geometry.computeBoundingSphere();

      for (const p of paths.list) {
        p.trail.geometry.setDrawRange(0, s.index * 6);
        updateHead(p, sc.samples, s);
      }
      for (const o of targetObjs) {
        const st = core.targetStateAt(o.g, s.t);
        if (st !== o.state) {
          o.state = st;
          const mat = targetMats[st] || targetMats.pending;
          o.parts.forEach((m) => { m.material = mat; });
          o.label.el.dataset.state = st;
          o.label.el.textContent = st === 'pending' ? o.g.id : `${o.g.id} ${st}`;
        }
      }
      // follow camera rides along with the cart
      if (haveCart && state.cam === 'follow' && !tween) {
        tmp.copy(cartPos).sub(lastCart);
        camera.position.add(tmp);
        controls.target.add(tmp);
      }
      lastCart.copy(cartPos);
      haveCart = true;
    }
    if (stepTween(dt)) busy = true;
    if (controls.update()) busy = true;

    // camera dependent upkeep
    const dist = camera.position.distanceTo(controls.target);
    const near = Math.min(8, Math.max(0.05, dist * 0.003));
    if (Math.abs(near - camera.near) / camera.near > 0.1) { camera.near = near; camera.updateProjectionMatrix(); }
    sky.position.copy(camera.position);
    const camToCart = camera.position.distanceTo(cartPos);
    locator.visible = camToCart > 45;
    locator.position.set(cartPos.x, 0.35, cartPos.z);
    locator.scale.setScalar(Math.max(1.4, camToCart * 0.016));
    const half = Math.min(1100, Math.max(22, dist * 0.75));
    if (Math.abs(half - shadowHalf) / (shadowHalf || 1) > 0.12) {
      shadowHalf = half;
      const sc = sun.shadow.camera;
      sc.left = -half; sc.right = half; sc.top = half; sc.bottom = -half;
      sc.near = 1; sc.far = half * 4 + 400;
      sc.updateProjectionMatrix();
    }
    sun.target.position.copy(controls.target);
    sun.position.copy(controls.target).addScaledVector(sunDir, half * 2 + 200);

    renderer.render(S, camera);
    updateLabels(dist);
    updateInstruments(dist);
    return busy;
  };

  function updateHead(p, samples, s) {
    const i = s.index;
    const a = samples[i][p.key];
    const b = s[p.key];
    const pos = p.head.geometry.attributes.position;
    const colr = p.head.geometry.attributes.color;
    const dx = b[0] - a[0]; const dn = b[1] - a[1];
    const len = Math.hypot(dx, dn);
    if (len < 1e-4) { pos.array.fill(0); pos.needsUpdate = true; p.head.visible = false; return; }
    p.head.visible = true;
    const hw = p.widthFn(i) / 2;
    const nx = (-dn / len) * hw; const nn = (dx / len) * hw;
    const pts = [[a[0] + nx, a[1] + nn], [a[0] - nx, a[1] - nn], [b[0] + nx, b[1] + nn], [b[0] - nx, b[1] - nn]];
    pts.forEach(([e, n], k) => pos.setXYZ(k, e, p.y, -n));
    const c = p.colorFn(i);
    for (let k = 0; k < 4; k++) colr.setXYZ(k, c.r, c.g, c.b);
    pos.needsUpdate = true; colr.needsUpdate = true;
    p.head.geometry.computeBoundingSphere();
  }

  const proj = new T.Vector3();
  let cartLabel = null;
  function updateLabels() {
    const w = ui.stage.clientWidth; const h = ui.stage.clientHeight;
    if (!cartLabel && paths) cartLabel = addLabel('Cart', cartPos, 'cart', 140, 99999);
    for (const it of labelItems) {
      const d = camera.position.distanceTo(it.pos);
      proj.copy(it.pos).project(camera);
      const vis = d >= it.near && d <= it.far && proj.z < 1 && Math.abs(proj.x) < 1.05 && Math.abs(proj.y) < 1.05;
      if (vis !== it.visible) { it.el.style.display = vis ? '' : 'none'; it.visible = vis; }
      if (!vis) continue;
      const x = (proj.x * 0.5 + 0.5) * w; const y = (-proj.y * 0.5 + 0.5) * h;
      it.el.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) translate(-50%, calc(-100% - 8px))`;
    }
  }

  function updateInstruments(dist) {
    const theta = controls.getAzimuthalAngle();
    ui.north.style.transform = `rotate(${theta}rad)`;
    const mpp = (2 * dist * Math.tan((camera.fov * Math.PI) / 360)) / Math.max(1, ui.stage.clientHeight);
    const sb = core.niceScale(mpp, 96);
    if (sb) {
      ui.scaleBar.style.width = `${sb.px.toFixed(0)}px`;
      ui.scaleText.textContent = sb.meters >= 1000 ? `${sb.meters / 1000} km` : `${sb.meters} m`;
    }
    const o = originOf();
    if (o && state.scenario) {
      const s = currentSample();
      const ll = core.enuToLatLon(s.true[0], s.true[1], o);
      ui.coord.textContent = `Cart (SYNTHETIC truth) ${ll.lat.toFixed(5)}, ${ll.lon.toFixed(5)}`;
      ui.coord.title = 'Converted from local ENU metres about the data origin';
    } else if (o) {
      ui.coord.textContent = `Data origin ${o.lat.toFixed(5)}, ${o.lon.toFixed(5)}`;
    }
  }

  self.setLayers = (l) => {
    groups.truth.visible = l.truth;
    groups.naive.visible = l.naive;
    groups.uncertainty.visible = l.uncertainty;
    groups.buildings.visible = l.buildings;
  };
  self.setLayers(state.layers);

  // Center the camera target in the part of the canvas no panel covers.
  function layout() {
    const w = ui.stage.clientWidth; const h = ui.stage.clientHeight;
    if (!w || !h) return;
    const narrow = smallMq.matches;
    const box = (el) => (el && el.offsetParent !== null ? el.getBoundingClientRect() : null);
    const mission = box(ui.mission); const legend = box($('legend')); const top = box(document.querySelector('.topbar')); const sheet = box(ui.transport);
    let x0 = 0; let x1 = w; let y0 = top ? top.bottom : 0; let y1 = sheet ? sheet.top : h;
    if (narrow) { if (mission) y0 = Math.max(y0, mission.bottom); }
    else { if (mission) x0 = mission.right; if (legend) x1 = legend.left; }
    const dx = Math.max(-w / 4, Math.min(w / 4, w / 2 - (x0 + x1) / 2));
    const dy = Math.max(-h / 3, Math.min(h / 3, h / 2 - (y0 + y1) / 2));
    camera.setViewOffset(w, h, Math.round(dx), Math.round(dy), w, h);
    invalidate();
  }
  self.layout = layout;

  let wasPortrait = null;
  function resize() {
    const w = ui.stage.clientWidth; const h = ui.stage.clientHeight;
    if (!w || !h) return;
    // setViewOffset also updates camera.aspect, so track orientation independently.
    const changedOrientation = wasPortrait !== null && wasPortrait !== (w < h);
    wasPortrait = w < h;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = w < 760 ? 50 : 38;
    camera.updateProjectionMatrix();
    if (changedOrientation && self.courseBuilt) moveTo(state.cam, false);
    layout();
  }
  let ro = null;
  if ('ResizeObserver' in window) { ro = new ResizeObserver(resize); ro.observe(ui.stage); } else on(window, 'resize', resize);
  resize();

  on(renderer.domElement, 'webglcontextlost', (e) => {
    e.preventDefault();
    self.ready = false;
    showSceneUnavailable('The graphics context was lost. Reload the page to restore the 3D view.');
  });

  self.dispose = () => {
    if (ro) ro.disconnect();
    controls.dispose();
    clearPaths();
    S.traverse((o) => { if (o.isInstancedMesh) o.dispose(); });
    for (const d of disposables) if (d && d.dispose) d.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
  };

  return self;
}

/* ---------- Geometry helpers ---------- */

function mulberry32(a) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function canvasTex(T, w, h, draw, repeat = true) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const tex = new T.CanvasTexture(c);
  tex.encoding = T.sRGBEncoding;
  if (repeat) { tex.wrapS = T.RepeatWrapping; tex.wrapT = T.RepeatWrapping; }
  tex.anisotropy = 4;
  return tex;
}

// Flat ribbon along an [east, north] polyline with mitred joins.
// Two vertices per point, one quad per segment (6 indices), so
// setDrawRange(0, i * 6) shows the path up to sample i. Dashed
// segments become zero-area quads to keep that alignment.
function ribbonGeometry(T, pts, y, widthFn, colorFn, dashFn, col, plainColors) {
  const n = pts.length;
  const pos = new Float32Array(n * 6);
  const colors = new Float32Array(n * 6);
  const idx = [];
  let dist = 0;
  let pdx = 1; let pdn = 0;
  for (let i = 0; i < n; i++) {
    const p = pts[i];
    const a = pts[Math.max(0, i - 1)]; const b = pts[Math.min(n - 1, i + 1)];
    let d0x = p[0] - a[0]; let d0n = p[1] - a[1]; let d1x = b[0] - p[0]; let d1n = b[1] - p[1];
    const l0 = Math.hypot(d0x, d0n); const l1 = Math.hypot(d1x, d1n);
    if (l0 > 1e-6) { d0x /= l0; d0n /= l0; } else { d0x = l1 > 1e-6 ? d1x / l1 : pdx; d0n = l1 > 1e-6 ? d1n / l1 : pdn; }
    if (l1 > 1e-6) { d1x /= l1; d1n /= l1; } else { d1x = d0x; d1n = d0n; }
    pdx = d1x; pdn = d1n;
    let mx = -(d0n + d1n); let mn = d0x + d1x;
    const ml = Math.hypot(mx, mn);
    if (ml < 1e-6) { mx = -d1n; mn = d1x; } else { mx /= ml; mn /= ml; }
    const dot = mx * -d1n + mn * d1x;
    const hw = (widthFn(i) / 2) / Math.max(0.35, dot);
    pos.set([p[0] + mx * hw, y, -(p[1] + mn * hw), p[0] - mx * hw, y, -(p[1] - mn * hw)], i * 6);
    const c = colorFn(i);
    colors.set([c.r, c.g, c.b, c.r, c.g, c.b], i * 6);
    if (i < n - 1) {
      const on = !dashFn || dashFn(i, dist);
      const v = i * 2;
      if (on) idx.push(v, v + 1, v + 2, v + 1, v + 3, v + 2);
      else idx.push(v, v, v, v, v, v);
      dist += l1;
    }
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.BufferAttribute(pos, 3));
  geo.setAttribute('color', new T.BufferAttribute(colors, 3));
  geo.setIndex(idx);
  if (plainColors) geo.computeVertexNormals();
  return geo;
}

// Merge geometries into one with per-vertex color (non-indexed).
function mergeColored(T, list) {
  let count = 0;
  const flat = list.map(({ geo, color }) => {
    const g = geo.index ? geo.toNonIndexed() : geo;
    if (g !== geo) geo.dispose();
    count += g.attributes.position.count;
    return { g, color };
  });
  const pos = new Float32Array(count * 3);
  const nor = new Float32Array(count * 3);
  const colr = new Float32Array(count * 3);
  let o = 0;
  for (const { g, color } of flat) {
    const p = g.attributes.position.array;
    pos.set(p, o * 3);
    if (g.attributes.normal) nor.set(g.attributes.normal.array, o * 3);
    else for (let k = 0; k < g.attributes.position.count; k++) nor[(o + k) * 3 + 1] = 1;
    if (color) for (let k = 0; k < g.attributes.position.count; k++) colr.set([color.r, color.g, color.b], (o + k) * 3);
    else colr.set(g.attributes.color.array, o * 3);
    o += g.attributes.position.count;
    g.dispose();
  }
  const out = new T.BufferGeometry();
  out.setAttribute('position', new T.BufferAttribute(pos, 3));
  out.setAttribute('normal', new T.BufferAttribute(nor, 3));
  out.setAttribute('color', new T.BufferAttribute(colr, 3));
  return out;
}

// Unit ring of short dashes (radius 1) in the XY plane.
function dashedRing(T, count, duty) {
  const pos = [];
  const r0 = 0.985; const r1 = 1.015;
  for (let k = 0; k < count; k++) {
    const a0 = (k / count) * Math.PI * 2; const a1 = a0 + (duty * Math.PI * 2) / count;
    const steps = 4;
    for (let s = 0; s < steps; s++) {
      const u0 = a0 + ((a1 - a0) * s) / steps; const u1 = a0 + ((a1 - a0) * (s + 1)) / steps;
      const p = (r, u) => [r * Math.cos(u), r * Math.sin(u), 0];
      pos.push(...p(r0, u0), ...p(r1, u0), ...p(r1, u1), ...p(r0, u0), ...p(r1, u1), ...p(r0, u1));
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.BufferAttribute(new Float32Array(pos), 3));
  return g;
}

// Dashed rectangle outline on the ground (scene x = east, z = -north).
function dashedRect(T, e0, e1, n0, n1, dash, gap, width) {
  const pos = [];
  const corners = [[e0, n0], [e1, n0], [e1, n1], [e0, n1], [e0, n0]];
  for (let c = 0; c < 4; c++) {
    const [ax, an] = corners[c]; const [bx, bn] = corners[c + 1];
    const len = Math.hypot(bx - ax, bn - an);
    const ux = (bx - ax) / len; const un = (bn - an) / len;
    const nx = -un * width / 2; const nn = ux * width / 2;
    for (let s = 0; s < len; s += dash + gap) {
      const t1 = Math.min(len, s + dash);
      const p0 = [ax + ux * s, an + un * s]; const p1 = [ax + ux * t1, an + un * t1];
      const v = (p, sgn) => [p[0] + sgn * nx, 0, -(p[1] + sgn * nn)];
      pos.push(...v(p0, 1), ...v(p0, -1), ...v(p1, 1), ...v(p0, -1), ...v(p1, -1), ...v(p1, 1));
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.BufferAttribute(new Float32Array(pos), 3));
  return g;
}

/* ---------- Boot ---------- */

renderPlayButton();
const made = createScene();
if (made.error) showSceneUnavailable(made.error);
else {
  scene = made;
  ui.stage.tabIndex = -1;
}
loadAll();
invalidate();
