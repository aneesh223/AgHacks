// Node unit tests for core.js. Run: node test.mjs
// No DOM, no audio hardware needed. Exits non-zero on any failure.

import {
  bandEnergy, dominantFrequency, ImpulseDetector,
  ratePerMinute, rateInterval, activityLevel, LEVEL_META,
  savingsEstimate, formatMoney, backendStatus,
  newSession, freezeSession, sessionElapsedMs, sessionZoneRecord,
  zoneSourceLabel, isMeasuredSource,
} from "./core.js";

let passed = 0;
let failed = 0;

function check(name, cond, extra = "") {
  if (cond) {
    passed += 1;
    console.log("PASS  " + name);
  } else {
    failed += 1;
    console.log("FAIL  " + name + (extra ? "  " + extra : ""));
  }
}

function approx(a, b, tol = 1e-6) {
  return Math.abs(a - b) <= tol;
}

// --- bandEnergy: only bins inside the band count ---
{
  const data = new Uint8Array(1025).fill(10);
  data[100] = 100; // 100 * 48000/2048 = 2343 Hz, inside 1500-6000
  data[900] = 100; // 21093 Hz, outside the band
  const e = bandEnergy(data, 48000, 2048, 1500, 6000);
  // 193 bins in band at 10^2, plus the 100^2 bin, minus its 10^2 base
  const expected = 193 * 100 + (10000 - 100);
  check("bandEnergy counts only in-band bins", e === expected, `got ${e}, want ${expected}`);
}

// --- dominantFrequency: finds the peak, interpolates ---
{
  const data = new Uint8Array(1025).fill(20);
  // Peak near 480 Hz: bin = 480 / (48000/2048) = 20.48
  data[20] = 200;
  data[21] = 150;
  data[19] = 120;
  const hz = dominantFrequency(data, 48000, 2048, 100, 1000);
  check("dominantFrequency finds ~480 Hz tone", hz !== null && hz > 460 && hz < 500, `got ${hz}`);
  const silent = new Uint8Array(1025).fill(10);
  check("dominantFrequency returns null on silence",
    dominantFrequency(silent, 48000, 2048, 100, 1000) === null);
}

// --- ImpulseDetector: counts spikes, respects refractory, ignores baseline ---
{
  const det = new ImpulseDetector({ thresholdMult: 3, refractoryMs: 60 });
  let t = 0;
  // 30 warm-up frames at baseline 300000.
  for (let i = 0; i < 30; i++) { det.push(300000, t); t += 16; }
  // One spike.
  check("detector counts a 10x spike", det.push(3000000, t) === true);
  t += 16;
  // A second spike 16 ms later is inside the 60 ms refractory window.
  check("detector respects refractory period", det.push(3000000, t) === false);
  t += 100;
  // After the refractory window, a spike counts again.
  check("detector counts after refractory", det.push(3000000, t) === true);
  check("detector count is 2", det.count === 2, `got ${det.count}`);
  // Baseline wobble does not trigger.
  check("detector ignores 1.5x wobble", det.push(450000, t + 100) === false);
  // A busy jar does not raise its own baseline into blindness: after
  // many impulses, a fresh spike still counts.
  for (let i = 0; i < 20; i++) {
    t += 100;
    det.push(3000000, t);
  }
  t += 100;
  check("detector still sensitive after 20 impulses", det.push(3000000, t) === true);
}

// --- rate math ---
{
  check("ratePerMinute 30 in 60 s = 30/min", ratePerMinute(30, 60000) === 30);
  check("ratePerMinute 0 count = 0", ratePerMinute(0, 60000) === 0);
  check("ratePerMinute 0 time = 0", ratePerMinute(5, 0) === 0);
  const iv = rateInterval(25, 60000);
  check("rateInterval centers on the rate", approx(iv.rate, 25));
  check("rateInterval low below rate", iv.low < 25 && iv.low > 0, `low=${iv.low}`);
  check("rateInterval high above rate", iv.high > 25, `high=${iv.high}`);
  const iv0 = rateInterval(0, 60000);
  check("rateInterval zero count gives zero rate", iv0.rate === 0 && iv0.low === 0);
}

// --- activity levels and thresholds ---
{
  check("0/min is clear", activityLevel(0) === "clear");
  check("3/min is low", activityLevel(3) === "low");
  check("8/min is monitor", activityLevel(8) === "monitor");
  check("20/min is high", activityLevel(20) === "high");
  check("custom thresholds respected",
    activityLevel(8, { monitor: 10, treat: 20 }) === "low");
  for (const level of ["clear", "low", "monitor", "high"]) {
    check(`LEVEL_META has ${level}`, !!LEVEL_META[level] && !!LEVEL_META[level].action);
  }
  // Audio counts activity only: it never authorizes application.
  const hi = LEVEL_META.high;
  const hiText = `${hi.label} ${hi.action} ${hi.advice}`;
  check("high level recommends inspection", /inspect/i.test(hi.action), hi.action);
  check("high level says localization authorization is required",
    /localization authorization/i.test(hi.action) && /localization authorization/i.test(hi.advice), hiText);
  check("high level label is not Treat", !/treat/i.test(hi.label), hi.label);
  for (const level of ["clear", "low", "monitor", "high"]) {
    const m = LEVEL_META[level];
    const text = `${m.label} ${m.action} ${m.advice}`;
    check(`${level} gives no spray or treat directive`,
      !/spot treat|treat this zone|skip spray|before spraying|do not spray/i.test(text), text);
  }
}

// --- app UI copy: no treatment directive or realized-savings claim ---
{
  const { readFileSync } = await import("node:fs");
  const appSrc = readFileSync(new URL("./app.js", import.meta.url), "utf8");
  const html = readFileSync(new URL("./index.html", import.meta.url), "utf8");
  check("Decide headline does not say Treat N zones", !/`Treat \$\{/.test(appSrc));
  check("Decide headline does not say no zone needs treatment", !/needs treatment/i.test(appSrc));
  check("savings text is labeled ASSUMED, not realized", !/saves \$\{/.test(appSrc) && /ASSUMED/.test(appSrc));
  check("threshold control says high-activity threshold",
    /for="input-threshold-treat">High-activity threshold/.test(html));
  check("footer no longer says wingbeat tones identify species", !/wingbeat tones identify species/i.test(html));
  check("footer states experimental mosquito model score scope",
    /experimental mosquito model hypothesis/i.test(html) && /not a calibrated probability/i.test(html) &&
    /validated crop-pest ID/i.test(html) && /non-insect background can receive a label/i.test(html));
  check("wingbeat card has an experimental heading element", /id="wb-heading"/.test(html));
  check("app never renders a Confidence N% line", !/`Confidence \$\{/.test(appSrc));
}

// --- savings math, with formula ---
{
  const s = savingsEstimate({ zonesSkipped: 3, acresPerZone: 2, sprayCostPerAcre: 25 });
  check("savings 3 zones x 2 acres x $25 = $150", s.amount === 150, `got ${s.amount}`);
  check("savings formula is shown", s.formula === "3 zones x 2 acres x $25 per acre");
  check("formatMoney rounds", formatMoney(150.4) === "$150");
}

// --- backend status: API reachability is not model availability ---
{
  const down = backendStatus(null);
  check("status: no health means API unreachable", down.apiReachable === false && down.wingbeatLive === false);
  const stubs = backendStatus({ ok: true,
    endpoints: ["wingbeat (stub, sidecar down)", "jar (stub)", "forecast (stub)"], wingbeatModel: null });
  check("status: stub health is reachable but degraded",
    stubs.apiReachable === true && stubs.wingbeatLive === false && stubs.degraded === true);
  check("status: stub health never says live", !/live/i.test(stubs.text), stubs.text);
  check("status: stub health gives a degraded hint", /sidecar/i.test(stubs.text), stubs.text);
  const live = backendStatus({ ok: true,
    endpoints: ["wingbeat (model, live)", "jar (stub)", "forecast (stub)"], wingbeatModel: "wingbeat-v1-ensemble" });
  check("status: live sidecar reports wingbeat live", live.wingbeatLive === true && live.degraded === false);
  check("status: jar and forecast still named as stubs when wingbeat is live",
    /jar and forecast[^.]*stub/i.test(live.text), live.text);
}

// --- session metadata: source captured at start, elapsed frozen on Stop ---
{
  const demo = newSession("demo", 1000);
  check("session captures its source at start", demo.source === "demo");
  check("running session elapsed follows the clock", sessionElapsedMs(demo, 4000) === 3000);
  freezeSession(demo, 6000);
  freezeSession(demo, 9000); // a second Stop must not move the end time
  check("freeze is idempotent", demo.endedAt === 6000, `endedAt=${demo.endedAt}`);
  check("stopped elapsed is fixed after waiting", sessionElapsedMs(demo, 60000) === 5000);
  demo.impulses = 2;
  const r1 = sessionZoneRecord(demo, 60000);
  const r2 = sessionZoneRecord(demo, 120000);
  check("stopped record keeps source demo", r1.source === "demo");
  check("stopped record duration and rate stable across saves",
    r1.durationMs === 5000 && r2.durationMs === 5000 && r1.ratePerMin === r2.ratePerMin && r1.ratePerMin === 24,
    JSON.stringify([r1, r2]));
  check("file session keeps file source", sessionZoneRecord(freezeSession(newSession("file", 0), 1000), 5000).source === "file");
  check("live session keeps live source", sessionZoneRecord(freezeSession(newSession("live", 0), 1000), 5000).source === "live");
  for (const bad of ["idle", undefined, "mystery"]) {
    check(`source ${bad} never becomes live`, newSession(bad, 0).source === "unknown");
  }
  check("label demo is DEMO DATA", zoneSourceLabel("demo") === "DEMO DATA");
  check("label file is RECORDED FILE", zoneSourceLabel("file") === "RECORDED FILE");
  check("label live is LIVE MEASUREMENT", zoneSourceLabel("live") === "LIVE MEASUREMENT");
  check("label unknown is not LIVE MEASUREMENT", zoneSourceLabel("mystery") === "UNKNOWN SOURCE");
  check("measured sources are live and file only",
    isMeasuredSource("live") && isMeasuredSource("file") && !isMeasuredSource("demo") &&
    !isMeasuredSource("unknown") && !isMeasuredSource(undefined));
}

// --- app wiring: save and summary read frozen session metadata ---
{
  const { readFileSync } = await import("node:fs");
  const appSrc = readFileSync(new URL("./app.js", import.meta.url), "utf8");
  const save = appSrc.slice(appSrc.indexOf("function saveSessionToZone"), appSrc.indexOf("// ---------------- recording"));
  check("save does not read transient state.source", !/state\.source/.test(save));
  check("save does not recompute elapsed from performance.now", !/performance\.now\(\)\s*-/.test(save));
}

console.log(`\n${passed} passed, ${failed} failed.`);
if (failed > 0) process.exit(1);
