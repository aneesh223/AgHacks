// App regression check for session provenance and stopped duration.
// Run: node test_session.mjs   (no browser, no audio hardware)
// Drives the real app.js button handlers against a minimal DOM and Web
// Audio stub with a controlled clock. Exits non-zero on any failure.

let passed = 0;
let failed = 0;
function check(name, cond, extra = "") {
  if (cond) { passed += 1; console.log("PASS  " + name); }
  else { failed += 1; console.log("FAIL  " + name + (extra ? "  " + extra : "")); }
}

// ---------- controlled clock ----------
let now = 1000;
Object.defineProperty(globalThis, "performance", { value: { now: () => now }, configurable: true, writable: true });

// ---------- minimal DOM ----------
function makeEl(tag = "div") {
  const classes = new Set();
  return {
    tag, textContent: "", value: "", disabled: false,
    set innerHTML(v) { if (v === "") this.children = []; },
    get innerHTML() { return ""; },
    style: {}, children: [], width: 320, height: 180, clientWidth: 320, clientHeight: 180,
    set className(v) { classes.clear(); String(v).split(/\s+/).filter(Boolean).forEach((c) => classes.add(c)); },
    get className() { return [...classes].join(" "); },
    classList: {
      add: (c) => classes.add(c), remove: (c) => classes.delete(c),
      toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)),
      contains: (c) => classes.has(c),
    },
    appendChild(c) { this.children.push(c); return c; },
    append(...cs) { this.children.push(...cs); },
    click() { if (this.onclick) this.onclick(); },
    getContext: () => new Proxy({}, { get: () => () => {}, set: () => true }),
  };
}
const els = new Map();
let domReady = null;
globalThis.document = {
  getElementById(id) { if (!els.has(id)) els.set(id, makeEl()); return els.get(id); },
  createElement: (tag) => makeEl(tag),
  addEventListener(ev, fn) { if (ev === "DOMContentLoaded") domReady = fn; },
};
const $ = (id) => document.getElementById(id);

// ---------- minimal Web Audio ----------
function node() {
  return {
    connect() {}, disconnect() {}, start() {}, stop() {},
    frequency: { value: 0 }, gain: { value: 0 }, Q: { value: 0 }, type: "",
    fftSize: 2048, frequencyBinCount: 1024, getByteFrequencyData() {},
  };
}
class FakeAudioContext {
  constructor() { this.sampleRate = 48000; this.state = "running"; this.destination = node(); }
  async resume() {}
  createAnalyser() { return node(); }
  createGain() { return node(); }
  createOscillator() { return node(); }
  createBiquadFilter() { return node(); }
  createBufferSource() { return node(); }
  createMediaStreamSource() { return node(); }
  createMediaStreamDestination() { return { stream: {} }; }
  createBuffer(ch, len) { return { getChannelData: () => new Float32Array(len) }; }
  async decodeAudioData() { return { duration: 30 }; }
}

// ---------- browser globals ----------
const store = new Map();
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
};
// A legacy entry with an unknown source, written before the app loads.
store.set("bitecount-zones-v1", JSON.stringify({
  B4: { ratePerMin: 2, count: 2, durationMs: 60000, ts: 1, source: "mystery" },
}));
globalThis.window = {
  AudioContext: FakeAudioContext, devicePixelRatio: 1,
  addEventListener() {}, scrollTo() {},
};
globalThis.requestAnimationFrame = () => 1;
globalThis.cancelAnimationFrame = () => {};
// /api/wingbeat answers with wingbeatReply when set; everything else is down.
let wingbeatReply = null;
globalThis.fetch = async (path) => (path === "/api/wingbeat" && wingbeatReply
  ? { ok: true, json: async () => wingbeatReply } : { ok: false });
// MediaRecorder stub: stop fires on start, so a clip "records" instantly.
globalThis.MediaRecorder = class {
  static isTypeSupported() { return false; }
  start() { queueMicrotask(() => this.onstop()); }
  stop() {}
};
const realSetTimeout = setTimeout;
globalThis.setTimeout = () => 0; // toasts only; keep the run deterministic
Object.defineProperty(globalThis, "navigator", {
  value: { mediaDevices: { getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) } },
  configurable: true, writable: true,
});

await import("./app.js");
domReady();

const zonesSaved = () => JSON.parse(store.get("bitecount-zones-v1") || "{}");
function zoneLabel(id) {
  const cell = $("zone-grid").children.find((c) => c.children[0].textContent.startsWith(id + " "));
  return cell ? cell.children[3].textContent : null;
}
async function settle() { for (let i = 0; i < 5; i++) await Promise.resolve(); }

// ---------- legacy unknown source is not promoted ----------
check("unknown stored source is not labeled LIVE MEASUREMENT", zoneLabel("B4") !== "LIVE MEASUREMENT", `label=${zoneLabel("B4")}`);
check("unknown stored source is not counted as a real measurement",
  /^0 zones with real measurements/.test($("map-note").textContent), $("map-note").textContent);

// ---------- demo wingbeat: start, stop, wait, save to A3 ----------
$("demo-select").value = "wingbeat";
now = 1000;
await $("btn-demo-start").onclick();
now = 6000;
$("btn-stop").onclick();
check("demo summary says simulated audio", /simulated audio/i.test($("sum-source").textContent), $("sum-source").textContent);
check("demo summary duration is 5 s", $("sum-time").textContent === "5 seconds", $("sum-time").textContent);
now = 60000; // wait after Stop
$("zone-select").value = "A3";
$("btn-save-zone").onclick();
let a3 = zonesSaved().A3 || {};
check("saved demo session keeps source demo", a3.source === "demo", `source=${a3.source}`);
check("saved demo duration equals stopped duration (5000 ms)", a3.durationMs === 5000, `durationMs=${a3.durationMs}`);
check("map labels the demo session DEMO, not LIVE", /DEMO|SYNTHETIC/.test(zoneLabel("A3") || "") && zoneLabel("A3") !== "LIVE MEASUREMENT", `label=${zoneLabel("A3")}`);
check("demo session not counted as a real measurement",
  /^0 zones with real measurements/.test($("map-note").textContent), $("map-note").textContent);
$("zone-grid").children.find((c) => c.children[0].textContent.startsWith("A3 ")).onclick();
check("detail source is demo, not live", /Source: .*(DEMO|demo)/.test($("detail-body").textContent) && !/Source: live/i.test($("detail-body").textContent), $("detail-body").textContent);
const a3Rate = a3.ratePerMin;
now = 120000; // wait again, save again
$("btn-save-zone").onclick();
a3 = zonesSaved().A3 || {};
check("repeat save keeps duration", a3.durationMs === 5000, `durationMs=${a3.durationMs}`);
check("repeat save keeps rate", a3.ratePerMin === a3Rate, `rate=${a3.ratePerMin} vs ${a3Rate}`);
check("repeat save keeps source demo", a3.source === "demo", `source=${a3.source}`);

// ---------- recorded file session ----------
now = 200000;
await $("file-input").onchange({ target: { files: [{ arrayBuffer: async () => new ArrayBuffer(8) }] } });
await settle();
check("starting a new session does not relabel A3", (zonesSaved().A3 || {}).source === "demo" && zoneLabel("A3") !== "LIVE MEASUREMENT");
now = 210000;
$("btn-stop").onclick();
check("file summary says uploaded recording", /uploaded recording/i.test($("sum-source").textContent), $("sum-source").textContent);
now = 260000;
$("zone-select").value = "A4";
$("btn-save-zone").onclick();
const a4 = zonesSaved().A4 || {};
check("saved file session keeps source file", a4.source === "file", `source=${a4.source}`);
check("saved file duration is 10000 ms", a4.durationMs === 10000, `durationMs=${a4.durationMs}`);
check("map labels the file session RECORDED FILE", zoneLabel("A4") === "RECORDED FILE", `label=${zoneLabel("A4")}`);

// ---------- live mic session ----------
now = 300000;
await $("btn-start").onclick();
now = 303000;
$("btn-stop").onclick();
check("live summary says live microphone", /live microphone/i.test($("sum-source").textContent), $("sum-source").textContent);
now = 400000;
$("zone-select").value = "B1";
$("btn-save-zone").onclick();
const b1 = zonesSaved().B1 || {};
check("saved live session keeps source live", b1.source === "live", `source=${b1.source}`);
check("saved live duration is 3000 ms", b1.durationMs === 3000, `durationMs=${b1.durationMs}`);
check("map labels the live session LIVE MEASUREMENT", zoneLabel("B1") === "LIVE MEASUREMENT", `label=${zoneLabel("B1")}`);
check("real count is file plus live only (2)",
  /^2 zones with real measurements/.test($("map-note").textContent), $("map-note").textContent);
check("earlier demo and legacy records unchanged",
  zonesSaved().A3.source === "demo" && zonesSaved().B4.source === "mystery");

// ---------- wingbeat card: experimental scope, model score, no ID claim ----------
async function identify(reply) {
  wingbeatReply = reply;
  await $("btn-wingbeat").onclick();
  await settle();
  return ["wb-heading", "wb-species", "wb-conf", "wb-caveat"].map((id) => $(id).textContent);
}
const CAVEAT = /not a calibrated probability.*validated crop-pest ID.*Non-insect background can receive a label.*confirm with recordings/i;
const cases = [
  ["named model result", { source: "model", species: "ae aegypti", speciesCommon: "yellow fever mosquito",
    confidence: 0.8765, dominantFrequencyHz: 480, modelVersion: "wingbeat-v1-ensemble", message: null }],
  ["model uncertain (null species)", { source: "model", species: null, speciesCommon: null,
    confidence: 0.42, dominantFrequencyHz: 480, modelVersion: "wingbeat-v1-ensemble", message: null }],
  ["stub, sidecar down", null],
];
for (const [name, reply] of cases) {
  const [heading, species, conf, caveat] = await identify(reply);
  const card = [heading, species, conf, caveat].join(" | ");
  check(`${name}: heading says experimental mosquito model`, /experimental/i.test(heading) && /mosquito/i.test(heading), heading);
  check(`${name}: persistent caveat shown`, CAVEAT.test(caveat), caveat);
  check(`${name}: card never says Confidence`, !/confidence/i.test(card), card);
  check(`${name}: card gives no treat or spray advice`, !/treat|spray/i.test(card), card);
}
{
  const [, species, conf] = await identify(cases[0][1]);
  check("named result is shown as a hypothesis", /hypothesis/i.test(species) && /ae aegypti/.test(species), species);
  check("named result score is labeled Model score, not calibrated", /^Model score 88%/.test(conf) && /not a calibrated probability/i.test(conf), conf);
  const [, unsure, unsureConf] = await identify(cases[1][1]);
  check("null species from model still says uncertain", /uncertain/i.test(unsure) && unsureConf === "", unsure);
  const [, stub] = await identify(null);
  check("stub still says awaiting model", /awaiting wingbeat model/i.test(stub), stub);
}

globalThis.setTimeout = realSetTimeout;
console.log(`\n${passed} passed, ${failed} failed.`);
if (failed > 0) process.exit(1);
