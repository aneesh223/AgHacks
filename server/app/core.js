// BiteCount core logic: pure functions and classes, no DOM, no Web Audio.
// This module runs in the browser AND in Node (see test.mjs), so the
// detector math and the decision math are unit tested, not eyeballed.
//
// Honesty rules baked in here:
// - The impulse detector counts activity only. It never names a species.
//   A feeding crunch is a broadband impulse with no harmonic signature
//   (Mankin 2000). Activity yes, species no.
// - Every rate is reported with a Poisson interval, never a bare point.
// - The decision card computes from measured rates plus user-entered
//   cost inputs, and always shows the formula.

// Feeding impulses live in this band (jar agent: 1.5 to 6 kHz).
export const FEEDING_BAND = { loHz: 1500, hiHz: 6000 };
// Wingbeat fundamentals live in this band (mosquitoes roughly 200-1000 Hz).
export const WINGBEAT_BAND = { loHz: 100, hiHz: 1000 };
// Spectrogram display range: the phone mic sweet spot.
export const DISPLAY_MAX_HZ = 8000;

// Sum of squared magnitudes in a frequency band, from AnalyserNode byte data.
// Byte values are 0-255; the absolute scale does not matter because the
// detector compares against a rolling median of the same measure.
export function bandEnergy(freqData, sampleRate, fftSize, loHz, hiHz) {
  const binHz = sampleRate / fftSize;
  const loBin = Math.max(0, Math.floor(loHz / binHz));
  const hiBin = Math.min(freqData.length - 1, Math.ceil(hiHz / binHz));
  let sum = 0;
  for (let i = loBin; i <= hiBin; i++) {
    const v = freqData[i];
    sum += v * v;
  }
  return sum;
}

// Dominant frequency in a band, with parabolic interpolation for sub-bin
// precision. Returns Hz, or null if the band is silent (peak below floor).
export function dominantFrequency(freqData, sampleRate, fftSize, loHz, hiHz, floor = 40) {
  const binHz = sampleRate / fftSize;
  const loBin = Math.max(1, Math.floor(loHz / binHz));
  const hiBin = Math.min(freqData.length - 2, Math.ceil(hiHz / binHz));
  let peakBin = -1;
  let peakVal = floor;
  for (let i = loBin; i <= hiBin; i++) {
    if (freqData[i] > peakVal) {
      peakVal = freqData[i];
      peakBin = i;
    }
  }
  if (peakBin < 0) return null;
  // Parabolic interpolation around the peak bin.
  const a = freqData[peakBin - 1];
  const b = freqData[peakBin];
  const c = freqData[peakBin + 1];
  const denom = a - 2 * b + c;
  const shift = denom !== 0 ? 0.5 * (a - c) / denom : 0;
  return (peakBin + shift) * binHz;
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

// Impulse detector: counts short broadband bursts (feeding crunches) in a
// stream of band-energy samples. An impulse is an energy sample that
// exceeds the rolling median baseline by a multiplier, with a refractory
// period so one crunch is never counted twice.
export class ImpulseDetector {
  constructor({ thresholdMult = 3.0, refractoryMs = 60, baselineWindow = 90, minEnergy = 0 } = {}) {
    this.thresholdMult = thresholdMult;
    this.refractoryMs = refractoryMs;
    this.baselineWindow = baselineWindow;
    this.minEnergy = minEnergy;
    this.history = [];
    this.lastImpulseMs = -Infinity;
    this.count = 0;
  }

  reset() {
    this.history = [];
    this.lastImpulseMs = -Infinity;
    this.count = 0;
  }

  // Push one band-energy sample with its timestamp (ms). Returns true
  // when this sample is counted as a new impulse.
  push(energy, nowMs) {
    // Warm up: need a baseline before judging anything.
    if (this.history.length < 10) {
      this.history.push(energy);
      return false;
    }
    const baseline = median(this.history);
    const threshold = Math.max(baseline * this.thresholdMult, this.minEnergy);
    const aboveThreshold = energy > threshold;
    const isImpulse =
      aboveThreshold && nowMs - this.lastImpulseMs >= this.refractoryMs;
    if (isImpulse) {
      this.count += 1;
      this.lastImpulseMs = nowMs;
    }
    // Keep anything above threshold out of the baseline, even spikes
    // blocked by the refractory window, so a busy jar does not raise
    // its own threshold and go blind.
    if (!aboveThreshold) {
      this.history.push(energy);
      if (this.history.length > this.baselineWindow) this.history.shift();
    }
    return isImpulse;
  }
}

// Impulses per minute from a count and an elapsed time.
export function ratePerMinute(count, elapsedMs) {
  const minutes = elapsedMs / 60000;
  if (minutes <= 0) return 0;
  return count / minutes;
}

// Poisson interval for a rate (normal approximation, fine for count > 5;
// below that the interval is wide, which is the honest answer for a
// short listen). Returns { rate, low, high } per minute.
export function rateInterval(count, elapsedMs) {
  const minutes = elapsedMs / 60000;
  if (minutes <= 0) return { rate: 0, low: 0, high: 0 };
  const rate = count / minutes;
  const se = Math.sqrt(count) / minutes;
  return {
    rate,
    low: Math.max(0, rate - 1.96 * se),
    high: rate + 1.96 * se,
  };
}

// Listening session metadata. The source is captured once at start and
// the end time is frozen once on Stop, so the summary and every save of a
// stopped session agree on source, duration, and rate. Anything other
// than live, demo, or file becomes "unknown", never a live measurement.
const SESSION_SOURCES = ["live", "demo", "file"];

export function newSession(source, nowMs) {
  return {
    source: SESSION_SOURCES.includes(source) ? source : "unknown",
    startedAt: nowMs, endedAt: null, impulses: 0, lastHz: null, samples: 0,
  };
}

export function freezeSession(session, nowMs) {
  if (session && session.endedAt === null) session.endedAt = nowMs;
  return session;
}

export function sessionElapsedMs(session, nowMs) {
  const end = session.endedAt === null ? nowMs : session.endedAt;
  return Math.max(0, end - session.startedAt);
}

export function sessionZoneRecord(session, nowMs) {
  const elapsed = sessionElapsedMs(session, nowMs);
  return {
    ratePerMin: ratePerMinute(session.impulses, elapsed),
    count: session.impulses,
    durationMs: Math.round(elapsed),
    source: session.source,
  };
}

// Map label per stored zone source. Only "live" is a live measurement.
export function zoneSourceLabel(source) {
  if (source === "demo") return "DEMO DATA";
  if (source === "file") return "RECORDED FILE";
  if (source === "live") return "LIVE MEASUREMENT";
  return "UNKNOWN SOURCE";
}

// Real (non-synthetic) measurements: live mic and recorded files only.
export function isMeasuredSource(source) {
  return source === "live" || source === "file";
}

// Activity level from a measured rate. Thresholds are defaults the team
// tunes against the jar agent's labeled data; they are shown in the UI
// and editable, never hidden.
export const DEFAULT_THRESHOLDS = { monitor: 5, treat: 15 };

export function activityLevel(ratePerMin, thresholds = DEFAULT_THRESHOLDS) {
  if (ratePerMin <= 0) return "clear";
  if (ratePerMin < thresholds.monitor) return "low";
  if (ratePerMin < thresholds.treat) return "monitor";
  return "high";
}

export const LEVEL_META = {
  clear: {
    label: "No impulses",
    action: "Recheck on the next round.",
    color: "#1f8a4c",
    advice: "No impulses detected in this recording. That is not proof the zone is pest free. Recheck on the next round.",
  },
  low: {
    label: "Low activity",
    action: "Recheck in 3 days.",
    color: "#b58900",
    advice: "A few impulses in this recording. Could be one insect or handling noise. Listen again to confirm.",
  },
  monitor: {
    label: "Monitor",
    action: "Inspect when possible. Recheck tomorrow.",
    color: "#d97706",
    advice: "Sustained impulse activity in this recording. Shorten the check interval and inspect when possible.",
  },
  high: {
    label: "High activity",
    action: "Inspect first and add as a candidate target. Localization authorization is required before any treatment.",
    color: "#c2410c",
    advice: "High impulse activity in this recording. Prioritize inspection and target generation. Audio counts activity only; localization authorization is required before any treatment.",
  },
};

// Savings from skipping zones that the calendar schedule would have sprayed.
// All inputs are user-entered assumptions, shown next to the result.
export function savingsEstimate({ zonesSkipped, acresPerZone, sprayCostPerAcre }) {
  const amount = zonesSkipped * acresPerZone * sprayCostPerAcre;
  return {
    amount,
    formula: `${zonesSkipped} zones x ${acresPerZone} acres x $${sprayCostPerAcre} per acre`,
  };
}

export function formatMoney(n) {
  return "$" + n.toFixed(0);
}

export function formatRate(rate) {
  return rate.toFixed(1) + "/min";
}

export function formatHz(hz) {
  if (hz === null || hz === undefined) return "no tone";
  return hz.toFixed(0) + " Hz";
}

// Backend status from the /api/health JSON (null when unreachable).
// API reachability is not model availability: /api/health answers even
// when the wingbeat sidecar is down and jar and forecast are stubs.
export function backendStatus(health) {
  if (!health || health.ok !== true) {
    return {
      apiReachable: false, wingbeatLive: false, degraded: true,
      text: "No backend detected. Running on the in-browser detector; model slots show STUB until the backend is up (see README).",
    };
  }
  const endpoints = Array.isArray(health.endpoints) ? health.endpoints : [];
  const wingbeatLive = !!health.wingbeatModel ||
    endpoints.some((e) => /^wingbeat \(model, live\)/.test(e));
  const text = wingbeatLive
    ? "API reachable. Wingbeat model connected via sidecar. Jar and forecast endpoints are stubs; activity counts come from the in-browser detector."
    : "API reachable, models degraded: wingbeat sidecar is down, so species ID returns a labeled STUB. Jar and forecast endpoints are stubs; activity counts come from the in-browser detector. Start the sidecar to enable species ID (see README).";
  return { apiReachable: true, wingbeatLive, degraded: !wingbeatLive, text };
}
