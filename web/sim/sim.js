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
  else if (im && state.imageryOk) bits.push('Imagery: USDA NAIP 2019 via USGS, historical.');
  const osm = state.site && state.site.provenance.osm;
  bits.push(osm && osm.attribution ? `Map data ${esc(osm.attribution)}.` : 'Map data (c) OpenStreetMap contributors, ODbL.');
  if (state.site) bits.push('Heights, facades, Armory form ASSUMED. Trees (OSM or aerial placed), turf, mowing stripes, west door walk, summer light SYNTHETIC. The aerial shows the course lawn mostly under tree canopy.');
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
  // Start-up transient: the filter begins wide and is sized over the recorded
  // healthy lead-in, so an early HOLD or STOP is not the injected fault.
  const design = state.replays && state.replays.provenance && state.replays.provenance.design;
  const lead = design && typeof design.lead_in_s === 'number' ? design.lead_in_s : null;
  const s = currentSample();
  if ((ph.phase === 'before' || ph.phase === 'none') && lead !== null && t < lead && s && s.decision !== 'TREAT') {
    html += ` Filter still settling from start-up (first ${lead.toFixed(0)} s lead-in); this ${esc(s.decision)} is not the fault.`;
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
  renderer.shadowMap.type = T.PCFShadowMap; // with shadow.radius for soft, broken shade
  renderer.domElement.setAttribute('aria-hidden', 'true');
  ui.stage.insertBefore(renderer.domElement, ui.labels);

  const HAZE = 0xc9d3d9;
  const S = new T.Scene();
  S.background = new T.Color(HAZE);
  S.fog = new T.Fog(HAZE, 380, 2000); // fog mixes after output encoding in r128, so raw sRGB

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
      uniforms: { top: { value: new T.Color(0x5b8cbe) }, horizon: { value: new T.Color(HAZE) }, ground: { value: new T.Color(HAZE) }, sunDir: { value: new T.Vector3(0, 1, 0) } },
      vertexShader: 'varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform vec3 top; uniform vec3 horizon; uniform vec3 ground; uniform vec3 sunDir; varying vec3 vDir; void main(){ vec3 d = normalize(vDir); float h = d.y; vec3 c = h > 0.0 ? mix(horizon, top, pow(h, 0.5)) : ground; float s = max(dot(d, sunDir), 0.0); c += vec3(1.0, 0.95, 0.85) * (pow(s, 600.0) * 1.5 + pow(s, 12.0) * 0.12); gl_FragColor = vec4(c, 1.0); }',
    })),
  );
  sky.renderOrder = -10;
  sky.frustumCulled = false;
  S.add(sky);

  // Late summer midday light, matched by eye to the shadows in the 2019-09-19
  // NAIP aerial (they fall a little west of north): sun from the south south
  // east, high. DESIGN look, not an ephemeris; the season follows the aerial.
  const hemi = new T.HemisphereLight(col(0xd4e2ee), col(0x5a6242), 0.7);
  S.add(hemi);
  const sun = new T.DirectionalLight(col(0xfff1dc), 1.7);
  const sunEl = (50 * Math.PI) / 180;
  const sunAz = (168 * Math.PI) / 180; // clockwise from north
  const sunDir = new T.Vector3(Math.sin(sunAz) * Math.cos(sunEl), Math.sin(sunEl), -Math.cos(sunAz) * Math.cos(sunEl));
  sun.castShadow = true;
  sun.shadow.mapSize.set(small ? 1024 : 2048, small ? 1024 : 2048);
  sun.shadow.radius = small ? 3 : 4;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.03;
  S.add(sun);
  S.add(sun.target);
  sky.material.uniforms.sunDir.value.copy(sunDir);

  // Base terrain beyond the imagery (SYNTHETIC): a blurred town of lawn,
  // tree canopy and paving at block scale, so the aerial's edge fades into
  // something like the city around it rather than a flat plane.
  const groundTex = keep(canvasTex(T, 512, 512, (g, w, h) => {
    g.fillStyle = '#7d8468'; g.fillRect(0, 0, w, h);
    const tones = ['#5f6e45', '#4b5a37', '#9a9a8e', '#b4b0a2', '#6f7a55', '#8a8c7c'];
    for (let i = 0; i < 900; i++) { g.globalAlpha = 0.35; g.fillStyle = tones[(rng() * tones.length) | 0]; const r = 6 + rng() * 26; g.beginPath(); g.arc(rng() * w, rng() * h, r, 0, Math.PI * 2); g.fill(); }
    g.globalAlpha = 0.5; g.fillStyle = '#b9b6aa'; for (let x = 0; x < w; x += w / 4) { g.fillRect(x, 0, 6, h); g.fillRect(0, x, w, 6); }
    g.globalAlpha = 1;
  }));
  groundTex.repeat.set(12000 / 400, 12000 / 400);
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
    self.landuseMesh = mesh; // fallback only: hidden once the aerial loads
    groups.site.add(mesh);
  }

  // SYNTHETIC grass detail on mapped grass: a tiling blade texture laid
  // over the aerial so lawns read as grass at cart height; from above
  // it averages to a light tint and the photo still shows through.
  const GRASS_KINDS = new Set(['grass', 'meadow', 'village_green', 'recreation_ground', 'park']);
  function buildLawn(site) {
    const list = [];
    for (const l of site.landuse) {
      if (!GRASS_KINDS.has(l.kind)) continue;
      try {
        const g = new T.ShapeGeometry(new T.Shape(l.polygon.map(([e, n]) => new T.Vector2(e, n))));
        g.rotateX(-Math.PI / 2);
        list.push({ geo: g, color: col(0xffffff) });
      } catch (err) { /* skip a degenerate polygon */ }
    }
    if (!list.length) return;
    // Mown turf (SYNTHETIC): per-pixel noise plus thousands of short blades,
    // coloured near the aerial's own lawn tone so the hand-over is quiet.
    const tex = keep(canvasTex(T, 512, 512, (g, w, h) => {
      const img = g.createImageData(w, h); const d = img.data;
      for (let k = 0; k < w * h; k++) { const v = (rng() - 0.5) * 34; d[k * 4] = 92 + v * 0.8; d[k * 4 + 1] = 116 + v; d[k * 4 + 2] = 64 + v * 0.6; d[k * 4 + 3] = 255; }
      g.putImageData(img, 0, 0);
      const tones = ['#5b7a3a', '#6e8c45', '#809a52', '#4f6a33', '#8fa35e', '#76904a', '#a2a86a'];
      for (let i = 0; i < 26000; i++) {
        const x = rng() * w; const y = rng() * h; const len = 2 + rng() * 5; const a = rng() * Math.PI * 2;
        g.strokeStyle = tones[(rng() * tones.length) | 0]; g.globalAlpha = 0.5 + rng() * 0.45; g.lineWidth = 0.8 + rng() * 0.8;
        g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * len, y + Math.sin(a) * len); g.stroke();
      }
      g.globalAlpha = 0.18; for (let i = 0; i < 60; i++) { g.fillStyle = rng() > 0.5 ? '#3f5a2a' : '#a4aa70'; g.beginPath(); g.arc(rng() * w, rng() * h, 8 + rng() * 30, 0, Math.PI * 2); g.fill(); }
      g.globalAlpha = 1;
    }));
    tex.repeat.set(1 / 3, 1 / 3); // UVs in metres; one tile per 3 m
    tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    const geo = keep(mergeColored(T, list));
    const P = geo.attributes.position.array; const uv = new Float32Array((P.length / 3) * 2);
    for (let i = 0; i < P.length / 3; i++) { uv[i * 2] = P[i * 3]; uv[i * 2 + 1] = -P[i * 3 + 2]; }
    geo.setAttribute('uv', new T.BufferAttribute(uv, 2));
    const lawnMat = keep(new T.MeshLambertMaterial({ map: tex, transparent: true, opacity: 0.92, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
    nearFade(lawnMat, 25, 140, 0, true); // crisp turf near the camera, the true aerial from afar
    const mesh = new T.Mesh(geo, lawnMat);
    mesh.position.y = 0.03;
    mesh.receiveShadow = true;
    groups.site.add(mesh);
  }

  // Fade a material's opacity from 1 at near metres from the camera to fmin
  // at far, so vector detail sharpens close up and the aerial rules at range.
  // mow: SYNTHETIC mowing stripes (1.6 m, north south) and a slow brightness
  // drift in world space, so the 3 m turf tile does not show its rhythm.
  function nearFade(mat, near, far, fmin, mow) {
    mat.onBeforeCompile = (sh) => {
      sh.uniforms.uFade = { value: new T.Vector3(near, far, fmin) };
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying float vFadeDist;\nvarying vec2 vWorldXZ;').replace('#include <project_vertex>', '#include <project_vertex>\nvFadeDist = -mvPosition.z;\nvWorldXZ = (modelMatrix * vec4(transformed, 1.0)).xz;');
      const mowing = mow ? 'diffuseColor.rgb *= (0.95 + 0.05 * sign(sin(vWorldXZ.x * 1.9635))) * (0.93 + 0.07 * sin(vWorldXZ.x * 0.31 + sin(vWorldXZ.y * 0.23) * 2.0) * sin(vWorldXZ.y * 0.27 + 1.3));\n' : '';
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vFadeDist;\nvarying vec2 vWorldXZ;\nuniform vec3 uFade;').replace('#include <alphamap_fragment>', '#include <alphamap_fragment>\n' + mowing + 'diffuseColor.a *= mix(1.0, uFade.z, smoothstep(uFade.x, uFade.y, vFadeDist));');
    };
  }

  function buildRoads(site) {
    const verts = [];
    for (const r of site.roads) {
      const color = r.width_m <= 2.5 ? col(0xc9c2b2) : col(0x5a5856);
      const g = ribbonGeometry(T, r.points, 0, () => r.width_m, () => color, null, null, true);
      verts.push({ geo: g, color: null });
    }
    if (!verts.length) return;
    const geo = keep(mergeColored(T, verts));
    const roadMat = keep(new T.MeshLambertMaterial({ vertexColors: true, transparent: true, opacity: 0.85, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
    nearFade(roadMat, 30, 160, 0.15);
    const mesh = new T.Mesh(geo, roadMat);
    mesh.position.y = 0.06;
    mesh.receiveShadow = true;
    mesh.renderOrder = 1;
    self.roadMat = roadMat;
    groups.site.add(mesh);
  }

  /* ----- Buildings: OSM footprints, ASSUMED heights and SYNTHETIC facades ----- */
  // Facade textures are drawn here, one window bay by one storey each; nothing
  // in them is surveyed. Brick comes from the OSM building:material tag; the
  // other facade styles are ASSUMED and picked per building from a seed.
  const BAY_M = 3.2; const STOREY_M = 3.5; const PLINTH_M = 0.9; const PARAPET_M = 0.7;
  function brickField(g, x0, y0, w, h, base, mortar, course) {
    g.fillStyle = mortar; g.fillRect(x0, y0, w, h);
    const bw = course * 2.6;
    for (let r = 0, y = y0; y < y0 + h; r++, y += course) {
      for (let x = x0 - ((r % 2) * bw) / 2; x < x0 + w; x += bw) {
        const v = (rng() - 0.5) * 26;
        g.fillStyle = `rgb(${Math.max(0, base[0] + v)},${Math.max(0, base[1] + v * 0.7)},${Math.max(0, base[2] + v * 0.6)})`;
        g.fillRect(Math.max(x0, x + 0.6), y + 0.6, Math.min(bw - 1.2, x0 + w - x), course - 1.2);
      }
    }
  }
  function windowAt(g, x, y, w, h, o) {
    g.fillStyle = o.frame || '#e9e4da'; g.fillRect(x - 2, y - 2, w + 4, h + 4);
    const grad = g.createLinearGradient(0, y, 0, y + h);
    grad.addColorStop(0, '#6f8191'); grad.addColorStop(0.45, '#2f3a44'); grad.addColorStop(1, '#1d242b');
    g.fillStyle = grad; g.fillRect(x, y, w, h);
    g.fillStyle = o.frame || '#e9e4da';
    const cols = o.cols || 2; const rows = o.rows || 2;
    for (let i = 1; i < cols; i++) g.fillRect(x + (w * i) / cols - 1, y, 2, h);
    for (let i = 1; i < rows; i++) g.fillRect(x, y + (h * i) / rows - 1, w, 2);
    if (o.sill) { g.fillStyle = o.sill; g.fillRect(x - 6, y + h + 2, w + 12, 7); g.fillRect(x - 4, y - 9, w + 8, 7); }
  }
  const facadeStyles = {
    // red brick, punched windows with stone sill and lintel (OSM brick)
    brick: (g, w, h) => { brickField(g, 0, 0, w, h, [150, 74, 52], '#b9ab98', 5.6); windowAt(g, w * 0.27, h * 0.26, w * 0.46, h * 0.5, { sill: '#d8cfbd', cols: 2, rows: 3 }); },
    // tan brick with paired windows
    tan: (g, w, h) => { brickField(g, 0, 0, w, h, [190, 160, 118], '#d6cbb7', 5.6); windowAt(g, w * 0.2, h * 0.28, w * 0.6, h * 0.46, { sill: '#e6dfd0', cols: 3, rows: 2 }); },
    // limestone ashlar, tall windows
    limestone: (g, w, h) => {
      g.fillStyle = '#d9d0bf'; g.fillRect(0, 0, w, h);
      g.fillStyle = 'rgba(90,80,60,0.25)'; for (let y = 0; y < h; y += h / 6) g.fillRect(0, y, w, 1.5);
      for (let r = 0; r < 6; r++) for (let x = (r % 2) * w / 4; x < w; x += w / 2) g.fillRect(x, (r * h) / 6, 1.5, h / 6);
      windowAt(g, w * 0.3, h * 0.22, w * 0.4, h * 0.56, { frame: '#5b5248', cols: 2, rows: 3 });
    },
    // concrete frame and ribbon glazing
    modern: (g, w, h) => {
      g.fillStyle = '#cfccc4'; g.fillRect(0, 0, w, h);
      const grad = g.createLinearGradient(0, h * 0.3, 0, h * 0.8);
      grad.addColorStop(0, '#7d8f9c'); grad.addColorStop(1, '#2a333b');
      g.fillStyle = grad; g.fillRect(0, h * 0.3, w, h * 0.5);
      g.fillStyle = '#9da3a6'; for (let x = 0; x < w; x += w / 3) g.fillRect(x, h * 0.3, 3, h * 0.5);
      g.fillStyle = 'rgba(0,0,0,0.18)'; g.fillRect(0, h * 0.8, w, 3);
    },
    // Armory corner pavilion (ASSUMED after public photographs): brick with
    // stone quoins at both edges, a stone band, one large arched window.
    pavilion: (g, w, h) => {
      brickField(g, 0, 0, w, h, [122, 58, 48], '#a89886', 3);
      g.fillStyle = '#d9cfbc'; for (let yy = 0; yy < h; yy += 14) { const q = (yy / 14) % 2 ? 16 : 26; g.fillRect(0, yy, q, 11); g.fillRect(w - q, yy, q, 11); }
      g.fillRect(0, h * 0.62, w, 9);
      const x = w * 0.38; const ww = w * 0.24; const r = ww / 2; const top = h * 0.22; const bot = h * 0.58;
      g.fillStyle = '#d9cfbc'; g.beginPath(); g.arc(x + r, top + r, r + 7, Math.PI, 0); g.lineTo(x + ww + 7, bot); g.lineTo(x - 7, bot); g.closePath(); g.fill();
      g.save(); g.beginPath(); g.arc(x + r, top + r, r, Math.PI, 0); g.lineTo(x + ww, bot); g.lineTo(x, bot); g.closePath(); g.clip();
      g.fillStyle = '#4a5560'; g.fillRect(x, top, ww, bot - top); g.strokeStyle = '#ece6da'; g.lineWidth = 2;
      for (let kk = 1; kk < 3; kk++) { g.beginPath(); g.moveTo(x + (ww * kk) / 3, top + r); g.lineTo(x + (ww * kk) / 3, bot); g.stroke(); }
      for (let yy = top + r; yy < bot; yy += (bot - top - r) / 3) { g.beginPath(); g.moveTo(x, yy); g.lineTo(x + ww, yy); g.stroke(); }
      g.restore();
      windowAt(g, w * 0.43, h * 0.7, w * 0.14, h * 0.2, { sill: '#d9cfbc', cols: 2, rows: 2 });
    },
    // Armory wing (ASSUMED detail after public photographs): dark red brick,
    // one round-arched window per bay with a stone keystone, stone impost
    // blocks at the spring line and a stone sill.
    armory: (g, w, h) => {
      brickField(g, 0, 0, w, h, [122, 58, 48], '#a89886', 4.2);
      const x = w * 0.27; const ww = w * 0.46; const top = h * 0.2; const r = ww / 2; const bot = h * 0.86;
      g.fillStyle = '#9b4a3a'; g.beginPath(); g.arc(x + r, top + r, r + 10, Math.PI, 0); g.lineTo(x + ww + 10, bot); g.lineTo(x - 10, bot); g.closePath(); g.fill();
      g.fillStyle = '#d9cfbc'; g.fillRect(x - 26, top + r - 6, 22, 14); g.fillRect(x + ww + 4, top + r - 6, 22, 14);
      g.fillRect(x + r - 7, top - 12, 14, 18); g.fillRect(x - 8, bot, ww + 16, 9);
      g.save(); g.beginPath(); g.arc(x + r, top + r, r, Math.PI, 0); g.lineTo(x + ww, bot); g.lineTo(x, bot); g.closePath(); g.clip();
      const grad = g.createLinearGradient(0, top, 0, bot); grad.addColorStop(0, '#8a9aa6'); grad.addColorStop(0.5, '#3a4650'); grad.addColorStop(1, '#232b32');
      g.fillStyle = grad; g.fillRect(x, top, ww, bot - top);
      g.strokeStyle = '#efe9de'; g.lineWidth = 3;
      for (let k = 1; k < 4; k++) { g.beginPath(); g.moveTo(x + (ww * k) / 4, top + r); g.lineTo(x + (ww * k) / 4, bot); g.stroke(); }
      for (let yy = top + r; yy < bot; yy += (bot - top - r) / 4) { g.beginPath(); g.moveTo(x, yy); g.lineTo(x + ww, yy); g.stroke(); }
      for (let a = 1; a < 6; a++) { const t = Math.PI + (a * Math.PI) / 6; g.beginPath(); g.moveTo(x + r, top + r); g.lineTo(x + r + Math.cos(t) * r, top + r + Math.sin(t) * r); g.stroke(); }
      g.lineWidth = 6; g.beginPath(); g.arc(x + r, top + r, r - 2, Math.PI, 0); g.stroke(); g.strokeRect(x + 1, top + r, ww - 2, bot - top - r);
      g.restore();
    },
  };
  const BAY = { armory: 5.6, pavilion: 19 };
  function styleTex(style) {
    const t = keep(canvasTex(T, style === 'pavilion' ? 512 : 256, style === 'armory' || style === 'pavilion' ? 320 : 256, (g, w, h) => facadeStyles[style](g, w, h)));
    t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    return t;
  }
  function stoneTex(top) {
    return keep(canvasTex(T, 128, 64, (g, w, h) => {
      g.fillStyle = '#d3cab8'; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 300; i++) { g.globalAlpha = 0.08; g.fillStyle = rng() > 0.5 ? '#000' : '#fff'; g.fillRect(rng() * w, rng() * h, 2, 2); }
      g.globalAlpha = 1;
      g.fillStyle = 'rgba(70,60,45,0.35)'; for (let x = 0; x < w; x += w / 2) g.fillRect(x, 0, 1.5, h);
      if (top) { g.fillStyle = '#ece6da'; g.fillRect(0, 0, w, h * 0.18); g.fillStyle = 'rgba(0,0,0,0.35)'; g.fillRect(0, h * 0.82, w, h * 0.18); }
      else { g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(0, 0, w, h * 0.1); g.fillStyle = 'rgba(60,55,45,0.35)'; g.fillRect(0, h * 0.9, w, h * 0.1); }
    }));
  }
  // Armory end walls under the vault (ASSUMED after public photographs): a
  // pale concrete arch frame round a tall glazed lunette of mullioned panes
  // with some louvre panels. u runs across the span, v from the wing top to
  // the crown; half and rise give the segmental arch so the frame follows it.
  function lunetteTex(half, rise) {
    const R = (half * half + rise * rise) / (2 * rise);
    const vOf = (u) => (Math.sqrt(Math.max(0, R * R - ((u - 0.5) * 2 * half) ** 2)) - (R - rise)) / rise;
    return keep(canvasTex(T, 1024, 512, (g, w, h) => {
      g.fillStyle = '#d8d5c8'; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 1400; i++) { g.globalAlpha = 0.05; g.fillStyle = rng() > 0.5 ? '#000' : '#fff'; g.fillRect(rng() * w, rng() * h, 3, 3); }
      g.globalAlpha = 1;
      const frame = 3.4 / rise; const y = (v) => h - v * h;
      // moulding just inside the outer edge
      g.strokeStyle = 'rgba(80,78,70,0.45)'; g.lineWidth = 4; g.beginPath();
      for (let u = 0; u <= 1.0001; u += 0.005) { const v = Math.max(0, vOf(u) - 0.035); if (u === 0) g.moveTo(u * w, y(v)); else g.lineTo(u * w, y(v)); }
      g.stroke();
      // glazed field under the frame
      g.save(); g.beginPath(); g.moveTo(0.1 * w, y(0.13));
      for (let u = 0.1; u <= 0.9001; u += 0.005) g.lineTo(u * w, y(Math.max(0.13, vOf(u) - frame)));
      g.lineTo(0.9 * w, y(0.13)); g.closePath(); g.clip();
      // pale, weathered glazing as in the photographs, not dark curtain glass
      const grad = g.createLinearGradient(0, 0, 0, h); grad.addColorStop(0, '#c3cbcc'); grad.addColorStop(0.5, '#98a4a8'); grad.addColorStop(1, '#6f7b80');
      g.fillStyle = grad; g.fillRect(0, 0, w, h);
      // Milky, weathered panes in a grid, many replaced by opaque or louvred
      // panels, between wide concrete piers (irregular on purpose).
      const n = 9; const pw = (0.8 * w) / n; const cols = 4; const rowH = h * 0.068;
      for (let k = 0; k < n; k++) {
        const x0 = 0.1 * w + k * pw;
        for (let yy = y(0.13) - rowH; yy > -rowH; yy -= rowH) for (let c = 0; c < cols; c++) {
          const px = x0 + 10 + (c * (pw - 20)) / cols; const cw = (pw - 20) / cols;
          // mostly uniform milky panes; louvres only in a band in every third
          // bay and a rare opaque panel, as in the photographs
          const row = Math.round((y(0.13) - yy) / rowH);
          if (k % 3 === 1 && (row === 6 || row === 7)) { g.fillStyle = '#8f9390'; g.fillRect(px, yy, cw, rowH); g.fillStyle = 'rgba(30,30,30,0.45)'; for (let ly = yy + 2; ly < yy + rowH; ly += 4) g.fillRect(px, ly, cw, 1.5); }
          else if (rng() < 0.03) { g.fillStyle = '#cfccc1'; g.fillRect(px, yy, cw, rowH); }
          else { const v = 196 + rng() * 10; g.fillStyle = `rgb(${v - 6},${v},${v + 2})`; g.fillRect(px, yy, cw, rowH); g.fillStyle = 'rgba(255,255,255,0.12)'; g.fillRect(px, yy, cw * 0.4, rowH); }
          g.fillStyle = '#e8e5dc'; g.fillRect(px, yy, cw, 2); g.fillRect(px, yy, 2, rowH);
        }
      }
      g.fillStyle = '#cfccbf'; for (let k = 0; k <= n; k += 1) g.fillRect(0.1 * w + k * pw - 11, 0, 22, h);
      g.fillStyle = 'rgba(0,0,0,0.18)'; for (let k = 0; k <= n; k += 1) g.fillRect(0.1 * w + k * pw + 9, 0, 3, h);
      g.restore();
      g.fillStyle = '#c9c5b6'; g.fillRect(0, y(0.13), w, h * 0.13);
      g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(0, y(0.13), w, 3);
    }, false));
  }
  // Pale grey standing seam metal for the vault (ASSUMED after photographs):
  // seams run up the curve, with faint darker gores between trusses.
  function seamTex() {
    const t = keep(canvasTex(T, 512, 128, (g, w, h) => {
      g.fillStyle = '#bfc2c0'; g.fillRect(0, 0, w, h);
      for (let x = 0; x < w; x += w / 16) { const v = (rng() - 0.5) * 22; g.fillStyle = `rgb(${190 + v},${193 + v},${191 + v})`; g.fillRect(x, 0, w / 16, h); }
      g.fillStyle = 'rgba(80,85,88,0.12)'; g.fillRect(0, 0, w * 0.5, h); // weathered gore between trusses
      for (let i = 0; i < 40; i++) { g.fillStyle = 'rgba(70,72,70,0.06)'; g.fillRect(rng() * w, 0, 2 + rng() * 6, h); }
      for (let x = 0; x < w; x += w / 16) { g.fillStyle = 'rgba(255,255,255,0.75)'; g.fillRect(x, 0, 3, h); g.fillStyle = 'rgba(30,35,40,0.45)'; g.fillRect(x + 3, 0, 3, h); }
    }));
    t.anisotropy = Math.min(16, renderer.capabilities.getMaxAnisotropy());
    return t;
  }

  function buildBuildings(site) {
    const styles = ['brick', 'tan', 'limestone', 'modern', 'armory', 'pavilion'];
    const buckets = {};
    const bucket = (k) => (buckets[k] = buckets[k] || { p: [], n: [], u: [], c: [] });
    const push = (d, x, y, z, nx, ny, nz, u, v, t) => { d.p.push(x, y, z); d.n.push(nx, ny, nz); d.u.push(u, v); d.c.push(t.r, t.g, t.b); };
    const quad = (d, a, b, h0, h1, nx, nz, u0, u1, v0, v1, t) => {
      // a, b: [east, north]; scene x = east, y = up, z = -north
      push(d, a[0], h0, -a[1], nx, 0, nz, u0, v0, t); push(d, b[0], h0, -b[1], nx, 0, nz, u1, v0, t); push(d, b[0], h1, -b[1], nx, 0, nz, u1, v1, t);
      push(d, a[0], h0, -a[1], nx, 0, nz, u0, v0, t); push(d, b[0], h1, -b[1], nx, 0, nz, u1, v1, t); push(d, a[0], h1, -a[1], nx, 0, nz, u0, v1, t);
    };
    const white = col(0xffffff);
    const parts = [];
    for (const b of site.buildings) {
      parts.push(b);
      if (b.roof && b.roof.shape === 'barrel') parts.push(...armoryPavilions(b));
    }
    for (const b of parts) {
      let ring = b.polygon;
      let area = 0;
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) area += ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1];
      if (Math.abs(area) < 1) continue;
      if (area < 0) ring = ring.slice().reverse(); // walk counter clockwise so walls face out
      const ccw = true;
      const h = b.height_m;
      const style = b.style || (b.roof && b.roof.shape === 'barrel' ? 'armory'
        : b.material === 'brick' ? 'brick' : ['limestone', 'tan', 'tan', 'modern', 'limestone'][(rng() * 5) | 0]);
      const k = 0.9 + rng() * 0.16; const tint = new T.Color(k, k, k);
      const bands = h >= 4;
      const parapet = style === 'armory' ? 1.1 : style === 'pavilion' ? 1.5 : PARAPET_M; // Armory: stone cornice and parapet
      const body0 = bands ? PLINTH_M : 0; const body1 = bands ? h - parapet : h;
      const storeys = style === 'armory' || style === 'pavilion' ? 1 : Math.max(1, Math.round((body1 - body0) / STOREY_M));
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i]; const c = ring[(i + 1) % ring.length];
        const dx = c[0] - a[0]; const dn = c[1] - a[1]; const len = Math.hypot(dx, dn);
        if (len < 0.05) continue;
        // outward normal in east/north, then scene (x = east, z = -north)
        const on = ccw ? [dn / len, -dx / len] : [-dn / len, dx / len];
        const nx = on[0]; const nz = -on[1];
        const bays = Math.max(1, Math.round(len / (BAY[style] || BAY_M)));
        quad(bucket(style), a, c, body0, body1, nx, nz, 0, bays, 0, storeys, tint);
        if (bands) {
          quad(bucket('plinth'), a, c, 0, PLINTH_M, nx, nz, 0, Math.max(1, Math.round(len / 2.4)), 0, 1, tint);
          quad(bucket('parapet'), a, c, h - parapet, h, nx, nz, 0, Math.max(1, Math.round(len / 2.4)), 0, 1, tint);
        }
      }
      // Roof cap: aerial pixels when the whole footprint is inside the image.
      const inAerial = ring.every(([e, n]) => core.aerialUV(e, n, site.imagery));
      let tris;
      try { tris = T.ShapeUtils.triangulateShape(ring.map(([e, n]) => new T.Vector2(e, n)), []); } catch (err) { tris = []; }
      const capD = bucket(inAerial && !b.style ? 'roofAerial' : 'roofPlain'); // pavilion tops: plain, the aerial there is the vault edge
      const roofTint = inAerial && !b.style ? white : col([0x9d988e, 0x8c8780, 0xa49a8a][(rng() * 3) | 0]);
      for (const t of tris) {
        const [p0, p1, p2] = t.map((q) => ring[q]);
        const up = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1]) > 0;
        const idx = up ? t : [t[0], t[2], t[1]];
        for (const q of idx) {
          const [e, n] = ring[q];
          push(capD, e, h, -n, 0, 1, 0, ...(inAerial && !b.style ? core.aerialUV(e, n, site.imagery) : [e / 8, n / 8]), roofTint);
        }
      }
      if (b.roof && b.roof.shape === 'barrel') { addVault(b, bucket('seam'), bucket('lunette'), white); addArchFrames(b, bucket('concrete')); addArmoryDetails(b); }
    }
    const order = Object.keys(buckets);
    if (!order.length) return;
    const geo = keep(new T.BufferGeometry());
    const cat = (key) => new Float32Array([].concat(...order.map((o) => buckets[o][key])));
    geo.setAttribute('position', new T.BufferAttribute(cat('p'), 3));
    geo.setAttribute('normal', new T.BufferAttribute(cat('n'), 3));
    geo.setAttribute('uv', new T.BufferAttribute(cat('u'), 2));
    geo.setAttribute('color', new T.BufferAttribute(cat('c'), 3));
    let start = 0;
    const mats = order.map((o, i) => {
      const count = buckets[o].p.length / 3;
      geo.addGroup(start, count, i); start += count;
      if (o === 'roofAerial') { const m = keep(new T.MeshLambertMaterial({ vertexColors: true, color: col(0x9d9a92) })); self.aerialRoofMat = m; return m; } // aerial map set on load
      if (o === 'roofPlain') return keep(new T.MeshLambertMaterial({ vertexColors: true }));
      if (o === 'concrete') return keep(new T.MeshStandardMaterial({ vertexColors: true, color: col(0xd9d6ca), roughness: 0.95, side: T.DoubleSide }));
      if (o === 'seam') return keep(new T.MeshStandardMaterial({ vertexColors: true, map: seamTex(), roughness: 0.55, metalness: 0.35 }));
      const map = styles.includes(o) ? styleTex(o) : o === 'lunette' ? lunetteTex(self.vaultHalf, self.vaultRise) : stoneTex(o === 'parapet');
      return keep(new T.MeshStandardMaterial({ vertexColors: true, map, roughness: 0.92, metalness: 0, side: o === 'lunette' ? T.DoubleSide : T.FrontSide }));
    });
    const mesh = new T.Mesh(geo, mats);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    groups.buildings.add(mesh);
  }

  // The Armory's footprint box and the ASSUMED dimensions from site.json.
  function armoryBox(b) {
    const es = b.polygon.map((q) => q[0]); const ns = b.polygon.map((q) => q[1]);
    return { e0: Math.min(...es), e1: Math.max(...es), n0: Math.min(...ns), n1: Math.max(...ns), r: b.roof };
  }
  // Four taller brick corner pavilions (ASSUMED), pushed 0.15 m proud of the
  // wing walls so the faces do not fight.
  function armoryPavilions(b) {
    const { e0, e1, n0, n1, r } = armoryBox(b);
    if (!(r.pavilion_m > b.height_m) || !(r.pavilion_len_m > 0) || !(r.pavilion_depth_m > 0)) return [];
    const o = 0.15; const L = r.pavilion_len_m; const D = r.pavilion_depth_m;
    return [[e0 - o, n0 - o], [e1 - L, n0 - o], [e0 - o, n1 - D], [e1 - L, n1 - D]].map(([e, n]) => ({
      polygon: [[e, n], [e + L + o, n], [e + L + o, n + D + o], [e, n + D + o]], height_m: r.pavilion_m, style: 'pavilion', name: '',
    }));
  }
  // ASSUMED barrel vault over the hall inside the brick wing, springing from
  // the wing top inset_m in from each long wall. Curved roof gets the seam
  // texture (u along the axis, v up the arc); the two end walls get the
  // lunette (u across the span, v from wing top to crown).
  function addVault(b, roofOut, wallOut, tint) {
    const { e0, e1, n0, n1, r } = armoryBox(b);
    const alongEast = r.axis === 'east'; const inset = r.inset_m || 0;
    const rect = alongEast ? [[e0, n0 + inset], [e1, n0 + inset], [e1, n1 - inset], [e0, n1 - inset]]
      : [[e0 + inset, n0], [e1 - inset, n0], [e1 - inset, n1], [e0 + inset, n1]];
    const v = core.barrelRoof(rect, b.height_m, r.rise_m, r.axis, 40);
    if (!v) return;
    const c = new T.Vector3((e0 + e1) / 2, (n0 + n1) / 2, b.height_m - r.rise_m * 4);
    const across = v.pts.map((q) => (alongEast ? q[1] : q[0]));
    const lo = Math.min(...across); const span = Math.max(...across) - lo;
    self.vaultHalf = span / 2; self.vaultRise = r.rise_m;
    const R = (self.vaultHalf ** 2 + r.rise_m ** 2) / (2 * r.rise_m);
    const A = new T.Vector3(); const B = new T.Vector3(); const C = new T.Vector3(); const nrm = new T.Vector3(); const out = new T.Vector3();
    const nRoof = v.tris.length / 2; // curved strip first, then the two end walls
    v.tris.forEach((t, i) => {
      const curved = i < nRoof;
      let [ia, ib, ic] = t;
      A.fromArray(v.pts[ia]); B.fromArray(v.pts[ib]); C.fromArray(v.pts[ic]);
      nrm.subVectors(B, A).cross(out.subVectors(C, A)).normalize();
      const away = A.clone().add(B).add(C).divideScalar(3).sub(c);
      if (curved) { if (alongEast) away.x = 0; else away.y = 0; } else { away.z = 0; if (alongEast) away.y = 0; else away.x = 0; }
      if (nrm.dot(away) < 0) { [ib, ic] = [ic, ib]; nrm.negate(); }
      const d = curved ? roofOut : wallOut;
      for (const k of [ia, ib, ic]) {
        const [e, n, hh] = v.pts[k];
        const a = alongEast ? e : n; const x = ((alongEast ? n : e) - lo) / span;
        const uv = curved ? [a / 8.8, x * 6] : [x, (hh - b.height_m) / r.rise_m];
        let ne = nrm.x; let nn = nrm.y; let nu = nrm.z;
        if (curved) { // smooth: radial from the arc centre, so the vault shades as one curve
          const off = (alongEast ? n : e) - (lo + span / 2); const up = hh - (b.height_m - (R - r.rise_m));
          const l = Math.hypot(off, up) || 1;
          ne = alongEast ? 0 : off / l; nn = alongEast ? off / l : 0; nu = up / l;
        }
        // ENU (e, n, up) to scene (x = e, y = up, z = -n)
        d.p.push(e, hh, -n); d.n.push(ne, nu, -nn); d.u.push(uv[0], uv[1]); d.c.push(tint.r, tint.g, tint.b);
      }
    });
  }
  // Deep concrete arch frames at both vault ends (ASSUMED after public
  // photographs): a band about 3.4 m wide standing 0.9 m proud of the
  // glazing, with its inner reveal, following the vault's segmental arc.
  function addArchFrames(b, d) {
    const { e0, e1, n0, n1, r } = armoryBox(b);
    if (r.axis !== 'east') return; // the Armory's vault runs east; only that case is modelled
    const mid = (n0 + n1) / 2; const half = (n1 - n0) / 2 - (r.inset_m || 0);
    const R = (half * half + r.rise_m ** 2) / (2 * r.rise_m); const ch = b.height_m - (R - r.rise_m);
    const Ri = R - 3.4; const th0 = Math.asin(Math.min(1, half / R)); const k = 40; const depth = 0.9;
    const t = col(0xffffff);
    const P = (ax, rad, th) => { const yy = Math.max(b.height_m, ch + rad * Math.cos(th)); return [ax, yy, -(mid + rad * Math.sin(th))]; };
    const tri = (A, B, C) => {
      const u = [B[0] - A[0], B[1] - A[1], B[2] - A[2]]; const v = [C[0] - A[0], C[1] - A[1], C[2] - A[2]];
      const nx = u[1] * v[2] - u[2] * v[1]; const ny = u[2] * v[0] - u[0] * v[2]; const nz = u[0] * v[1] - u[1] * v[0]; const l = Math.hypot(nx, ny, nz) || 1;
      for (const q of [A, B, C]) { d.p.push(q[0], q[1], q[2]); d.n.push(nx / l, ny / l, nz / l); d.u.push(0, 0); d.c.push(t.r, t.g, t.b); }
    };
    const quad4 = (A, B, C, D) => { tri(A, B, C); tri(A, C, D); };
    for (const [wall, out] of [[e0, -1], [e1, 1]]) {
      const front = wall + out * depth;
      for (let i = 0; i < k; i++) {
        const a = -th0 + (2 * th0 * i) / k; const c = -th0 + (2 * th0 * (i + 1)) / k;
        quad4(P(front, Ri, a), P(front, R, a), P(front, R, c), P(front, Ri, c)); // face
        quad4(P(wall, Ri, a), P(front, Ri, a), P(front, Ri, c), P(wall, Ri, c)); // inner reveal
        quad4(P(wall, R, a), P(front, R, a), P(front, R, c), P(wall, R, c)); // top, under the roof edge
      }
    }
  }

  // Entrances and the flagpole (ASSUMED after public photographs): an arched
  // doorway at the middle of the west wall and of the south wall, and a
  // flagpole on the west lawn in front of the west door.
  function addArmoryDetails(b) {
    const { e0, e1, n0, n1 } = armoryBox(b);
    const doorTex = keep(canvasTex(T, 192, 192, (g, w, h) => {
      brickField(g, 0, 0, w, h, [122, 58, 48], '#a89886', 3.4);
      g.translate(w * 0.17, 0); w *= 0.66; // door bay inside a band of plain brick
      g.fillStyle = '#d6ccb8'; g.beginPath(); g.arc(w / 2, h * 0.36, w * 0.5, Math.PI, 0); g.lineTo(w, h); g.lineTo(0, h); g.closePath(); g.fill();
      g.fillStyle = '#26221f'; g.beginPath(); g.arc(w / 2, h * 0.36, w * 0.38, Math.PI, 0); g.lineTo(w * 0.88, h); g.lineTo(w * 0.12, h); g.closePath(); g.fill();
      g.fillStyle = '#6f7b84'; g.beginPath(); g.arc(w / 2, h * 0.36, w * 0.34, Math.PI, 0); g.closePath(); g.fill();
      g.strokeStyle = '#e9e4da'; g.lineWidth = 2; for (let a = 1; a < 6; a++) { const t = Math.PI + (a * Math.PI) / 6; g.beginPath(); g.moveTo(w / 2, h * 0.36); g.lineTo(w / 2 + Math.cos(t) * w * 0.34, h * 0.36 + Math.sin(t) * w * 0.34); g.stroke(); }
      g.fillStyle = '#4b4a46'; g.fillRect(w * 0.18, h * 0.5, w * 0.31, h * 0.5); g.fillRect(w * 0.51, h * 0.5, w * 0.31, h * 0.5);
      g.fillStyle = '#d6ccb8'; g.fillRect(w / 2 - 5, h * 0.36 - w * 0.5 - 2, 10, 14);
    }, false));
    const mat = keep(new T.MeshStandardMaterial({ map: doorTex, roughness: 0.85, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
    const geo = keep(new T.PlaneGeometry(6.4, 6.4)); geo.translate(0, 0.9 + 3.2, 0); // above the stone base course
    const west = new T.Mesh(geo, mat); west.position.set(e0 - 0.08, 0, -(n0 + n1) / 2); west.rotation.y = -Math.PI / 2; groups.buildings.add(west);
    const south = new T.Mesh(geo, mat); south.position.set((e0 + e1) / 2, 0, -(n0 - 0.08)); groups.buildings.add(south);
    // SYNTHETIC paved apron in front of the west door: it also covers a dark
    // leaning-roof artefact the aerial leaves on the entrance walk.
    const apron = new T.Mesh(keep(new T.PlaneGeometry(18, 6)), keep(new T.MeshLambertMaterial({ color: col(0xa8a397), polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3 })));
    apron.rotation.x = -Math.PI / 2; apron.position.set(e0 - 9, 0.05, -(n0 + n1) / 2); apron.receiveShadow = true; groups.buildings.add(apron);
    const pole = new T.Mesh(keep(new T.CylinderGeometry(0.06, 0.1, 12, 8)), keep(new T.MeshStandardMaterial({ color: col(0xd8d8d4), roughness: 0.4, metalness: 0.6 })));
    pole.position.set(e0 - 9, 6, -((n0 + n1) / 2 + 4)); pole.castShadow = true; groups.buildings.add(pole);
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
      const m = 40; // about 90 m soft edge into the town ground
      for (let i = 0; i < m; i++) { const a = (i + 1) / m; g.fillStyle = `rgb(${255 * a},${255 * a},${255 * a})`; g.fillRect(i, i, cw - 2 * i, ch - 2 * i); }
    }, false));
    new T.TextureLoader().load(im.file, (tex) => {
      if (disposed) { tex.dispose(); return; }
      keep(tex);
      tex.encoding = T.sRGBEncoding;
      tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
      // ponytail: drape historical orthophoto on flat OSM caps; a surveyed mesh is needed for real roof structure.
      // Roofs and ground share one tint so mapped roofs read like the photo.
      const groundTint = col(0xf2e9d6);
      if (self.aerialRoofMat) { self.aerialRoofMat.map = tex; self.aerialRoofMat.color.copy(groundTint); self.aerialRoofMat.needsUpdate = true; }
      const mat = keep(new T.MeshLambertMaterial({ map: tex, alphaMap: fade, transparent: true, color: groundTint }));
      const plane = new T.Mesh(keep(new T.PlaneGeometry(w, h)), mat);
      plane.rotation.x = -Math.PI / 2;
      plane.position.set((im.west + im.east) / 2, 0, -(im.south + im.north) / 2);
      plane.receiveShadow = true;
      plane.renderOrder = -1;
      groups.site.add(plane);
      if (self.landuseMesh) self.landuseMesh.visible = false;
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
    addLabel('SYNTHETIC test course<small>Illustrative, on an ASSUMED lawn; the 2019 aerial shows this lawn largely under tree canopy, only partly modelled</small>', new T.Vector3((pE0 + pE1) / 2, 3, -pN1), 'course', 8, 1600);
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
    // Trunks stay 1.8 m off every recorded path; crowns may overhang it, as
    // the real canopy over the west lawn does in the aerial.
    const trees = points.filter(([e, n]) => clear(e, n, 1.8));
    // Mature late summer campus trees, sized to the aerial's canopies
    // (crowns about 8 to 12 m across). Size, form and colour SYNTHETIC.
    plantTrees(trees, { r: [3.8, 6.0], h: [7.0, 10.0], squash: 0.85, trunk: [2.6, 3.6], trunkW: 3.4, tones: [0x5d7a3e, 0x67843f, 0x55733a, 0x6d8844, 0x5f7c46, 0x718a48] });
  }

  const trunkGeo = keep(new T.CylinderGeometry(0.06, 0.09, 1, 7));
  trunkGeo.translate(0, 0.5, 0);
  const trunkMat = keep(new T.MeshStandardMaterial({ color: col(0x5a4a3a), roughness: 1 }));
  // Leaf cluster card: dense overlapping leaves, darker towards the middle so
  // stacked cards read as a full crown with depth (SYNTHETIC form).
  const leafTex = keep(canvasTex(T, 256, 256, (g, w, h) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 420; i++) {
      const a = rng() * Math.PI * 2; const r = Math.pow(rng(), 0.6) * w * 0.46;
      const x = w / 2 + Math.cos(a) * r; const y = h / 2 + Math.sin(a) * r;
      g.save(); g.translate(x, y); g.rotate(rng() * Math.PI);
      const shade = Math.round(95 + (r / (w * 0.46)) * 90 + rng() * 70);
      g.fillStyle = `rgb(${shade},${shade},${shade})`;
      g.beginPath(); g.ellipse(0, 0, 5 + rng() * 6, 2.5 + rng() * 3, 0, 0, Math.PI * 2); g.fill(); g.restore();
    }
  }, false));
  const leafGeo = keep(new T.PlaneGeometry(1, 1));
  leafTex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const leafMat = keep(new T.MeshStandardMaterial({ map: leafTex, alphaMap: leafTex, alphaTest: 0.3, alphaToCoverage: true, side: T.DoubleSide, roughness: 0.95, emissive: col(0x1d2a14), emissiveIntensity: 0.35 }));

  function plantTrees(list, o) {
    if (!list.length) return;
    // ponytail: instanced cutout leaf clusters, not botanically reconstructed trees.
    const sprays = small ? 85 : 170;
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
        const size = r * (0.55 + rng() * 0.32);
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
      buildPath(s, 'true', 0.033, () => 0.2, () => tColor, false, groups.truth),
      buildPath(s, 'naive', 0.036, () => 0.17, () => nColor, true, groups.naive),
      buildPath(s, 'estimate', 0.039, (i) => (s[i].quarantined.length ? 0.38 : 0.24), (i) => (s[i].quarantined.length ? qColor : oColor), false, groups.estimate),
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
      const label = addLabel(esc(g.id), new T.Vector3(g.east, 1.5, -g.north), 'target', 0, 40);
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
    // Opening view: over the course towards the Armory so the place is recognisable.
    if (mode === 'course') return portrait()
      ? { target: self.courseCenter.clone().lerp(self.venue, 0.08), r: 120, phi: 1.02, theta: th + 0.22 } // phone: course in the visible strip, Armory behind
      : { target: self.courseCenter.clone().lerp(self.venue, 0.3), r: 95, phi: 1.16, theta: th + 0.22 };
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
  // ?view=x,y,z,tx,ty,tz (scene metres) pins the camera, for repeatable
  // review captures of one spot. Not linked from the page.
  const pinned = (new URLSearchParams(location.search).get('view') || '').split(',').map(Number);
  self.startIntro = (done) => {
    self.introStarted = true;
    if (pinned.length === 6 && pinned.every(Number.isFinite)) {
      camera.position.set(pinned[0], pinned[1], pinned[2]); controls.target.set(pinned[3], pinned[4], pinned[5]); camera.lookAt(controls.target);
      if (done) done();
      return;
    }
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
      for (const o of [disc, discEdge]) o.position.set(s.estimate[0], 0.042, -s.estimate[1]);
      tolRing.position.set(s.estimate[0], 0.045, -s.estimate[1]);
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
  // Panels a label must not sit under, in stage pixels.
  const panelEls = ['.topbar', '#mission', '#legend', '#transport', '#attrib', '.instruments', '#errorCard'].map((q) => document.querySelector(q)).filter(Boolean);
  function panelRects() {
    const st = ui.stage.getBoundingClientRect();
    const out = [];
    for (const el of panelEls) {
      if (el.hidden || el.offsetParent === null) continue;
      const r = el.getBoundingClientRect();
      if (r.width && r.height) out.push({ left: r.left - st.left, top: r.top - st.top, right: r.right - st.left, bottom: r.bottom - st.top });
    }
    return out;
  }
  function updateLabels() {
    const w = ui.stage.clientWidth; const h = ui.stage.clientHeight;
    const panels = panelRects(); const view = { left: 0, top: 0, right: w, bottom: h };
    if (!cartLabel && paths) cartLabel = addLabel('Cart', cartPos, 'cart', 140, 99999);
    for (const it of labelItems) {
      const d = camera.position.distanceTo(it.pos);
      proj.copy(it.pos).project(camera);
      const vis = d >= it.near && d <= it.far && proj.z < 1 && Math.abs(proj.x) < 1.05 && Math.abs(proj.y) < 1.05;
      if (vis !== it.visible) { it.el.style.display = vis ? '' : 'none'; it.visible = vis; }
      if (!vis) continue;
      // keep the whole label on screen and off every panel (a covered
      // SYNTHETIC caveat is no caveat); hide it if there is no room
      const at = core.placeLabel({ x: (proj.x * 0.5 + 0.5) * w, y: (-proj.y * 0.5 + 0.5) * h - 8, w: it.el.offsetWidth || 0, h: it.el.offsetHeight || 0 }, panels, view);
      if (!at) { it.el.style.display = 'none'; it.visible = false; continue; }
      it.el.style.transform = `translate3d(${at.x.toFixed(1)}px, ${(at.y + 8).toFixed(1)}px, 0) translate(-50%, calc(-100% - 8px))`;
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
