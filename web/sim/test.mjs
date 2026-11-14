// Node assert checks for web/sim/sim-core.js. Run: node web/sim/test.mjs
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import * as core from './sim-core.js';

const here = dirname(fileURLToPath(import.meta.url));
let passed = 0;
let failed = 0;
function test(name, fn) {
  try {
    fn();
  } catch (err) {
    failed += 1;
    console.log(`FAIL ${name}: ${err.message}`);
    return;
  }
  passed += 1;
  console.log('ok ' + name);
}

const ORIGIN = { lat: 40.1047599, lon: -88.2319514 }; // Armory, OSM way 138183432

test('aerial roof UV matches east/north bounds without mirroring or edge clamping', () => {
  const extent = { west: -20, east: 80, south: -30, north: 170 };
  assert.deepEqual(core.aerialUV(-20, -30, extent), [0, 0]);
  assert.deepEqual(core.aerialUV(80, 170, extent), [1, 1]);
  assert.deepEqual(core.aerialUV(30, 70, extent), [0.5, 0.5]);
  assert.equal(core.aerialUV(81, 70, extent), null);
  assert.equal(core.aerialUV(0, -31, extent), null);
  assert.equal(core.aerialUV(0, 0, { ...extent, east: -20 }), null);
});

function sample(t, e, extra = {}) {
  return {
    t,
    true: [e, 0],
    estimate: [e + 1, 0],
    naive: [e + 2, 0],
    err95_m: 1 + t,
    quarantined: [],
    decision: 'TREAT',
    reason: '95% error within tolerance',
    ...extra,
  };
}

function replays(overrides = {}) {
  return {
    label: 'SYNTHETIC',
    origin: { ...ORIGIN },
    tolerance_m: 5.0,
    provenance: { engine: 'python/pocketnav' },
    scenarios: [
      {
        id: 'healthy',
        title: 'Healthy',
        description: 'no fault',
        fault: { sensor: null, start_s: null, end_s: null },
        samples: [sample(0, 0), sample(0.5, 1), sample(2, 4)],
        targets: [{ id: 'T1', east: 1, north: 2 }],
        metrics: {},
      },
    ],
    ...overrides,
  };
}

// Irregular timestamps: 0, 0.5, 2.0
const irregular = [
  sample(0, 0),
  sample(0.5, 10, { decision: 'HOLD', quarantined: ['gps'], reason: 'GPS quarantined; wait for GPS recovery' }),
  sample(2.0, 40, { decision: 'STOP', reason: 'retries exhausted' }),
];

test('findSegment handles irregular timestamps', () => {
  assert.equal(core.findSegment(irregular, 0), 0);
  assert.equal(core.findSegment(irregular, 0.49), 0);
  assert.equal(core.findSegment(irregular, 0.5), 1);
  assert.equal(core.findSegment(irregular, 1.99), 1);
  assert.equal(core.findSegment(irregular, 2.0), 2);
});

test('positions interpolate on irregular spacing', () => {
  const s = core.sampleAt(irregular, 1.25);
  assert.ok(Math.abs(s.true[0] - 25) < 1e-9, 'halfway between 10 and 40');
  assert.ok(Math.abs(s.estimate[0] - 26) < 1e-9);
  assert.ok(Math.abs(s.naive[0] - 27) < 1e-9);
});

test('exact endpoint clamp', () => {
  const end = core.sampleAt(irregular, 2.0);
  assert.equal(end.index, 2);
  assert.deepEqual(end.true, [40, 0]);
  assert.equal(end.decision, 'STOP');
  const past = core.sampleAt(irregular, 99);
  assert.deepEqual(past.true, [40, 0]);
  assert.equal(past.t, 2.0);
  const before = core.sampleAt(irregular, -5);
  assert.deepEqual(before.true, [0, 0]);
  assert.equal(before.t, 0);
});

test('NaN time clamps to start, never propagates', () => {
  const s = core.sampleAt(irregular, NaN);
  assert.equal(s.t, 0);
  assert.ok(Number.isFinite(s.true[0]));
  assert.equal(core.clampTime(NaN, 0, 2), 0);
  assert.equal(core.clampTime(Infinity, 0, 2), 0);
});

test('empty samples return null', () => {
  assert.equal(core.sampleAt([], 1), null);
  assert.equal(core.sampleAt(null, 1), null);
});

test('categorical state is stepwise, never interpolated', () => {
  const a = core.sampleAt(irregular, 0.4999);
  assert.equal(a.decision, 'TREAT');
  assert.deepEqual(a.quarantined, []);
  assert.equal(a.err95_m, 1, 'readout holds recorded value');
  const b = core.sampleAt(irregular, 0.5);
  assert.equal(b.decision, 'HOLD');
  assert.deepEqual(b.quarantined, ['gps']);
  assert.equal(b.reason, 'GPS quarantined; wait for GPS recovery');
  const c = core.sampleAt(irregular, 1.9);
  assert.equal(c.decision, 'HOLD');
  assert.equal(c.err95_m, 1.5, 'err95 held from last recorded sample');
});

test('eval-only and naive readouts are stepwise too', () => {
  const tr = [sample(0, 0, { true_error_m: 1, naive_err95_m: 2 }), sample(1, 1, { true_error_m: 3, naive_err95_m: 4 })];
  const s = core.sampleAt(tr, 0.9);
  assert.equal(s.true_error_m, 1);
  assert.equal(s.naive_err95_m, 2);
  assert.equal(core.sampleAt(irregular, 0.2).true_error_m, null, 'absent field reads null');
});

test('target outcome revealed stepwise at decision time', () => {
  const g = { id: 'T03', east: 0, north: 0, decision: 'STOP', decision_t_s: 110 };
  assert.equal(core.targetStateAt(g, 109.99), 'pending');
  assert.equal(core.targetStateAt(g, 110), 'STOP');
  assert.equal(core.targetStateAt({ id: 'x', east: 0, north: 0 }, 500), 'pending');
});

test('returned quarantine list is a copy', () => {
  const b = core.sampleAt(irregular, 0.6);
  b.quarantined.push('x');
  assert.deepEqual(irregular[1].quarantined, ['gps']);
});

test('headings from displacement, fallback when stationary', () => {
  assert.ok(Math.abs(core.headingEN([0, 0], [1, 0]) - 0) < 1e-12);
  assert.ok(Math.abs(core.headingEN([0, 0], [0, 1]) - Math.PI / 2) < 1e-12);
  assert.equal(core.headingEN([0, 0], [0, 0]), null);
  const still = [sample(0, 0), sample(1, 0), sample(2, 5)];
  // stationary first segment looks ahead to the next moving segment
  assert.ok(Math.abs(core.headingAt(still, 'true', 0.5, 1.0) - 0) < 1e-12);
  const frozen = [sample(0, 3), sample(1, 3)];
  assert.equal(core.headingAt(frozen, 'true', 0.5, 1.25), 1.25);
});

test('wheel rotation follows signed displacement', () => {
  const r = 0.15;
  const fwd = core.wheelAngleDelta([0, 0], [0.3, 0], 0, r);
  assert.ok(Math.abs(fwd - 2) < 1e-9);
  const back = core.wheelAngleDelta([0.3, 0], [0, 0], 0, r);
  assert.ok(Math.abs(back + 2) < 1e-9);
  assert.equal(core.wheelAngleDelta([0, 0], [NaN, 0], 0, r), 0);
});

test('ENU to scene axes: x east, z minus north', () => {
  assert.deepEqual(core.enuToScene(3, 4, 2), { x: 3, y: 2, z: -4 });
});

test('lat/lon round trip around data origin', () => {
  const ll = core.enuToLatLon(100, -50, ORIGIN);
  const en = core.latLonToEnu(ll.lat, ll.lon, ORIGIN);
  assert.ok(Math.abs(en.east - 100) < 1e-6);
  assert.ok(Math.abs(en.north + 50) < 1e-6);
  assert.ok(ll.lat < ORIGIN.lat);
});

test('clock: play, end clamp, paused seek, scenario reset', () => {
  let c = core.createClock(0, 10);
  assert.equal(c.playing, false);
  c = core.setPlaying(c, true);
  c = core.stepClock(c, 2, 2);
  assert.equal(c.t, 4);
  c = core.stepClock(c, 100, 1);
  assert.equal(c.t, 10);
  assert.equal(c.playing, false, 'stops at end');
  assert.equal(c.ended, true);
  c = core.setPlaying(c, true);
  assert.equal(c.t, 0, 'play after end restarts');
  assert.equal(c.playing, true);
  c = core.setPlaying(c, false);
  c = core.seekClock(c, 7.5);
  assert.equal(c.t, 7.5);
  assert.equal(c.playing, false, 'paused seek stays paused');
  c = core.stepClock(c, 1, 1);
  assert.equal(c.t, 7.5, 'paused clock does not advance');
  c = core.seekClock(c, 50);
  assert.equal(c.t, 10);
  c = core.seekClock(c, NaN);
  assert.equal(c.t, 0);
  c = core.setPlaying(core.seekClock(c, 3), true);
  const r = core.resetClock(c, 5, 20);
  assert.equal(r.t, 5);
  assert.equal(r.start, 5);
  assert.equal(r.end, 20);
  assert.equal(r.playing, true, 'reset keeps transport intent');
  assert.equal(r.ended, false);
  assert.equal(core.stepClock(r, NaN, 1).t, 5, 'bad dt ignored');
});

test('fault phase and recovery text', () => {
  const f = { sensor: 'gps', start_s: 10, end_s: 20 };
  assert.equal(core.faultPhase(f, 5).phase, 'before');
  assert.equal(core.faultPhase(f, 10).phase, 'active');
  assert.equal(core.faultPhase(f, 25).phase, 'after');
  assert.equal(core.faultPhase({ sensor: null, start_s: null, end_s: null }, 5).phase, 'none');
  assert.equal(core.faultPhase(null, 5).phase, 'none');
});

test('recovery info from recorded quarantine', () => {
  const mk = (t, q) => sample(t, t, { quarantined: q });
  const sc = { fault: { sensor: 'gps', start_s: 2, end_s: 4 }, samples: [mk(0, ['vio']), mk(2, []), mk(3, ['gps']), mk(4, ['gps']), mk(5, []), mk(6, [])] };
  assert.deepEqual(core.recoveryInfo(sc), { sources: ['gps'], onset_s: 3, cleared_s: 5 });
  sc.samples[5].quarantined = ['gps'];
  assert.equal(core.recoveryInfo(sc).cleared_s, null, 'requarantine clears recovery');
  const none = { fault: null, samples: [mk(0, []), mk(1, [])] };
  assert.deepEqual(core.recoveryInfo(none), { sources: [], onset_s: null, cleared_s: null });
});

test('nice scale bar', () => {
  const s = core.niceScale(0.5, 120);
  assert.equal(s.meters, 50);
  assert.equal(s.px, 100);
  assert.equal(core.niceScale(NaN, 100), null);
});

test('decision runs merge stepwise state', () => {
  const runs = core.decisionRuns(irregular);
  assert.deepEqual(runs.map((r) => r.decision), ['TREAT', 'HOLD', 'STOP']);
  assert.equal(runs[1].start, 0.5);
  assert.equal(runs[1].end, 2.0);
});

test('validateReplays accepts a good document', () => {
  const r = core.validateReplays(replays());
  assert.equal(r.ok, true, r.errors.join('; '));
});

test('validateReplays rejects malformed data with readable errors', () => {
  const bad = [
    null,
    replays({ label: 'MEASURED' }),
    replays({ tolerance_m: 'five' }),
    replays({ origin: { lat: NaN, lon: 1 } }),
    replays({ scenarios: [] }),
  ];
  for (const doc of bad) {
    const r = core.validateReplays(doc);
    assert.equal(r.ok, false);
    assert.ok(r.errors.length > 0 && typeof r.errors[0] === 'string');
  }
  const d1 = replays();
  d1.scenarios[0].samples[1].t = 0; // not increasing
  assert.equal(core.validateReplays(d1).ok, false);
  const d2 = replays();
  d2.scenarios[0].samples[1].estimate = [1, 'x'];
  assert.equal(core.validateReplays(d2).ok, false);
  const d3 = replays();
  d3.scenarios[0].samples[1].decision = 'MAYBE';
  assert.equal(core.validateReplays(d3).ok, false);
  const d4 = replays();
  d4.scenarios[0].samples[1].err95_m = Infinity;
  assert.equal(core.validateReplays(d4).ok, false);
  const d5 = replays();
  d5.scenarios[0].samples = [sample(0, 0)];
  assert.equal(core.validateReplays(d5).ok, false, 'needs two samples');
  const d6 = replays();
  d6.scenarios[0].samples[0].true_error_m = 'x';
  assert.equal(core.validateReplays(d6).ok, false);
  const d7 = replays();
  d7.scenarios[0].targets[0].decision = 'TREAT';
  assert.equal(core.validateReplays(d7).ok, false, 'target decision needs decision_t_s');
});

test('trace audit flags TREAT while GPS quarantined', () => {
  const sc = replays().scenarios[0];
  assert.deepEqual(core.auditTrace(sc), []);
  sc.samples[1].quarantined = ['gps'];
  assert.equal(core.auditTrace(sc).length, 1);
  sc.targets[0] = { id: 'T9', east: 0, north: 0, decision: 'TREAT', decision_t_s: 1, quarantined: ['GPS'] };
  assert.deepEqual(core.auditTrace(sc).slice(-1), ['T9']);
});

test('origin mismatch between site and replay is reported', () => {
  assert.equal(core.sameOrigin(ORIGIN, { ...ORIGIN }), true);
  assert.equal(core.sameOrigin(ORIGIN, { lat: 40.11038, lon: -88.235456 }), false);
});

test('validateSite keeps valid features and counts dropped ones', () => {
  const site = {
    origin: { ...ORIGIN },
    buildings: [
      { id: 'b1', name: 'A', polygon: [[0, 0], [10, 0], [10, 10]], height_m: 8, height_source: 'ASSUMED' },
      { id: 'b2', name: 'B', polygon: [[0, 0], [1, NaN], [2, 2]], height_m: 8, height_source: 'ASSUMED' },
    ],
    roads: [{ name: 'S First', points: [[0, 0], [100, 0]], width_m: 8 }],
    landuse: [{ kind: 'farmland', polygon: [[0, 0], [5, 0], [5, 5]] }],
    imagery: null,
    landmarks: [{ name: 'Venue', east: 0, north: 0 }],
    trees: [{ id: 'node/1', east: 3, north: 4, source: 'OSM natural=tree' }, { id: 'node/2', east: 'x', north: 4 }],
    tree_rows: [{ id: 'way/3', points: [[0, 0], [20, 0]] }],
    provenance: {},
  };
  const r = core.validateSite(site);
  assert.equal(r.ok, true, r.errors.join('; '));
  assert.equal(r.site.buildings.length, 1);
  assert.deepEqual(r.site.trees.map((t) => t.id), ['node/1']);
  assert.equal(r.site.tree_rows.length, 1);
  assert.equal(r.dropped, 2);
  assert.deepEqual(core.validateSite({ origin: { ...ORIGIN } }).site.trees, [], 'trees are optional');
  assert.equal(core.validateSite({ origin: { lat: 'x', lon: 0 } }).ok, false);
});

test('treeRowPoints spaces trees along a mapped tree row', () => {
  assert.deepEqual(core.treeRowPoints([[0, 0], [20, 0], [20, 10]], 8), [[0, 0], [8, 0], [16, 0], [20, 4], [20, 10]]);
  assert.deepEqual(core.treeRowPoints([[0, 0], [1, 0]], 0), []);
});

test('placeLabel moves a label off the panels, never under one', () => {
  const view = { left: 0, top: 0, right: 1440, bottom: 1000 };
  const panel = { left: 16, top: 84, right: 344, bottom: 730 }; // left mission panel
  const legend = { left: 1156, top: 84, right: 1424, bottom: 280 };
  const free = core.placeLabel({ x: 700, y: 400, w: 200, h: 40 }, [panel, legend], view);
  assert.deepEqual(free, { x: 700, y: 400 }, 'a clear label stays put');
  // centred on the panel's right edge: it must end up entirely right of it
  const hit = core.placeLabel({ x: 340, y: 500, w: 300, h: 60 }, [panel, legend], view);
  assert.ok(hit && hit.x - 150 >= panel.right, JSON.stringify(hit));
  assert.equal(hit.y, 500, 'smallest move wins: sideways here');
  // off the left screen edge and under the panel
  const edge = core.placeLabel({ x: 20, y: 300, w: 300, h: 60 }, [panel], view);
  const clear = edge.x - 150 >= panel.right || edge.x + 150 <= panel.left || edge.y <= panel.top || edge.y - 60 >= panel.bottom;
  assert.ok(clear && edge.x - 150 >= view.left && edge.x + 150 <= view.right && edge.y - 60 >= view.top, JSON.stringify(edge));
  // nowhere to go: null, so the caller hides it rather than draw it covered
  const full = { left: 0, top: 0, right: 1440, bottom: 1000 };
  assert.equal(core.placeLabel({ x: 700, y: 400, w: 200, h: 40 }, [full], view), null);
});

test('barrelRoof vaults the main hall between its eaves', () => {
  // Hall 100 m east/west by 40 m north/south with notched corners.
  const hall = [[-50, -18], [-46, -18], [-46, -20], [46, -20], [46, -18], [50, -18], [50, 18], [46, 18], [46, 20], [-46, 20], [-46, 18], [-50, 18]];
  const r = core.barrelRoof(hall, 14, 9, 'east', 12);
  assert.ok(r);
  const hs = r.pts.map((p) => p[2]);
  assert.ok(Math.abs(Math.max(...hs) - 23) < 1e-6, 'ridge at eave plus rise');
  assert.ok(Math.abs(Math.min(...hs) - 14) < 1e-6, 'springs from the eave');
  for (const [e, n] of r.pts) {
    assert.ok(e >= -50 - 1e-9 && e <= 50 + 1e-9, 'within the central east/west section');
    assert.ok(n >= -20 - 1e-9 && n <= 20 + 1e-9, 'within the central north/south section');
  }
  const ridge = r.pts.filter((p) => Math.abs(p[2] - 23) < 1e-6);
  assert.ok(ridge.every((p) => Math.abs(p[1]) < 1e-6), 'ridge runs along the east axis');
  for (const t of r.tris) for (const i of t) assert.ok(i >= 0 && i < r.pts.length);
  assert.equal(core.barrelRoof(hall, 14, 0, 'east', 12), null, 'no rise, no vault');
  assert.equal(core.barrelRoof(hall, 14, 9, 'up', 12), null);
});

// Upward normal of triangle (a, b, c) given scene [x, y, z] points.
function normalY(P, a, b, c) {
  const v = (i) => [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]];
  const [A, B, C] = [v(a), v(b), v(c)];
  const u = [B[0] - A[0], B[1] - A[1], B[2] - A[2]];
  const w = [C[0] - A[0], C[1] - A[1], C[2] - A[2]];
  return u[2] * w[0] - u[0] * w[2];
}

test('ribbon and head quads face up (+Y) so FrontSide shows them', () => {
  // east, then north, then west, then a hairpin south: every turn direction
  const pts = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 9], [5, 9]];
  const r = core.ribbonArrays(pts, 0.2, () => 0.5, () => ({ r: 1, g: 1, b: 1 }), null);
  assert.equal(r.idx.length, (pts.length - 1) * 6);
  let tris = 0;
  for (let k = 0; k < r.idx.length; k += 3) {
    const [a, b, c] = r.idx.slice(k, k + 3);
    if (a === b && b === c) continue;
    assert.ok(normalY(r.pos, a, b, c) > 0, `triangle ${k / 3} faces down`);
    tris++;
  }
  assert.equal(tris, (pts.length - 1) * 2);
  const head = core.headQuad([0, 0], [0, 3], 0.25);
  const P = new Float32Array(head.flatMap(([e, n]) => [e, 0, -n]));
  for (let k = 0; k < 6; k += 3) assert.ok(normalY(P, ...core.HEAD_INDEX.slice(k, k + 3)) > 0, 'head quad faces down');
  assert.equal(core.headQuad([1, 1], [1, 1], 0.25), null, 'zero length head is null');
});

test('dashed ribbon keeps 6 indices per segment', () => {
  const pts = [[0, 0], [1, 0], [2, 0], [3, 0]];
  const r = core.ribbonArrays(pts, 0, () => 1, () => ({ r: 0, g: 0, b: 0 }), (i) => i % 2 === 0);
  assert.equal(r.idx.length, 18);
  assert.deepEqual(r.idx.slice(6, 12), [2, 2, 2, 2, 2, 2]);
});

test('wrong target uses the TREAT denominator, n/a with zero TREAT', () => {
  const w = core.wrongTarget({ n_targets: 13, n_treat: 9, n_wrong_target: 1, wrong_target_rate: 0.077 });
  assert.equal(w.n_treat, 9);
  assert.equal(w.n_targets, 13);
  assert.ok(Math.abs(w.fraction - 1 / 9) < 1e-12, 'denominator is n_treat, not n_targets');
  assert.equal(w.text, '1 of 9 TREAT');
  const z = core.wrongTarget({ n_targets: 13, n_treat: 0, n_wrong_target: 0 });
  assert.equal(z.fraction, null);
  assert.equal(z.text, 'n/a (0 TREAT)');
  assert.equal(core.wrongTarget({}).text, 'unavailable');
  assert.equal(core.wrongTarget({ n_treat: 2, n_wrong_target: 3 }).text, 'unavailable', 'more wrong than TREAT is invalid');
});

test('calibration summary flags overconfidence from recorded coverage only', () => {
  const c = core.calibration({ coverage_95: 0.279, n_steps_scored: 1472 });
  assert.equal(c.available, true);
  assert.equal(c.overconfident, true);
  assert.equal(c.pct, '27.9%');
  assert.equal(c.n, 1472);
  assert.equal(c.nominalPct, '95%');
  assert.equal(core.calibration({ coverage_95: 0.31, n_steps_scored: 10 }).pct, '31%');
  assert.equal(core.calibration({ coverage_95: 0.96, n_steps_scored: 10 }).overconfident, false);
  assert.equal(core.calibration({ coverage_95: 0.5 }).available, false, 'needs n scored steps');
  assert.equal(core.calibration({ coverage_95: 1.5, n_steps_scored: 3 }).available, false);
  assert.equal(core.calibration(null).available, false);
});

test('validateReplays rejects pathological course geometry', () => {
  const withCourse = (course) => replays({ provenance: { engine: 'x', course } });
  assert.equal(core.validateReplays(withCourse({ row_spacing_m: 5, start_east_north_m: [0, 0], rows: 4, length_m: 100 })).ok, true);
  for (const bad of [
    { row_spacing_m: 0 },
    { row_spacing_m: -5 },
    { row_spacing_m: 1e-9 },
    { row_spacing_m: Infinity },
    { row_spacing_m: '5' },
    { start_east_north_m: [0, NaN] },
    { start_east_north_m: [0] },
    { rows: 0 },
    { rows: 2.5 },
    { rows: 1e9 },
    { length_m: -1 },
  ]) {
    const r = core.validateReplays(withCourse(bad));
    assert.equal(r.ok, false, JSON.stringify(bad));
    assert.ok(r.errors.some((e) => /course/.test(e)), r.errors.join('; '));
  }
  const far = replays();
  far.scenarios[0].samples[1].true = [1e9, 0];
  assert.equal(core.validateReplays(far).ok, false, 'positions beyond the local tangent plane are rejected');
});

test('bounded steps: no unbounded loops from tiny or bad spacing', () => {
  assert.deepEqual(core.steps(0, 10, 5), [0, 5, 10]);
  assert.deepEqual(core.steps(10, 0, 5), []);
  assert.equal(core.steps(0, 10, 0), null);
  assert.equal(core.steps(0, 10, -1), null);
  assert.equal(core.steps(0, 10, NaN), null);
  assert.equal(core.steps(0, 1e6, 1e-6), null, 'over budget is null, not a hang');
  assert.equal(core.steps(0, 100, 1, 50), null);
  // rows phase-locked to the course start, first row at or after lo
  assert.deepEqual(core.rowCenters(-300, 5, -305, -290), [-302.5, -297.5, -292.5]);
  assert.deepEqual(core.rowCenters(-1e12, 5, 0, 10), [2.5, 7.5], 'far start does not iterate from it');
  assert.equal(core.rowCenters(0, 0, 0, 10), null);
});

test('load recovery: replay 404 then Retry builds the course once', () => {
  const site = { origin: { ...ORIGIN }, buildings: [], roads: [], landuse: [], landmarks: [] };
  const ok = (value) => ({ status: 'fulfilled', value });
  const fail = (msg) => ({ status: 'rejected', reason: new Error(msg) });
  const built = { site: 0, course: 0 };
  let st = { site: null, siteNote: '', replays: null, siteBuilt: false, courseBuilt: false, introStarted: false };
  const apply = (r) => {
    if (r.buildSite) { built.site++; st.siteBuilt = true; }
    if (r.buildCourse) { built.course++; st.courseBuilt = true; }
    st = { ...st, site: r.site, siteNote: r.siteNote, replays: r.replays, introStarted: true };
  };
  let r = core.resolveLoad(st, ok(site), fail('assets/replays.json returned HTTP 404.'));
  assert.equal(r.replays, null);
  assert.match(r.replayError, /404/);
  assert.equal(r.retry, true);
  assert.equal(r.buildSite, true);
  assert.equal(r.buildCourse, false);
  apply(r);
  assert.deepEqual(core.loadNeeds(st), { site: false, replays: true }, 'retry refetches only the replay');
  r = core.resolveLoad(st, null, ok(replays()));
  assert.ok(r.replays);
  assert.equal(r.retry, false);
  assert.equal(r.buildSite, false);
  assert.equal(r.buildCourse, true);
  assert.equal(r.repose, true, 'camera re-aims at the late course');
  apply(r);
  r = core.resolveLoad(st, null, null);
  assert.equal(r.buildCourse, false);
  assert.equal(r.buildSite, false);
  assert.deepEqual(built, { site: 1, course: 1 }, 'no duplicate meshes');
});

test('load recovery: site failure then Retry builds the site once', () => {
  const site = { origin: { ...ORIGIN }, buildings: [], roads: [], landuse: [], landmarks: [] };
  const ok = (value) => ({ status: 'fulfilled', value });
  let st = { site: null, siteNote: '', replays: null, siteBuilt: false, courseBuilt: false, introStarted: false };
  let r = core.resolveLoad(st, { status: 'rejected', reason: new Error('assets/site.json returned HTTP 500.') }, ok(replays()));
  assert.equal(r.site, null);
  assert.equal(r.siteFailed, true);
  assert.equal(r.retry, true, 'a failed site offers Retry even though the replay loaded');
  assert.equal(r.buildSite, false);
  assert.equal(r.buildCourse, true);
  st = { ...st, site: r.site, siteNote: r.siteNote, replays: r.replays, courseBuilt: true, introStarted: true };
  assert.deepEqual(core.loadNeeds(st), { site: true, replays: false });
  r = core.resolveLoad(st, ok(site), null);
  assert.ok(r.site);
  assert.equal(r.siteNote, '');
  assert.equal(r.buildSite, true);
  assert.equal(r.buildCourse, false);
  assert.equal(r.repose, true);
  assert.equal(r.retry, false);
  // a late site with another origin is refused, not misplaced
  const other = { ...site, origin: { lat: 40.11038, lon: -88.235456 } };
  r = core.resolveLoad({ ...st }, ok(other), null);
  assert.equal(r.site, null);
  assert.equal(r.buildSite, false);
  assert.match(r.siteNote, /origin/);
  assert.equal(r.retry, true, 'a rejected geographic reference remains recoverable');
});

// Loaded trace checks run against the data author's real output when present.
const replayPath = join(here, 'assets', 'replays.json');
if (existsSync(replayPath)) {
  test('actual assets/replays.json validates and never TREATs on GPS quarantine', () => {
    const doc = JSON.parse(readFileSync(replayPath, 'utf8'));
    const r = core.validateReplays(doc);
    assert.equal(r.ok, true, r.errors.join('; '));
    const ids = doc.scenarios.map((s) => s.id).sort();
    assert.deepEqual(ids, ['combined', 'gps_denial', 'healthy', 'imu_drift', 'wheel_slip']);
    for (const sc of doc.scenarios) {
      assert.deepEqual(core.auditTrace(sc), [], sc.id);
      // stepwise readout equals the recorded sample at every recorded time
      for (const s of sc.samples) {
        const got = core.sampleAt(sc.samples, s.t);
        assert.equal(got.decision, s.decision);
      }
      // every scenario carries the coverage and TREAT counts the UI quotes
      const q = sc.metrics.quarantine;
      assert.equal(core.calibration(q).available, true, sc.id);
      assert.notEqual(core.wrongTarget(q).text, 'unavailable', sc.id);
    }
    const byId = Object.fromEntries(doc.scenarios.map((s) => [s.id, s.metrics.quarantine]));
    assert.equal(core.calibration(byId.healthy).pct, '30.8%');
    assert.equal(core.calibration(byId.gps_denial).overconfident, true);
    assert.equal(core.wrongTarget(byId.gps_denial).text, '0 of 9 TREAT');
    assert.equal(core.wrongTarget(byId.imu_drift).text, '1 of 13 TREAT');
    const sitePath = join(here, 'assets', 'site.json');
    if (existsSync(sitePath)) {
      const site = JSON.parse(readFileSync(sitePath, 'utf8'));
      const sr = core.validateSite(site);
      assert.equal(sr.ok, true, sr.errors.join('; '));
      assert.equal(core.sameOrigin(site.origin, doc.origin), true, 'site and replay origins match');
    }
  });
} else {
  console.log('skip actual replay check: web/sim/assets/replays.json not present yet');
}

console.log(`${passed} checks passed, ${failed} failed`);
if (failed) process.exit(1);
