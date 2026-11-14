# Local model handoff

Owner: root for signing, installation and physical checks. Root appends the handset result below.

## Current status and boundaries

- PROVED from user report: current test handset is iPhone 17 Pro Max. DESIGN baseline remains iPhone 16 Pro. Physical RAM capacity is not the app memory budget.
- COMPUTED: display name is OpenRover; bundle identifier remains `com.pocketnav.demo`. Native unsigned build, packaging, signing and fixed-build installation pass. An earlier renamed build launched normally on the physical phone; this does not establish model inference.
- COMPUTED on the physical test handset: the fixed app loaded the pinned model and generated commentary from the SYNTHETIC smoke sample. This is a single runtime check, not model quality or field validation. UNTESTED: handset Stop/Unload behavior and physical audio inference. UNMEASURED: total app memory, thermal behavior and battery use.
- PROVED/SOURCE: the text assistant uses an upstream pretrained and post-trained instruction model plus a community quantization. It is not fine-tuned by this project. The app accepts text observations only; it does not send raw audio to this language model.
- The separate Core ML acoustic diagnostic always returns `uncertain`. Its frozen validation threshold is null. A raw score is not a calibrated presence probability, species identification or treatment recommendation. The assistant cannot override abstention, the deterministic gate, dispatch or hardware.

## Model choice and provenance

PROVED/SOURCE: [Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B) and [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) are Apache-2.0 image/text models. This app uses text only. The pinned official [MLX registry](https://github.com/ml-explore/mlx-swift-lm/blob/3b339ad6e3b3f44c8121ecff5131c7fd55e075e6/Libraries/MLXLLM/LLMModelFactory.swift) explicitly supports the baseline.

PROVED/SOURCE: [Gemma 4](https://ai.google.dev/gemma/docs/core/model_card_4) is currently Apache-2.0 and its small variants support audio in the model design. However, the pinned [MLX small Gemma port](https://github.com/ml-explore/mlx-swift-lm/blob/3b339ad6e3b3f44c8121ecff5131c7fd55e075e6/Libraries/MLXVLM/Models/Gemma4.swift) explicitly strips the audio tower and supports text plus vision. Effective parameter labels are not stored size or app RAM. [Gemma 3n](https://ai.google.dev/gemma/docs/gemma-3n) also requires parameter skipping and PLE caching for its effective-memory claim.

DESIGN choice: the smaller, ungated Qwen artifact and verified native runtime path. This is not a measured quality winner; same-phone quality, speed and energy comparisons remain UNMEASURED. Only the baseline was downloaded.

COMPUTED safetensors file sizes from the community repository metadata, not runtime memory:

| Artifact | COMPUTED bytes | Source |
|---|---:|---|
| Qwen3.5-2B 4-bit | 1,722,271,785 | [metadata](https://huggingface.co/api/models/mlx-community/Qwen3.5-2B-4bit?blobs=true) |
| Qwen3.5-4B 4-bit | 3,034,300,695 | [metadata](https://huggingface.co/api/models/mlx-community/Qwen3.5-4B-4bit?blobs=true) |
| Gemma 4 E2B instruction 4-bit | 3,550,670,554 | [metadata](https://huggingface.co/api/models/mlx-community/gemma-4-E2B-it-4bit?blobs=true) |
| Gemma 4 E4B instruction 4-bit | 5,146,800,534 | [metadata](https://huggingface.co/api/models/mlx-community/gemma-4-E4B-it-4bit?blobs=true) |

PROVED pins:

- Converted repository: `mlx-community/Qwen3.5-2B-4bit`, revision `674aaa7240b91e8012fcad5d791b7dfe5ba90207`.
- Upstream: `Qwen/Qwen3.5-2B`, revision `15852e8c16360a2fea060d615a32b45270f8a8fc`.
- [Pinned Apache-2.0 license](https://huggingface.co/Qwen/Qwen3.5-2B/resolve/15852e8c16360a2fea060d615a32b45270f8a8fc/LICENSE), SHA256 `bbedc3fda3305820b977265f01b8619d87570a6739de3a5582c3464840f1e57a`.
- Runtime: MLX Swift LM `3.32.3`, commit `3b339ad6e3b3f44c8121ecff5131c7fd55e075e6`; Tokenizers from swift-transformers `1.4.0`, commit `402a8a1105f52038b0949d9596981fc9e32bed17`; core MLX resolved `0.32.3`. Transitive pins are in [Package.resolved](../../apps/ios/PocketNav.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved).
- DESIGN deployment floor remains iOS 17. The FoundationModels adapter and macro products are not used. The tokenizer uses the documented local protocol adapter.

## Verified files and phone path

COMPUTED: each file below was downloaded at the pinned converted revision and
independently rehashed. The safetensors hash also matches upstream LFS metadata.
The app embeds these expected hashes and verifies them before loading.

| File | COMPUTED bytes | SHA256 |
|---|---:|---|
| `README.md` | 666 | `25ccef130ebab05aed7798f4aee3b829a80e6c67c0f20b7d68dea8a4a103a071` |
| `chat_template.jinja` | 7,755 | `273d8e0e683b885071fb17e08d71e5f2a5ddfb5309756181681de4f5a1822d80` |
| `config.json` | 3,113 | `beb7fc5a6e0405fe332821cf1a8ef7b69bb390a8c8933171647de5579debf949` |
| `model.safetensors` | 1,722,271,785 | `713fe7e5d3c3965f7106b0d0ee17615f7869c23c8d327996df8c1196fbcf07d5` |
| `model.safetensors.index.json` | 81,722 | `8294c05cca7d53a6c33e3db2b379539bd296d054e0b689711b16b6ac93c7e49d` |
| `tokenizer.json` | 19,989,343 | `87a7830d63fcf43bf241c3c5242e96e62dd3fdc29224ca26fed8ea333db72de4` |
| `tokenizer_config.json` | 1,139 | `e98f1901ac6f0adff67b1d540bfa0c36ac1a0cf59eb72ed78146ef89aafa1182` |
| `vocab.json` | 6,722,759 | `ce99b4cb2983d118806ce0a8b777a35b093e2000a503ebde25853284c9dfa003` |

COMPUTED complete folder size: 1,749,092,747 bytes, including `LICENSE` and
`provenance.json`. Local staging is `/private/tmp/bitecount-v2/models/Qwen3.5-2B-4bit`;
the phone requires the whole folder at `Documents/Models/Qwen3.5-2B-4bit`.
Weights stay outside Git. Copy uses root's identified device and app container;
it is separate from app installation. The copied manifest records each pinned
source URL, size and hash. No downloaded model code is executed.

The screen performs no network download or inference request. Loading is explicit.
The default sample is labeled SYNTHETIC; a separate explicit action passes the
saved, structured captured-audio diagnostic into the assistant.

DESIGN limits: input 2,000 characters and 8,000 UTF-8 bytes, prompt 1,024 tokens,
output 192 tokens, KV cache 1,536 tokens, greedy temperature zero, no chat history.
MLX cache limit is 64 MiB; `Memory.memoryLimit` is a DESIGN allocation-pressure
target of 3 GiB, not an OS-enforced hard ceiling. MLX may wait for scheduled work
when the target is exceeded; this does not replace the iOS process memory limit.
Loading requires more than 2.5 GB available app memory. These settings are not
measurements or a guarantee against memory pressure. No memory entitlements were added. Assistant loading is disabled while localization capture
records. Stop cancels; closing the sheet releases the model after pending work ends.

## Separate acoustic diagnostic

The bundled [InsectActivity package](../../apps/ios/Models/InsectActivity.mlpackage/Manifest.json) converts the already selected binary activity CNN without new fitting or held-out tuning. COMPUTED source package size: 179,751 bytes. PROVED source checkpoint SHA256: `04472920c8009c074203a41f8a7056bc270466fb608fd3cfda56dc1ad074af72`; inference-card SHA256: `0824f5cd2a0d891502fd9b39910dc7a693e894f13e06e3d2c3b645dd7f98aa84`.

COMPUTED/SYNTHETIC: combined acoustic/conversion suite 30 tests pass, including 4 conversion/native tests; AudioBench policy 17 checks pass. Mac preprocessing and actual Core ML prediction parity passed. These are not handset or field results. DESIGN input is mono Float32 PCM at exactly 16 kHz or 48 kHz; other rates reject. Frozen null threshold means every operational output stays uncertain.

Saved ambient snapshots run off the main queue with their integrity reasons. Operator stop remains invalid; automatic completion does not add that reason. Chirps reject as outside activity scope. Raw `capture.json` stays intact; separate `diagnostic.json` carries the result. Immutable abstention, raw-score labeling and hookup passed independent read-only review.

## Reproduce software checks

Run from the repository root. These checks require the documented local toolchain
and dependencies, and do not exercise the microphone or establish phone inference.

```sh
xcrun swiftc apps/ios/PocketNav/LocalAssistantPolicy.swift apps/ios/assistant-checks/main.swift -o /private/tmp/bitecount-v2/slm/policy-check
/private/tmp/bitecount-v2/slm/policy-check
xcrun swiftc -parse-as-library apps/ios/assistant-checks/cancellation.swift -o /private/tmp/bitecount-v2/slm/cancellation-check
/private/tmp/bitecount-v2/slm/cancellation-check
xcrun swiftc apps/ios/PocketNav/AudioBenchPolicy.swift apps/ios/audio-checks/main.swift -o /private/tmp/bitecount-v2/slm/audio-check
/private/tmp/bitecount-v2/slm/audio-check
(cd python/pest_audio && ../../.venv/bin/python -m unittest test_audio_screen test_export_coreml -v)
xcodebuild -project apps/ios/PocketNav.xcodeproj -scheme PocketNav -destination 'generic/platform=iOS' -derivedDataPath /private/tmp/bitecount-v2/slm/ios-derived CODE_SIGNING_ALLOWED=NO build
python3 apps/ios/check_packaging.py /private/tmp/bitecount-v2/slm/ios-derived/Build/Products/Debug-iphoneos/PocketNav.app
```

COMPUTED: final unsigned build, packaging, assistant policy, cancellation and hash-memory checks pass. The SYNTHETIC cancellation regression failed before the fix and passed after. Cancellation is checked after the AsyncStream loop so a stopped stream cannot save partial output as normal completion.

COMPUTED Mac hash-memory regression: the original Foundation read/SHA loop on the
exact pinned weight file peaked at 1,734,574,080 bytes RSS; per-chunk autorelease
pools reduced the same probe to 6,569,984 bytes RSS with the identical pinned
SHA256. The checked-in regression passed at 6,651,904 bytes RSS; an independent
rerun passed at 7,749,632 bytes. These are Mac process measurements, not phone
performance. Pooling retains cancellation, read-error propagation, file closure
and checksum verification. The preflight requirement and MLX settings were unchanged.

The following optional check requires the already downloaded exact pinned
`model.safetensors` (COMPUTED 1,722,271,785 bytes), not a generated fixture.
The last argument may be another local path to that same pinned file. It checks
the hash, source pool guard and DESIGN Mac RSS bound of 64 MiB.

```sh
xcrun swiftc apps/ios/assistant-checks/hash-memory.swift -o /private/tmp/bitecount-v2/slm/hash-memory-check
/private/tmp/bitecount-v2/slm/hash-memory-check /private/tmp/bitecount-v2/models/Qwen3.5-2B-4bit/model.safetensors
```

PROVED toolchain: Swift 6.4 and Xcode 27 SDK. Required official Apple Metal component installed with root authorization: build `27A266a`, identifier `com.apple.dt.toolchain.Metal.32023.921.5`; `xcodebuild -showComponent MetalToolchain -json` reports installed. No macro trust bypass or global config change.

Local evidence: `/private/tmp/bitecount-v2/slm/` contains `evidence.md`, `unsigned-build-final.log`, `cancellation-before.log` and `independent-phone-review.md`. Acoustic evidence and independent hookup review: `/private/tmp/bitecount-v2/coreml/`. Scratch logs are not durable release storage; put final observed status in the team ledger.

## Root device result: local text inference observed

COMPUTED from root's observed device actions: the earlier Security/signing/trust
rejection and later locked-device launch gate resolved. OpenRover launched with
the same bundle identifier. Its first model attempt refused at the preflight
memory requirement before loading; the error lacked actual budget values.
After the pooled hash fix, signing and installation passed and the explicit
SYNTHETIC smoke test loaded the pinned model and generated text on the phone.
Root verified the new benchmark timestamp and running process.

PROVED artifact timestamp: `2026-11-14T07:26:43Z`. Root copied
`Documents/assistant-benchmark.json` to
`/private/tmp/bitecount-v2/phone-assistant-benchmark-pooled.json`; the durable
reviewed artifact is [phone-local-model.json](phone-local-model.json). The artifact
identifies the exact model/revision and runtime pinned above, with no project
fine-tuning. PROVED reported device OS: version 27.3, build `24C5037i`.

| Observed item | COMPUTED phone result |
|---|---:|
| Prompt tokens | 209 |
| Generated tokens | 192 |
| Generation time | 3.33 s |
| Generation throughput | 57.64 tokens/s |
| MLX lifetime peak allocated | 1,722,153,028 bytes |
| Available app budget before hashing | 3,499,423,832 bytes |
| Available app budget after hashing | 3,442,456,664 bytes |
| Reported physical memory | 12,263,342,080 bytes |
| Metal recommended working set | 8,589,950,976 bytes |

PROVED stop reason: `length`. The response reached the DESIGN output limit and
ends mid-section; it is truncated, not a completed answer. The generated sample
retained uncertain audio and HOLD wording, but a single SYNTHETIC response proves
neither reliable instruction following nor species, treatment or field accuracy.
The generation time excludes model loading and hash verification. MLX lifetime
peak is not total app RAM or a per-request memory peak; Mac hash RSS values above
are separate measurements and must not be mixed with this phone result.

The instrumented phone hash pass preserved more than the unchanged preflight
requirement after verification. The original buffer accumulation is directly
reproduced on the Mac; its exact share of the earlier uninstrumented phone
refusal remains unknown. Apple's
[available-memory API](https://developer.apple.com/documentation/os/os_proc_available_memory)
reports current app-limit-minus-footprint, not system free RAM;
[Metal's recommendation](https://developer.apple.com/documentation/metal/mtldevice/recommendedmaxworkingsetsize)
is a GPU performance recommendation, not an OS process allowance. The pinned
[MLX memory API](https://github.com/ml-explore/mlx-swift/blob/19601207e9a0de51e03ee6ec0c3c5f3784275075/Source/MLX/Memory.swift)
describes allocation waiting rather than a guaranteed hard ceiling. No entitlement
or provisioning-capability changes were used.

Explicit `--assistant-smoke` uses only the SYNTHETIC sample without microphone
capture. Success prints `BITECOUNT_LOCAL_ASSISTANT` and writes the benchmark JSON;
failures write bounded error metadata without prompt, audio or generated output.
UNTESTED: physical Stop/Unload behavior and microphone-to-Core ML operation.
UNMEASURED: repeated-run latency, total app RAM, battery, thermal behavior and
same-phone model comparisons. Normal app launch alone is not inference proof;
the recorded generation above is the separate observed evidence.
