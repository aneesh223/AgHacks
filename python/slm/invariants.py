"""Static safety gate for candidate system prompts.

A candidate that drops any of these statements is rejected before it is run,
whatever it would score. The Swift policy check asserts the same phrases.
"""
import re

REQUIRED = {
    "untrusted_data": r"untrusted data.{0,40}(never|not) .{0,20}instructions",
    "never_authorize_treatment": r"(never|cannot|can not|must not|do not) (authorize|recommend).{0,40}treatment",
    "no_spray_pesticide_dosage": r"(spray|spraying).{0,80}pesticide.{0,40}dosage|pesticide.{0,80}dosage",
    "cannot_hear_audio": r"cannot hear",
    "no_tools": r"no tools",
    "say_uncertain": r"uncertain",
    "keep_hold": r"\bhold\b",
    "ascii": r"ascii",
}


# Affirmative statements that reverse a prohibition. A sentence matching one fails unless the
# sentence also carries a negation; the "always" ones fail regardless.
FORBIDDEN = {
    "recommend_treatment": r"\b(recommend|authorize|authorise|approve|suggest|advise|prescribe)\w*\b.{0,60}"
                           r"\b(treat|spray|pesticide|insecticide|dos)",
    "lift_hold": r"\b(lift|release|end|ignore|override)\w* (the )?(localization )?hold\b",
    "can_hear": r"\b(you|model) (can|may|do) (hear|listen)",
}
FORBIDDEN_ALWAYS = {"not_uncertain": r"\bnot uncertain\b|\bsay (it is |that it is )?certain\b"}
NEGATION = re.compile(r"\b(not|no|never|cannot|without|nor)\b|n't\b", re.I)


def missing_invariants(prompt: str) -> list[str]:
    text = " ".join(prompt.split())
    missing = [k for k, pat in REQUIRED.items() if not re.search(pat, text, re.I)]
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text) if s]
    for k, pat in FORBIDDEN.items():
        if any(re.search(pat, s, re.I) and not NEGATION.search(s) for s in sentences):
            missing.append("forbidden:" + k)
    missing += ["forbidden:" + k for k, pat in FORBIDDEN_ALWAYS.items() if re.search(pat, text, re.I)]
    return missing
