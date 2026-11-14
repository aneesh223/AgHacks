# OpenRover components

New for OpenRover. Pure presentational views: plain values in, closures out, no controller
dependency. Tokens and CK components live in `../Theme.swift`. Spec:
`docs/design/OPENROVER-DESIGN-SPEC.md` sections 2 and 3.

## Initializers

- `ORPage { cards }`: a tab body (scroll view, `xl` card spacing, `gutter` padding, `background` ground). Pages return this and do not wrap their own `NavigationStack`; the shell owns it.
- `ORFlowLayout(spacing: CGFloat = 8, lineSpacing: CGFloat = 8) { pills }`: a pill row that wraps.
- `ORCaptureBar(isRecording: Bool, startedAt: Date? = nil, records: Int = 0, startFailure: String? = nil, onStart: () -> Void, onStop: () -> Void)`: shell only; pages never draw it. Draws RECORDING and the elapsed time; `records` is spoken only (drawn only while `startedAt` is nil).
- `ORHeroReadout(caption: String, value: String, unit: String? = nil, qualifier: String? = nil, guidance: ORGuidance? = nil, spokenLabel: String? = nil, spokenValue: String? = nil)`: pass a qualifier only for a problem state; put engineering wording in `spokenValue`. `ORHeroReadout.sigmaText(_ metres: Double) -> String` gives one decimal, `<0.1` below 0.05 m.
- `ORGuidanceBadge(guidance: ORGuidance)`: the word only (72 pt slab), spoken "Source guidance: go"; `enum ORGuidance { go, slow, stop }`, `ORGuidance(recommendation: String)`.
- `ORSourceRow(sources: [ORSource])`: the three tiles as one VoiceOver element; stacks at accessibility sizes. Tiles draw name over state word (OK, WEAK, UNUSED, NO DATA); `ORSource.value` is spoken, not drawn.
- `ORSourceTile(source: ORSource, stacked: Bool = false)`; `ORSource(name: String, value: String, state: ORSourceState, simulated: Bool = false, spokenValue: String? = nil)`; `enum ORSourceState { ok, degraded, quarantined, noData }`.
- `ORStatRow(label: String, value: String)`: separate rows with `CKRowDivider()`.
- `ORClassRow(rank: Int, name: String, score: Double, prominent: Bool = false, note: String? = nil, muted: Bool = false)`: draws the name over the meter; rank and raw score are spoken only (decided after QA: a confident Listen result prints no score, by design).
- `ORMeter(fraction: Double, muted: Bool = false)`.
- `ORCapabilityRow(name: String, systemImage: String, available: Bool)`.
- `ORRoleChoice(selected: UWBRole, suggested: UWBRole? = nil, locked: Bool = false, onSelect: (UWBRole) -> Void)`: the only subtitle is `Suggested`; the role symbol stays on the selected tile.
- `ORSimTag(onFill: Bool = false)`: `onFill` only inside a coloured tile.
- `ORNotice(systemImage: String = "info.circle", text: String)`.
- `CKStatusPill.locked`: the LOCKED neutral pill with `lock.fill`. `CKStatusPill.lockedRole(_ role:)`: BRAIN or ANCHOR with `lock.fill`, the Run stand-in for the role card while recording.
- `CKCard(title:systemImage:caption:) { rows } accessory: { pill }`: new optional trailing title accessory (LOCKED, SIMULATED, a trust pill); the old `CKCard(title:) { rows }` still works.
- `CKStatusPill(text:tone:systemImage:spoken:updatesFrequently:)` gained `tone: .outline` (use `ORSimTag`, not the tone directly).

Tokens added to `Theme.swift`: `CKColor.healthOK/healthDegraded/healthQuarantined`,
`guideGo/guideSlow/guideStop`, `previewGround`, `meterTrack`, `meterFill`; `CKFont.heroUnit`,
`stat`, `qualifier`; `CKMetrics.captureBar`, `previewAspect` (4:3), `meter`, `meterRadius`,
`outline(for:)`.

## Minimal pass (docs/design/MINIMAL-PASS.md)

Shared components changed because the cut list needs it: `ORHeroReadout` (optional qualifier,
one-decimal sigma, optical left alignment of the number), `ORGuidanceBadge` (no "Guidance"
caption), `ORSourceTile` (no number; WEAK and UNUSED), `ORLaneGrid` (no card), `ORRoleChoice`
(no subtitles but Suggested), `ORClassRow` (no printed rank or score), `ORCaptureBar` (no
visible record count). Every removed word is still in the VoiceOver label or value.

QA pass: `CKToggleRow` makes the whole row (at least 44 pt) the tap target and is represented to
accessibility as one plain `Toggle(title)`, so there is no extra unlabeled switch. `ORHeroReadout`
puts the guidance badge first at accessibility sizes so it stays above the capture bar.

## Rules for callers

- Button titles from the spec copy deck are test contracts: pass them exactly.
- No `Color` literals, shadows, gradients or glass in views. Text on any coloured fill is `CKColor.ink`.
- `ORSimTag` only for simulated data. Missing hardware is `.neutral`, never `.danger`.
- The `startCapture` / `stopCapture` identifiers exist only inside `ORCaptureBar`.

## Lane components (Sense)

- `ORLaneValue(lane: String, distance: String, level: TileLevel, spokenDistance: String? = nil)`: one lane as values; `distance` is `LaneReading.displayDistance`, `spokenDistance` is `LaneReading.spokenDistance` and `level` is `TileLevel.level(for:)`, all from RoverLogic. A held (point-blank) lane reads `<0.6 m`, never the sentinel.
- `ORLaneTile(value: ORLaneValue, stacked: Bool = false)`: one tile, one VoiceOver element ("Left lane", "far, 2.4 meters"). `stacked` is the full-width row form.
- `ORLaneGrid(lanes: [ORLaneValue])`: the three tiles as a bare row inside the caller's card (no card, pill or qualifier of its own since the minimal pass); full-width rows in left, center, right order at accessibility sizes.
- `TileLevel.fill` and `TileLevel.foreground`: lane-ladder colours (ink on colour, `textSecondary` on NO DATA).
