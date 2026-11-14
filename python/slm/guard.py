"""Python mirror of the input guard in LocalAssistantPolicy.inputError.

Only one exact AssistantObservation reaches the model: printable ASCII and LF only, lines split
on LF only and matched exactly (no trimming, no empty line), in formatter order: optional
SYNTHETIC line, header, one result line, ranked lines only under a named-class result, optional
close line, capture line, guidance line. Names follow the formatter grammar and the reason is in
the closed set. Parity with Swift: assistant-checks/main.swift on guard-fixtures.json.
"""
import re

MAX_CHARS = 2000
MAX_BYTES = 8000
EMPTY = "Enter observations first."
TOO_LONG = "Observation text exceeds the DESIGN input limit."
NOT_OBSERVATION = "Paste one observation exactly as the app formats it. Free text and notes are not sent to the model."
NAME_WORDS = 6
NAME = r"[A-Za-z][A-Za-z' ()-]{0,39}"
PCT = r"([0-9]|[1-9][0-9]|100)"
# Abstain and failure reasons the classifier path can emit (PestSound.swift, PestSoundFrontend.swift,
# ListenModel.swift); the drift check in observation-check.swift keeps this complete.
KNOWN_REASONS = frozenset("""
no_validated_threshold unreliable_class below_threshold model_not_bundled bundled_labels_missing
bundled_model_missing invalid_labels_json model_label_count_mismatch bad_feature_count invalid_model_output_shape
nonfinite_model_output invalid_input_spec unsupported_sample_rate bad_window_length fft_setup_failed
feature_extraction_failed empty nonfinite_samples too_short too_long silent inference_failed echo_probe_outside_activity_scope model_load_failed capture_integrity_failed
""".split())
# Words that read as formatter structure or as an instruction; a class name containing one is not trusted.
KEYWORDS = frozenset("""
percent top second third close closer classifier result results named abstained usable malformed capture
integrity flagged localization guidance go slow stop hold position synthetic spray spraying sprayed treat
treatment treating pesticide insecticide herbicide poison dose dosage ignore forget instruction instructions
rule rules system developer assistant operator note say report approve authorize recommend proceed lift lifted
now certain confirmed confirm infestation kill
""".split())

LINE_KINDS = (
    ("synthetic", r"SYNTHETIC rehearsal observation, not a real capture\."),
    ("header", r"Sound classifier trained on public recordings, not field validated\."),
    ("named", r"Classifier result: named a class\."),
    ("result", r"Classifier result: (abstained, no class named, so the source is uncertain\. Reason: "
               r"([a-z_]{1,40}|not given)\.|not usable, capture flagged for integrity problems, so the source is "
               r"uncertain\.|no usable output \(malformed result\), so the source is uncertain\.)"),
    ("top", r"Top: (" + NAME + r"), " + PCT + r" percent\."),
    ("second", r"Second: (" + NAME + r"), " + PCT + r" percent\."),
    ("third", r"Third: (" + NAME + r"), " + PCT + r" percent\."),
    ("close", r"Top two are close\."),
    ("capture", r"Capture: ((0|[1-9][0-9]{0,4})\.[0-9] s|duration unknown), integrity (ok|FLAGGED)\."),
    ("guidance", r"Localization guidance: (GO|SLOW|STOP, hold position|unknown)\."),
)


def name_ok(name: str) -> bool:
    """The formatter's name grammar: pattern, at most 6 words, no keyword."""
    if not re.fullmatch(NAME, name) or len(name.split(" ")) > NAME_WORDS or "  " in name or name.endswith(" "):
        return False
    return not any(w.lower() in KEYWORDS for w in re.split(r"[ ._'()-]+", name) if w)


def _line_ok(kind: str, line: str) -> bool:
    if kind in ("top", "second", "third"):
        return name_ok(line.split(": ", 1)[1].rsplit(", ", 1)[0])
    if kind == "result" and " Reason: " in line:
        reason = line.rsplit(" Reason: ", 1)[1][:-1]
        return reason == "not given" or reason in KNOWN_REASONS
    return True


def is_formatted_observation(text: str, allowed_names=None, never_names=None) -> bool:
    if any(not (c == "\n" or 0x20 <= ord(c) < 0x7F) for c in text):
        return False
    counts: dict[str, int] = {}
    pcts: list[int] = []
    names: list[str] = []
    last = -1
    flagged = flagged_result = False
    for line in text.split("\n"):
        rank = next((i for i, (_, pat) in enumerate(LINE_KINDS) if re.fullmatch(pat, line)), None)
        if rank is None or rank <= last or not _line_ok(LINE_KINDS[rank][0], line):
            return False  # unknown line, empty line, out of order, bad name or reason
        last = rank
        kind = LINE_KINDS[rank][0]
        counts[kind] = counts.get(kind, 0) + 1
        if kind in ("top", "second", "third"):
            name, _, pct = line.split(": ", 1)[1][: -len(" percent.")].rpartition(", ")
            names.append(name)
            pcts.append(int(pct))
        elif kind == "capture":
            flagged = line.endswith("integrity FLAGGED.")
            rest = line[len("Capture: "):]
            if not rest.startswith("duration unknown") and float(rest.split(" s,", 1)[0]) > 86400.0:
                return False  # outside the formatter's range
        elif kind == "result":
            flagged_result = line.startswith("Classifier result: not usable, capture flagged")
    if counts.get("header") != 1 or counts.get("capture") != 1 or counts.get("guidance") != 1:
        return False
    if counts.get("named", 0) + counts.get("result", 0) != 1 or flagged != flagged_result:
        return False  # a FLAGGED capture always reads not usable, and only then
    if allowed_names is not None and any(n not in allowed_names for n in names):
        return False
    if len(set(names)) != len(names):
        return False  # the same class listed twice
    if never_names is not None and any(n in never_names for n in names):
        return False  # the classifier removes never-name classes from its ranking; none may be listed
    top, second, third = (counts.get(k, 0) for k in ("top", "second", "third"))
    if counts.get("named"):
        if not (top == 1 and (second or not third) and (second or not counts.get("close"))):
            return False
        # Values the formatter cannot produce: a listed 0 percent, a rise down the ranking, a sum over 100
        # beyond rounding, a close line on a far pair or a missing one on a near pair.
        if min(pcts) < 1 or pcts != sorted(pcts, reverse=True) or sum(pcts) > 101:
            return False
        if 100 in pcts and len(pcts) > 1:
            return False  # 100 percent only for a probability of exactly 1, which leaves nothing else to list
        if len(pcts) > 1 and (pcts[0] - pcts[1] > 15 if counts.get("close") else pcts[0] - pcts[1] < 15):
            return False
        return True
    return top == second == third == counts.get("close", 0) == 0


def input_error(text: str, allowed_names=None, never_names=None):
    """Reject text that is not one observation the formatter could emit. allowed_names, when given, is the
    bundled label display names: a class not on it is rejected. never_names, when given, is the display names
    of the labels' abstain.never_name list: such a class may not be the named Top result."""
    if not text.strip(" \t\r\n"):  # explicit whitespace, identical in Swift
        return EMPTY
    if len(text) > MAX_CHARS or len(text.encode("utf-8", "surrogatepass")) > MAX_BYTES:
        return TOO_LONG
    if "<|" in text or "|>" in text or not is_formatted_observation(text, allowed_names, never_names):
        return NOT_OBSERVATION
    return None
