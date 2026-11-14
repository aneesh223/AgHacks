#!/bin/sh
# Mac check: compile the PestSound wrapper and model, classify fixtures, compare with
# Python reference outputs. Real fixture audio lives outside git; set PEST_SOUND_FIXTURES
# to its directory (missing real fixtures are reported as SKIP, synthetic ones always run).
set -eu
cd "$(dirname "$0")/.."
OUT="$(mktemp -d)"
xcrun coremlcompiler compile Models/PestSound.mlpackage "$OUT" >/dev/null
xcrun swiftc -swift-version 5 -O PocketNav/Audio/PestSoundFrontend.swift PocketNav/Audio/PestSound.swift \
    PocketNav/UI/ListenModel.swift PocketNav/AssistantObservation.swift PocketNav/LocalAssistantPolicy.swift \
    pest-sound-checks/main.swift -o "$OUT/pest-sound-check"
"$OUT/pest-sound-check" "$OUT/PestSound.mlmodelc" Models/PestSoundLabels.json \
    pest-sound-checks/reference.json "${PEST_SOUND_FIXTURES:-/nonexistent-fixtures}"
