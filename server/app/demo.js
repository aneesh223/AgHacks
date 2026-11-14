// BiteCount demo mode.
//
// Demo mode synthesizes audio with the Web Audio API so the demo works
// in a noisy room with no insects on hand. Everything the app displays
// in demo mode is a REAL measurement of the synthesized audio: the
// spectrogram, the impulse counter, and the dominant tone are all
// computed live by the same pipeline that processes the microphone.
// The audio itself is labeled SIMULATED in the UI, and no species is
// ever claimed from a synthesized tone.
//
// Two demo scenarios:
//  1. "wingbeat": a 480 Hz tone with amplitude modulation, like a
//     mosquito wingbeat. The app measures the tone live.
//  2. "feeding": short filtered noise bursts at a set rate, like
//     feeding crunches in a grain jar. The impulse counter counts them.
//  3. "quiet": near-silence, the control jar. The counter stays at zero.

export const DEMO_SCENARIOS = [
  {
    id: "wingbeat",
    name: "Wingbeat tone",
    detail: "Synthesized 480 Hz tone with wingbeat-like flutter. Watch the spectrogram line and the measured tone.",
    kind: "wingbeat",
    freqHz: 480,
  },
  {
    id: "feeding",
    name: "Feeding jar",
    detail: "Synthesized feeding bursts, about 24 per minute. Watch the impulse counter tick.",
    kind: "feeding",
    ratePerMin: 24,
  },
  {
    id: "quiet",
    name: "Control jar",
    detail: "Near-silence. The control: the counter should stay at zero.",
    kind: "quiet",
  },
];

// Start a synthesized wingbeat tone into `destination` (an AnalyserNode
// or a GainNode feeding one). Returns a stop function.
export function startWingbeatTone(ctx, destination, freqHz = 480) {
  const osc = ctx.createOscillator();
  osc.type = "sawtooth";
  osc.frequency.value = freqHz;
  const lowpass = ctx.createBiquadFilter();
  lowpass.type = "lowpass";
  lowpass.frequency.value = 2500;
  const gain = ctx.createGain();
  gain.gain.value = 0.25;
  // Wingbeats flutter: amplitude modulation around 12 Hz.
  const lfo = ctx.createOscillator();
  lfo.type = "sine";
  lfo.frequency.value = 12;
  const lfoGain = ctx.createGain();
  lfoGain.gain.value = 0.12;
  lfo.connect(lfoGain);
  lfoGain.connect(gain.gain);
  osc.connect(lowpass);
  lowpass.connect(gain);
  gain.connect(destination);
  osc.start();
  lfo.start();
  return () => {
    try { osc.stop(); } catch (e) { /* already stopped */ }
    try { lfo.stop(); } catch (e) { /* already stopped */ }
    osc.disconnect();
    lfo.disconnect();
    gain.disconnect();
  };
}

// Start synthesized feeding bursts into `destination`. Bursts are short
// (about 8 ms) band-passed noise hits at a Poisson-like rate.
// Returns a stop function.
export function startFeedingBursts(ctx, destination, ratePerMin = 24) {
  let stopped = false;
  let timerId = null;

  function burst() {
    if (stopped) return;
    const dur = 0.008;
    const len = Math.max(1, Math.floor(ctx.sampleRate * dur));
    const buffer = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < len; i++) {
      // Short noise hit with a fast decay, like a crunch.
      data[i] = (Math.random() * 2 - 1) * (1 - i / len) * 0.9;
    }
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    const bandpass = ctx.createBiquadFilter();
    bandpass.type = "bandpass";
    bandpass.frequency.value = 3000 + Math.random() * 1500;
    bandpass.Q.value = 1.2;
    const gain = ctx.createGain();
    gain.gain.value = 0.9;
    src.connect(bandpass);
    bandpass.connect(gain);
    gain.connect(destination);
    src.start();
    src.onended = () => { src.disconnect(); };
    scheduleNext();
  }

  function scheduleNext() {
    if (stopped) return;
    // Exponential inter-arrival: mean interval = 60 / rate seconds.
    const meanMs = 60000 / ratePerMin;
    const delay = -Math.log(1 - Math.random()) * meanMs;
    timerId = setTimeout(burst, Math.max(30, delay));
  }

  scheduleNext();
  return () => {
    stopped = true;
    if (timerId) clearTimeout(timerId);
  };
}

// Demo orchard mission map: 8 citrus zones with activity levels. This is EXAMPLE
// data for the stage walkthrough, labeled DEMO DATA in the UI. It is
// replaced by real measurements the moment a zone is listened to.
export const DEMO_ZONES = [
  { id: "A1", crop: "Citrus", ratePerMin: 0.0, count: 0, durationMs: 60000, source: "demo" },
  { id: "A2", crop: "Citrus", ratePerMin: 3.1, count: 3, durationMs: 58000, source: "demo" },
  { id: "A3", crop: "Citrus", ratePerMin: 22.4, count: 21, durationMs: 56000, source: "demo" },
  { id: "A4", crop: "Citrus", ratePerMin: 8.7, count: 8, durationMs: 55000, source: "demo" },
  { id: "B1", crop: "Citrus", ratePerMin: 0.0, count: 0, durationMs: 60000, source: "demo" },
  { id: "B2", crop: "Citrus", ratePerMin: 31.0, count: 29, durationMs: 56000, source: "demo" },
  { id: "B3", crop: "Citrus", ratePerMin: 1.2, count: 1, durationMs: 50000, source: "demo" },
  { id: "B4", crop: "Citrus", ratePerMin: 0.0, count: 0, durationMs: 60000, source: "demo" },
];

export const ZONE_LAYOUT = ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4"];
export const ZONE_CROPS = {
  A1: "Citrus", A2: "Citrus", A3: "Citrus", A4: "Citrus",
  B1: "Citrus", B2: "Citrus", B3: "Citrus", B4: "Citrus",
};
