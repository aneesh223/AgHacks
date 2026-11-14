// Pure helpers for the UIUC field rehearsal replay viewer.
// No DOM, no Three.js. Tested by web/sim/test.mjs under Node.
//
// Replay semantics: samples are recorded outputs of the Python
// pocketnav filter and gate on SYNTHETIC inputs. Positions are
// linearly interpolated between samples for smooth motion only.
// Every categorical or quantitative readout (decision, reason,
// quarantine set, err95_m) is held stepwise from the last recorded
// sample at or before the playhead and is never interpolated.

export const DECISIONS = ['TREAT', 'HOLD', 'STOP'];
// Same spherical ENU as the data (pocketnav.navigation.latlon_to_enu).
const EARTH_R = 6371000;

const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
const isPt = (p) => Array.isArray(p) && p.length >= 2 && isNum(p[0]) && isNum(p[1]);

export function clampTime(t, start, end) {
  if (!isNum(t)) return start;
  return t < start ? start : t > end ? end : t;
}

// Index i of the last sample with samples[i].t <= t (binary search).
export function findSegment(samples, t) {
  let lo = 0;
  let hi = samples.length - 1;
  if (t >= samples[hi].t) return hi;
  if (t <= samples[0].t) return 0;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (samples[mid].t <= t) lo = mid;
    else hi = mid;
  }
  return lo;
}

function lerpPt(a, b, u) {
  return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u];
}

export function sampleAt(samples, t) {
  if (!Array.isArray(samples) || samples.length === 0) return null;
  const start = samples[0].t;
  const end = samples[samples.length - 1].t;
  const tc = clampTime(t, start, end);
  const i = findSegment(samples, tc);
  const a = samples[i];
  const b = samples[Math.min(i + 1, samples.length - 1)];
  const span = b.t - a.t;
  const u = span > 0 ? (tc - a.t) / span : 0;
  return {
    t: tc,
    index: i,
    true: lerpPt(a.true, b.true, u),
    estimate: lerpPt(a.estimate, b.estimate, u),
    naive: lerpPt(a.naive, b.naive, u),
    err95_m: a.err95_m,
    naive_err95_m: a.naive_err95_m ?? null,
    true_error_m: a.true_error_m ?? null,
    decision: a.decision,
    reason: a.reason,
    quarantined: a.quarantined.slice(),
  };
}

// Heading in radians from east, counter clockwise toward north.
export function headingEN(a, b) {
  const de = b[0] - a[0];
  const dn = b[1] - a[1];
  if (!isNum(de) || !isNum(dn) || Math.hypot(de, dn) < 1e-6) return null;
  return Math.atan2(dn, de);
}

// Heading of the recorded path `key` at time t. Stationary segments
// look forward, then backward, then fall back to `fallback`.
export function headingAt(samples, key, t, fallback) {
  if (!Array.isArray(samples) || samples.length < 2) return fallback;
  const i = Math.min(findSegment(samples, clampTime(t, samples[0].t, samples[samples.length - 1].t)), samples.length - 2);
  for (let j = i; j < samples.length - 1; j++) {
    const h = headingEN(samples[j][key], samples[j + 1][key]);
    if (h !== null) return h;
  }
  for (let j = i - 1; j >= 0; j--) {
    const h = headingEN(samples[j][key], samples[j + 1][key]);
    if (h !== null) return h;
  }
  return fallback;
}

// Wheel spin (radians) for a displacement projected on the heading.
export function wheelAngleDelta(prev, next, heading, radius) {
  const de = next[0] - prev[0];
  const dn = next[1] - prev[1];
  if (!isNum(de) || !isNum(dn) || !isNum(heading) || !(radius > 0)) return 0;
  const along = de * Math.cos(heading) + dn * Math.sin(heading);
  return along / radius;
}

export function enuToScene(east, north, height = 0) {
  return { x: east, y: height, z: -north };
}

// Local tangent plane approximation around the data origin.
export function enuToLatLon(east, north, origin) {
  const lat = origin.lat + (north / EARTH_R) * (180 / Math.PI);
  const lon = origin.lon + (east / (EARTH_R * Math.cos((origin.lat * Math.PI) / 180))) * (180 / Math.PI);
  return { lat, lon };
}

export function latLonToEnu(lat, lon, origin) {
  const north = ((lat - origin.lat) * Math.PI * EARTH_R) / 180;
  const east = ((lon - origin.lon) * Math.PI * EARTH_R * Math.cos((origin.lat * Math.PI) / 180)) / 180;
  return { east, north };
}

export function sameOrigin(a, b, eps = 1e-6) {
  return !!a && !!b && isNum(a.lat) && isNum(b.lat) && Math.abs(a.lat - b.lat) < eps && Math.abs(a.lon - b.lon) < eps;
}

// Transport clock. Pure: every function returns a new object.
export function createClock(start, end) {
  return { t: start, start, end, playing: false, ended: false };
}

export function setPlaying(c, playing) {
  if (playing && (c.ended || c.t >= c.end)) return { ...c, t: c.start, ended: false, playing: true };
  return { ...c, playing: !!playing };
}

export function stepClock(c, dt, speed) {
  if (!c.playing || !isNum(dt) || !isNum(speed) || dt <= 0) return c;
  const t = c.t + dt * speed;
  if (t >= c.end) return { ...c, t: c.end, playing: false, ended: true };
  return { ...c, t };
}

export function seekClock(c, t) {
  const tc = clampTime(t, c.start, c.end);
  return { ...c, t: tc, ended: tc >= c.end && !c.playing ? c.ended : false };
}

// Scenario change: restart the chosen recording, keep play intent.
export function resetClock(c, start, end) {
  return { t: start, start, end, playing: c.playing, ended: false };
}

export function faultPhase(fault, t) {
  if (!fault || !isNum(fault.start_s) || !isNum(fault.end_s)) return { phase: 'none' };
  if (t < fault.start_s) return { phase: 'before', in_s: fault.start_s - t };
  if (t < fault.end_s) return { phase: 'active', left_s: fault.end_s - t };
  return { phase: 'after', since_s: t - fault.end_s };
}

// Quarantine onset and clear times read from the recorded trace,
// from the fault start onward (or the whole run without a fault).
export function recoveryInfo(scenario) {
  const f = scenario.fault;
  const from = f && isNum(f.start_s) ? f.start_s : -Infinity;
  const sources = new Set();
  let onset = null;
  let cleared = null;
  for (const s of scenario.samples) {
    if (s.t < from) continue;
    if (s.quarantined.length) {
      s.quarantined.forEach((q) => sources.add(q));
      if (onset === null) onset = s.t;
      cleared = null;
    } else if (onset !== null && cleared === null) {
      cleared = s.t;
    }
  }
  return { sources: [...sources], onset_s: onset, cleared_s: cleared };
}

// Contiguous runs of the recorded decision for timeline strips.
export function decisionRuns(samples) {
  const runs = [];
  for (let i = 0; i < samples.length; i++) {
    const s = samples[i];
    const last = runs[runs.length - 1];
    if (last && last.decision === s.decision) continue;
    if (last) last.end = s.t;
    runs.push({ decision: s.decision, start: s.t, end: s.t });
  }
  if (runs.length) runs[runs.length - 1].end = samples[samples.length - 1].t;
  return runs;
}

// Scale bar: largest 1/2/5 x 10^k metres that fits in targetPx.
export function niceScale(metersPerPx, targetPx) {
  if (!isNum(metersPerPx) || metersPerPx <= 0 || !isNum(targetPx) || targetPx <= 0) return null;
  const max = metersPerPx * targetPx;
  const p = Math.pow(10, Math.floor(Math.log10(max)));
  const meters = [5, 2, 1].map((m) => m * p).find((m) => m <= max) || p;
  return { meters, px: meters / metersPerPx };
}

// Recorded per-target gate outcome, revealed stepwise at its
// decision time. Before that the target is pending.
export function targetStateAt(target, t) {
  if (!target || target.decision == null || !isNum(target.decision_t_s)) return 'pending';
  return t >= target.decision_t_s ? target.decision : 'pending';
}

const gpsOut = (q) => Array.isArray(q) && q.some((x) => String(x).toLowerCase() === 'gps');

// Recorded TREATs while GPS is quarantined (must be empty), as times
// for samples and ids for targets.
export function auditTrace(scenario) {
  const bad = scenario.samples.filter((s) => s.decision === 'TREAT' && gpsOut(s.quarantined)).map((s) => s.t);
  for (const g of scenario.targets || []) if (g.decision === 'TREAT' && gpsOut(g.quarantined)) bad.push(g.id);
  return bad;
}

function checkOrigin(o, errors, where) {
  if (!o || !isNum(o.lat) || !isNum(o.lon) || Math.abs(o.lat) > 90 || Math.abs(o.lon) > 180) {
    errors.push(`${where}: origin must have finite lat and lon`);
    return false;
  }
  return true;
}

// Positions further than this from the origin break the local tangent
// plane approximation, and they would make course geometry unbounded.
export const MAX_LOCAL_M = 50000;
// Smallest SYNTHETIC canopy row spacing drawn; anything tighter is
// treated as malformed rather than drawn as millions of rows.
export const MIN_ROW_SPACING_M = 0.5;
const inLocal = (p) => Math.abs(p[0]) <= MAX_LOCAL_M && Math.abs(p[1]) <= MAX_LOCAL_M;

function checkCourse(course, errors) {
  if (course == null) return;
  if (typeof course !== 'object') { errors.push('replays: provenance.course must be an object'); return; }
  const has = (k) => course[k] !== undefined && course[k] !== null;
  if (has('row_spacing_m') && !(isNum(course.row_spacing_m) && course.row_spacing_m >= MIN_ROW_SPACING_M && course.row_spacing_m <= 1000)) {
    errors.push(`replays: provenance.course.row_spacing_m must be a number from ${MIN_ROW_SPACING_M} to 1000 m`);
  }
  if (has('start_east_north_m') && !(isPt(course.start_east_north_m) && course.start_east_north_m.length === 2 && inLocal(course.start_east_north_m))) {
    errors.push('replays: provenance.course.start_east_north_m must be a finite [east, north] near the origin');
  }
  if (has('rows') && !(Number.isInteger(course.rows) && course.rows >= 1 && course.rows <= 1000)) {
    errors.push('replays: provenance.course.rows must be a whole number from 1 to 1000');
  }
  if (has('length_m') && !(isNum(course.length_m) && course.length_m > 0 && course.length_m <= 2 * MAX_LOCAL_M)) {
    errors.push('replays: provenance.course.length_m must be a positive finite length');
  }
}

export function validateReplays(doc) {
  const errors = [];
  if (!doc || typeof doc !== 'object') return { ok: false, errors: ['replays: not a JSON object'] };
  if (doc.label !== 'SYNTHETIC') errors.push('replays: label must be SYNTHETIC');
  checkOrigin(doc.origin, errors, 'replays');
  if (!isNum(doc.tolerance_m) || doc.tolerance_m <= 0) errors.push('replays: tolerance_m must be a positive number');
  checkCourse(doc.provenance && doc.provenance.course, errors);
  if (!Array.isArray(doc.scenarios) || doc.scenarios.length === 0) errors.push('replays: scenarios must be a non-empty list');
  (Array.isArray(doc.scenarios) ? doc.scenarios : []).forEach((sc, k) => {
    const w = `scenario ${sc && sc.id ? sc.id : k}`;
    if (!sc || typeof sc.id !== 'string') return errors.push(`${w}: missing id`);
    if (typeof sc.title !== 'string') errors.push(`${w}: missing title`);
    const f = sc.fault;
    if (f != null) {
      for (const key of ['start_s', 'end_s']) {
        if (f[key] != null && !isNum(f[key])) errors.push(`${w}: fault.${key} must be a number or null`);
      }
      if (isNum(f.start_s) && isNum(f.end_s) && f.end_s < f.start_s) errors.push(`${w}: fault ends before it starts`);
    }
    if (!Array.isArray(sc.samples) || sc.samples.length < 2) return errors.push(`${w}: needs at least two samples`);
    let prevT = -Infinity;
    for (let i = 0; i < sc.samples.length; i++) {
      const s = sc.samples[i];
      const ws = `${w} sample ${i}`;
      if (!s || !isNum(s.t)) { errors.push(`${ws}: t not finite`); break; }
      if (s.t <= prevT) { errors.push(`${ws}: time not increasing`); break; }
      prevT = s.t;
      if (!isPt(s.true) || !isPt(s.estimate) || !isPt(s.naive)) { errors.push(`${ws}: true, estimate and naive need finite [east, north]`); break; }
      if (!inLocal(s.true) || !inLocal(s.estimate) || !inLocal(s.naive)) { errors.push(`${ws}: position more than ${MAX_LOCAL_M / 1000} km from the origin`); break; }
      if (!['err95_m', 'naive_err95_m', 'true_error_m'].every((k) => s[k] == null || isNum(s[k])) || s.err95_m === undefined) { errors.push(`${ws}: err95_m, naive_err95_m and true_error_m must be finite or null`); break; }
      if (!DECISIONS.includes(s.decision)) { errors.push(`${ws}: decision must be TREAT, HOLD or STOP`); break; }
      if (!Array.isArray(s.quarantined) || !s.quarantined.every((q) => typeof q === 'string')) { errors.push(`${ws}: quarantined must be a list of names`); break; }
      if (typeof s.reason !== 'string') { errors.push(`${ws}: reason must be text`); break; }
    }
    if (!Array.isArray(sc.targets) || !sc.targets.every((g) => g && isNum(g.east) && isNum(g.north) && inLocal([g.east, g.north]))) {
      errors.push(`${w}: targets need finite east and north near the origin`);
    } else if (!sc.targets.every((g) => g.decision == null || (DECISIONS.includes(g.decision) && isNum(g.decision_t_s)))) {
      errors.push(`${w}: target decisions need TREAT, HOLD or STOP and a finite decision_t_s`);
    }
  });
  return { ok: errors.length === 0, errors, data: errors.length ? null : doc };
}

const polyOk = (p, min) => Array.isArray(p) && p.length >= min && p.every(isPt);

// Site geometry: top level must be sound; bad individual features
// are dropped and counted so the scene can say so.
export function validateSite(doc) {
  const errors = [];
  if (!doc || typeof doc !== 'object') return { ok: false, errors: ['site: not a JSON object'], dropped: 0 };
  if (!checkOrigin(doc.origin, errors, 'site')) return { ok: false, errors, dropped: 0 };
  let dropped = 0;
  const keep = (list, ok) => {
    const arr = Array.isArray(list) ? list : [];
    const out = arr.filter(ok);
    dropped += arr.length - out.length;
    return out;
  };
  const site = {
    origin: doc.origin,
    buildings: keep(doc.buildings, (b) => b && polyOk(b.polygon, 3) && isNum(b.height_m) && b.height_m > 0),
    roads: keep(doc.roads, (r) => r && polyOk(r.points, 2) && isNum(r.width_m) && r.width_m > 0),
    landuse: keep(doc.landuse, (l) => l && polyOk(l.polygon, 3)),
    landmarks: keep(doc.landmarks, (m) => m && typeof m.name === 'string' && isNum(m.east) && isNum(m.north)),
    trees: keep(doc.trees, (t) => t && isNum(t.east) && isNum(t.north) && inLocal([t.east, t.north])),
    tree_rows: keep(doc.tree_rows, (r) => r && polyOk(r.points, 2) && r.points.every(inLocal)),
    imagery: null,
    provenance: doc.provenance && typeof doc.provenance === 'object' ? doc.provenance : {},
    raw: doc,
  };
  const im = doc.imagery;
  if (im && typeof im.file === 'string' && ['west', 'east', 'south', 'north'].every((k) => isNum(im[k])) && im.east > im.west && im.north > im.south) {
    site.imagery = im;
  } else if (im) {
    errors.push('site: imagery bounds invalid, imagery not shown');
  }
  return { ok: true, errors, dropped, site };
}

/* ---------- Geometry (pure arrays; sim.js wraps them in Three.js) ---------- */

// Flat ribbon along an [east, north] polyline with mitred joins, in
// scene axes (x east, y up, z minus north). Two vertices per point,
// left then right of travel, one quad per segment (6 indices) wound
// so the face normal is +Y and FrontSide materials show it from
// above. setDrawRange(0, i * 6) shows the path up to sample i.
// Dashed-off segments become zero-area quads to keep that alignment.
export function ribbonArrays(pts, y, widthFn, colorFn, dashFn) {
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
      const v = i * 2;
      if (!dashFn || dashFn(i, dist)) idx.push(v, v + 1, v + 2, v + 1, v + 3, v + 2);
      else idx.push(v, v, v, v, v, v);
      dist += l1;
    }
  }
  return { pos, colors, idx };
}

// Partial segment from the last sample a to the playhead b, as four
// [east, north] corners (left a, right a, left b, right b), or null.
export const HEAD_INDEX = [0, 1, 2, 1, 3, 2];
export function headQuad(a, b, hw) {
  const de = b[0] - a[0]; const dn = b[1] - a[1];
  const len = Math.hypot(de, dn);
  if (!(len >= 1e-4)) return null;
  const le = (-dn / len) * hw; const ln = (de / len) * hw;
  return [[a[0] + le, a[1] + ln], [a[0] - le, a[1] - ln], [b[0] + le, b[1] + ln], [b[0] - le, b[1] - ln]];
}

// Most loop iterations any single piece of decorative geometry may use.
export const GEOMETRY_BUDGET = 20000;

// a, a + step, ... up to b. null for a bad step or over budget, so a
// malformed input can never become an unbounded loop.
export function steps(a, b, step, max = GEOMETRY_BUDGET) {
  if (!isNum(a) || !isNum(b) || !isNum(step) || step <= 0) return null;
  const n = Math.floor((b - a) / step + 1e-9) + 1;
  if (n <= 0) return [];
  if (n > max) return null;
  return Array.from({ length: n }, (_, i) => a + i * step);
}

// Tree positions every spacing metres along a mapped tree row, plus
// its last vertex. Bounded by GEOMETRY_BUDGET.
export function treeRowPoints(pts, spacing) {
  if (!isNum(spacing) || spacing <= 0 || !Array.isArray(pts) || pts.length < 2) return [];
  const out = [pts[0].slice()];
  let carry = 0;
  for (let i = 1; i < pts.length && out.length < GEOMETRY_BUDGET; i++) {
    const [e0, n0] = pts[i - 1]; const [e1, n1] = pts[i];
    const len = Math.hypot(e1 - e0, n1 - n0);
    let d = spacing - carry;
    for (; d <= len && out.length < GEOMETRY_BUDGET; d += spacing) out.push([e0 + ((e1 - e0) * d) / len, n0 + ((n1 - n0) * d) / len]);
    carry = len - (d - spacing);
  }
  const last = pts[pts.length - 1]; const prev = out[out.length - 1];
  if (Math.hypot(last[0] - prev[0], last[1] - prev[1]) > 1e-6) out.push(last.slice());
  return out;
}

// Screen placement for a scene label so no panel covers it. box: anchor
// x (centre) and y (bottom edge) with size w, h in pixels; obstacles and
// view are {left, top, right, bottom}. Returns the nearest anchor whose
// label lies inside view and clear of every obstacle (the anchor itself
// when already clear), or null when there is none.
export function placeLabel(box, obstacles, view, margin = 6) {
  const { w, h } = box;
  const clampX = (x) => Math.min(Math.max(x, view.left + w / 2 + margin), view.right - w / 2 - margin);
  const clampY = (y) => Math.min(Math.max(y, view.top + h + margin), view.bottom - margin);
  const hits = (x, y) => obstacles.filter((o) => x + w / 2 > o.left && x - w / 2 < o.right && y > o.top && y - h < o.bottom);
  const fits = (x, y) => w + 2 * margin <= view.right - view.left && h + 2 * margin <= view.bottom - view.top && hits(x, y).length === 0;
  const x0 = clampX(box.x); const y0 = clampY(box.y);
  if (fits(x0, y0)) return { x: x0, y: y0 };
  const cands = [];
  for (const o of obstacles) {
    cands.push([o.right + w / 2 + margin, y0], [o.left - w / 2 - margin, y0], [x0, o.bottom + h + margin], [x0, o.top - margin]);
  }
  let best = null; let bestD = Infinity;
  for (const [cx, cy] of cands) {
    const x = clampX(cx); const y = clampY(cy);
    if (!fits(x, y)) continue;
    const d = Math.hypot(x - box.x, y - box.y);
    if (d < bestD) { bestD = d; best = { x, y }; }
  }
  return best;
}

// Extent of a polygon along one axis, measured through its centre on
// the other axis (so corner towers do not widen a vault).
function crossSection(poly, alongEast, at) {
  let lo = Infinity; let hi = -Infinity;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const a = alongEast ? poly[j] : [poly[j][1], poly[j][0]];
    const b = alongEast ? poly[i] : [poly[i][1], poly[i][0]];
    if ((a[1] > at) === (b[1] > at)) continue;
    const x = a[0] + ((at - a[1]) * (b[0] - a[0])) / (b[1] - a[1]);
    lo = Math.min(lo, x); hi = Math.max(hi, x);
  }
  return lo < hi ? [lo, hi] : null;
}

// Segmental barrel vault (ASSUMED shape) over a footprint: axis 'east'
// or 'north' is the vault's long direction; it springs from the eave
// height and rises by rise at the ridge. Returns { pts: [[east, north,
// height]], tris: [[i, j, k]] } with the curved roof first and the two
// end walls after, or null when the input cannot make a vault.
export function barrelRoof(poly, eave, rise, axis, segs = 16) {
  if (!Array.isArray(poly) || poly.length < 3 || !isNum(eave) || !isNum(rise) || rise <= 0 || (axis !== 'east' && axis !== 'north')) return null;
  const es = poly.map((p) => p[0]); const ns = poly.map((p) => p[1]);
  const ce = (Math.min(...es) + Math.max(...es)) / 2; const cn = (Math.min(...ns) + Math.max(...ns)) / 2;
  const ex = crossSection(poly, true, cn); const nx = crossSection(poly, false, ce);
  if (!ex || !nx) return null;
  const [a0, a1] = axis === 'east' ? ex : nx; // along the vault
  const [s0, s1] = axis === 'east' ? nx : ex; // across the span
  const half = (s1 - s0) / 2; const mid = (s0 + s1) / 2;
  if (rise > half) return null;
  const R = (half * half + rise * rise) / (2 * rise);
  const P = (along, across, hgt) => (axis === 'east' ? [along, across, hgt] : [across, along, hgt]);
  const pts = []; const tris = [];
  const k = 2 * Math.max(1, Math.min(32, Math.ceil((segs | 0) / 2))); // even: a sample on the ridge
  for (let i = 0; i <= k; i++) {
    const c = s0 + ((s1 - s0) * i) / k;
    const hgt = i === 0 || i === k ? eave : eave + Math.sqrt(Math.max(0, R * R - (c - mid) ** 2)) - (R - rise);
    pts.push(P(a0, c, hgt), P(a1, c, hgt));
  }
  for (let i = 0; i < k; i++) { const b = i * 2; tris.push([b, b + 1, b + 3], [b, b + 3, b + 2]); }
  for (const [end, off] of [[a0, 0], [a1, 1]]) {
    const base = pts.length; pts.push(P(end, mid, eave));
    for (let i = 0; i < k; i++) tris.push(off ? [base, i * 2 + 1, i * 2 + 3] : [base, i * 2 + 2, i * 2]);
  }
  return { pts, tris };
}

// Row centre lines half a spacing before the course start, repeating
// every spacing, clipped to [lo, hi] without iterating from a far start.
export function rowCenters(start, spacing, lo, hi, max = GEOMETRY_BUDGET) {
  if (!isNum(start) || !isNum(spacing) || spacing <= 0 || !isNum(lo)) return null;
  const base = start - spacing / 2;
  const first = base + Math.ceil((lo - base) / spacing) * spacing;
  return steps(first, hi, spacing, max);
}

/* ---------- Recorded metrics, quoted honestly ---------- */

const count = (v) => Number.isInteger(v) && v >= 0;

// Wrong target among recorded TREATs: n_wrong_target / n_treat. The
// explicit counts avoid hiding an undefined rate when no target is treated.
export function wrongTarget(m) {
  const o = m && typeof m === 'object' ? m : {};
  const res = { n_wrong: count(o.n_wrong_target) ? o.n_wrong_target : null, n_treat: count(o.n_treat) ? o.n_treat : null, n_targets: count(o.n_targets) ? o.n_targets : null, fraction: null, text: 'unavailable' };
  if (res.n_wrong === null || res.n_treat === null || res.n_wrong > res.n_treat) return { ...res, n_wrong: null };
  if (res.n_treat === 0) return { ...res, text: 'n/a (0 TREAT)' };
  return { ...res, fraction: res.n_wrong / res.n_treat, text: `${res.n_wrong} of ${res.n_treat} TREAT` };
}

// The "95% error" radius is meant to contain the truth 95% of the time
// (nominal level, DESIGN). Recorded coverage says how often it did.
export const NOMINAL_COVERAGE = 0.95;
export function calibration(m) {
  const o = m && typeof m === 'object' ? m : {};
  const cov = o.coverage_95; const n = o.n_steps_scored;
  const nominalPct = `${NOMINAL_COVERAGE * 100}%`;
  if (!isNum(cov) || cov < 0 || cov > 1 || !count(n) || n === 0) return { available: false, nominalPct };
  return { available: true, coverage: cov, pct: `${+(cov * 100).toFixed(1)}%`, n, nominalPct, overconfident: cov < NOMINAL_COVERAGE };
}

/* ---------- Load and Retry ---------- */

const reasonText = (r) => (r && r.message ? r.message : String(r));

// Which assets a (re)load still has to fetch.
export function loadNeeds(st) {
  return { site: !st.site, replays: !st.replays };
}

// One load attempt. prev: { site, siteNote, replays, siteBuilt,
// courseBuilt, introStarted }. siteRes and repRes are
// Promise.allSettled entries, or null when that asset was not fetched.
// Returns the new data plus which scene parts to build exactly once.
export function resolveLoad(prev, siteRes, repRes) {
  let site = prev.site || null;
  let siteNote = prev.siteNote || '';
  let siteFailed = false;
  let newSite = false;
  if (!site && siteRes) {
    if (siteRes.status === 'fulfilled') {
      const v = validateSite(siteRes.value);
      if (v.ok) {
        site = v.site;
        newSite = true;
        siteNote = [v.dropped ? `${v.dropped} malformed map features skipped` : '', ...v.errors].filter(Boolean).join('. ');
      } else {
        siteNote = `Site geometry rejected: ${v.errors.join('; ')}`;
      }
    } else {
      siteFailed = true;
      siteNote = `Site geometry unavailable: ${reasonText(siteRes.reason)}`;
    }
  }
  let replays = prev.replays || null;
  let replayError = '';
  if (!replays) {
    if (repRes && repRes.status === 'fulfilled') {
      const v = validateReplays(repRes.value);
      if (!v.ok) replayError = `The replay file failed validation: ${v.errors.slice(0, 3).join('; ')}.`;
      else if (site && !sameOrigin(site.origin, v.data.origin)) replayError = 'The replay origin does not match the site origin, so positions would be misplaced. Not shown.';
      else replays = v.data;
    } else {
      replayError = repRes ? reasonText(repRes.reason) : 'No recorded replay loaded.';
    }
  }
  if (newSite && prev.replays && !sameOrigin(site.origin, prev.replays.origin)) {
    site = null;
    newSite = false;
    siteNote = 'Site geometry has a different origin than the replay, so it is not shown.';
  }
  const buildSite = newSite && !prev.siteBuilt;
  const buildCourse = !!replays && !prev.courseBuilt;
  return {
    site, siteNote, siteFailed, replays, replayError,
    buildSite, buildCourse,
    repose: !!prev.introStarted && (buildSite || buildCourse),
    retry: !replays || !site,
  };
}
// Historical aerial pixels projected onto OSM roofs; extent is local ENU metres.
export function aerialUV(east, north, extent) {
  if (!extent || ![east, north, extent.west, extent.east, extent.south, extent.north].every(Number.isFinite)) return null;
  const w = extent.east - extent.west; const h = extent.north - extent.south;
  if (w <= 0 || h <= 0 || east < extent.west || east > extent.east || north < extent.south || north > extent.north) return null;
  return [(east - extent.west) / w, (north - extent.south) / h];
}
