// BiteCount model client.
//
// Every function tries a same-origin HTTP endpoint first. If no backend
// is running (plain static server) or the endpoint 404s, it falls back
// to an in-browser stub that is ALWAYS labeled source: "stub" and never
// invents a species or a number. The UI renders stub results with a
// visible SIMULATED badge. See MODEL-INTEGRATION.md for the endpoint
// contracts the wingbeat, jar, and forecaster agents need to implement.
//
// Endpoint contracts (request: audio blob, response: JSON):
//
// POST /api/wingbeat  body: audio blob (2 s clip)
//   -> { source: "model", species: "Aedes aegypti", speciesCommon: "yellow fever mosquito",
//        confidence: 0.91, dominantFrequencyHz: 482, modelVersion: "wingbeat-v1", latencyMs: 320 }
//
// POST /api/jar  body: audio blob (10 s clip)
//   -> { source: "model", impulses: 42, impulsesPerMinute: 25.2,
//        ciLow: 17.6, ciHigh: 32.8, modelVersion: "jar-v1", latencyMs: 410 }
//
// POST /api/forecast  body: JSON { zones: [{ id, ratePerMin, ... }] }
//   -> { source: "model", yieldImpactPct: -4.2, ciLow: -6.1, ciHigh: -2.3,
//        note: "...", modelVersion: "forecast-v1" }

async function postAudio(path, blob, timeoutMs = 15000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(path, {
      method: "POST",
      body: blob,
      signal: controller.signal,
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

async function postJson(path, payload, timeoutMs = 15000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

// Wingbeat species ID. The stub returns NO species: the honest answer
// until the wingbeat model is wired in. It does return the dominant
// frequency measured in the browser, which is a real measurement of a
// real sound, and the UI shows it as exactly that.
export async function classifyWingbeat(blob, measuredHz) {
  const result = await postAudio("/api/wingbeat", blob);
  if (result && result.source === "model") return result;
  return {
    source: "stub",
    species: null,
    speciesCommon: null,
    confidence: null,
    dominantFrequencyHz: measuredHz,
    modelVersion: "none connected",
    message: "Wingbeat model not connected. This clip's dominant tone was measured in the browser; species ID needs the /api/wingbeat endpoint (see MODEL-INTEGRATION.md).",
  };
}

// Jar analysis: refined impulse count for a recorded clip. The stub
// returns the browser detector's own count, labeled as such, so the
// number shown is always a real measurement, never a made-up model output.
export async function analyzeJar(blob, browserCount, browserRate) {
  const result = await postAudio("/api/jar", blob);
  if (result && result.source === "model") return result;
  return {
    source: "browser-detector",
    impulses: browserCount,
    impulsesPerMinute: browserRate,
    ciLow: null,
    ciHigh: null,
    modelVersion: "browser energy detector (no jar model connected)",
    message: "Jar model not connected. Showing the in-browser energy detector count.",
  };
}

// Greenhouse performance forecast from zone activity. Optional for the
// weekend: the decision card works without it, and the UI says so.
export async function getForecast(zones) {
  const result = await postJson("/api/forecast", { zones });
  if (result && result.source === "model") return result;
  return {
    source: "stub",
    yieldImpactPct: null,
    ciLow: null,
    ciHigh: null,
    modelVersion: "none connected",
    message: "Forecast model not connected. Pest decisions below use measured activity only.",
  };
}

// Backend health check: true when a real backend answers /api/health.
export async function backendAlive() {
  try {
    const res = await fetch("/api/health", { method: "GET" });
    return res.ok;
  } catch (err) {
    return false;
  }
}
