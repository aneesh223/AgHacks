# VLM place recognition evaluation

Verdict: STRETCH. The API path is prototyped and tested in mock
mode (vlm_place.py, 11 tests passing). Whether it joins the demo
depends on two Saturday checks: venue Wi-Fi reaches the OpenAI
API, and the model actually names the right landmark from a phone
photo. Both are cheap to check and both can kill it.

## What it is

When metric localization has failed (pose sigma over 10 m), the
laptop sends one camera frame to GPT-4o and asks which known
landmark the robot is looking at. The answer maps to a coarse
position fix with a 15 m sigma, fused through the filter's
absolute-update path. It answers "which field am I in", never
"which row am I in".

## Why it is only a stretch

1. Farm rows look identical. A VLM cannot tell row 12 from row 13
   from one frame, and any model that claims to is guessing. The
   landmark list is therefore short and specific: buildings,
   field boundaries, the demo floor. A VLM fix is a recovery fix
   after a total localization failure, not a navigation input.
2. It needs internet and an API key. If the venue Wi-Fi blocks
   the OpenAI API or the key is not set up, the call fails and
   the demo gets no fix. The mock mode exists so the demo never
   depends on the network, but a mock fix is labeled MOCK on
   screen and in the pitch, never presented as a live model call.
3. Latency is about 1 s per call (GPT-4o p50 0.7 to 1.2 s for a
   paragraph on a 900x600 JPEG, measured by n4n.ai). That is fine
   for a recovery fix gated to once per 30 s and useless for
   real-time navigation. The gating in vlm_place.py enforces
   this: at most one call per 30 s, only when pose sigma exceeds
   10 m.
4. The model can hallucinate a landmark. The parse_fix guard
   handles this: a landmark name outside the fixed list produces
   NO fix, never an invented coordinate. Unknown means unknown.

## Cost

One call is about $0.001 to $0.002. GPT-4o input is $2.50 per
1M tokens (checked Sep 2026, verify live); one image at detail
low costs 85 input tokens. A full demo with 5 VLM calls costs
under a cent. Cost is not the constraint. The constraint is
whether the call works at all on venue Wi-Fi.

GPT-4o-mini trap: the "cheap" model spends 32x more tokens per
image than GPT-4o at default settings (25,522 vs 786 input
tokens on the same 1024x768 image, measured Sep 2026), making
it about 95% more expensive per image. If the team switches to
mini, detail low is mandatory (2,854 tokens at detail low).
GPT-4o is the default in vlm_place.py for this reason.

## Saturday eval protocol (20 min)

1. Connectivity: from the laptop on venue Wi-Fi, run one real
   call against a photo of the venue. If it fails, check whether
   the venue network blocks api.openai.com. If it does, the VLM
   is cut for the demo and the mock mode is used only to show
   the pipeline shape, labeled MOCK.
2. Accuracy: take 10 photos at known spots (5 of the John Deere
   TIC from different angles, 3 of South Farms plots, 2 of
   random campus spots that are NOT on the landmark list).
   Run the real model on all 10. Record: correct landmark,
   wrong landmark, or null (unknown). Pass: at least 8 of 10
   correct or null, with zero wrong-landmark answers on the
   two non-listed photos. A wrong landmark is worse than a
   null; a null is the honest answer.
3. Latency: record the wall-clock time of each call. Pass: p50
   under 3 s. If calls take 10 s or more, the VLM is too slow
   even for a recovery fix and it is cut.
4. Rows test (optional, 5 min): take two photos of adjacent
   crop rows and ask the model which row each is. Expect it to
   fail or refuse. This is the honesty check that justifies
   the 15 m sigma on stage.

## Pitch line (if the eval passes)

"We added a last-resort fix: when every metric sensor is dead,
the robot can look at a photo and ask a vision model which
landmark it is seeing. It is a 15-metre fix, not a 15-centimetre
fix, and it only fires when the robot is already lost. It got
[n] of 10 right in our venue test."

## Pitch line (if the eval fails or the network blocks it)

"We built the vision-model recovery path and tested it in mock
mode. The venue network blocks the API, so it is not in the live
demo. The code is there and the gating is tested."

Either way, the pitch never claims a VLM accuracy that was not
measured on Saturday.
