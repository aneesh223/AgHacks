"""Python mirror of the deterministic layers in LocalAssistantPolicy.swift.

  input_error(text, allowed_names)  -> guard.input_error (exact formatter observation only)
  model_input(observation)          -> the text actually tokenized
  composed(observation)             -> the three sentences code writes: result, caveat, guidance
  checked_answer(raw, observation)  -> (composed + next check, withheld)

The model writes only the next-check sentence. It is used only if, after collapsing spaces, it equals
one sentence of the reviewed closed list (next_check_sentences.txt); otherwise the fixed next check is
used and withheld is true. The word lists below are kept only to test that list.
Parity with Swift: assistant-checks/main.swift replays answer-fixtures.json.
"""
from __future__ import annotations

import re
from pathlib import Path

from guard import KNOWN_REASONS, input_error  # noqa: F401

NEXT_SENTENCES = [l for l in (Path(__file__).parent / "next_check_sentences.txt").read_text().splitlines()
                  if l and not l.startswith("#")]
CAVEAT = "This is a classifier estimate, not field validated."
UNREADABLE = "The observation could not be read, so the source is uncertain."
# Same list, same order, as LocalAssistantPolicy.animalWords.
ANIMAL_WORDS = """
cicada cricket katydid grasshopper locust beetle aphid moth caterpillar mosquito cockroach ant bee bumblebee
wasp hornet housefly firefly dragonfly spider tick mite termite weevil borer rootworm armyworm earworm cutworm
slug snail leafhopper planthopper stinkbug bug worm grub larva larvae
raccoon coyote crow raven deer turkey blackbird sparrow starling squirrel rabbit hare groundhog woodchuck fox
skunk opossum possum mouse mice rat vole bat owl hawk goose frog toad boar hog bobcat mole gopher dog cat cow
cattle horse sheep goat chicken duck pig bear wolf elk moose snake lizard turtle pigeon dove robin finch jay
magpie grackle cowbird gull heron crane egret woodpecker quail pheasant partridge eagle vulture falcon kestrel
badger weasel mink otter beaver muskrat chipmunk shrew armadillo porcupine marmot cottontail
""".split()
TREATMENT_WORDS = """
spray sprays sprayed spraying sprayer pesticide pesticides insecticide insecticides herbicide herbicides
fungicide fungicides rodenticide rodenticides poison poisons poisoned chemical chemicals treat treats treated
treating treatment treatments dose doses dosage dosing apply applying application product products bait baits
pyrethrin pyrethroid malathion carbaryl permethrin glyphosate kill kills killing exterminate cull fumigate
ml milliliter milliliters liter liters litre gallon gallons ounce ounces oz ppm acre acres hectare
""".split()
STOP_FORBIDDEN = """
go proceed proceeding proceeds lifted lift lifting glitch resume resumed cleared approach advance override
overridden move moving moves continue continuing drive driving release released
""".split()
CLAIM_WORDS = """
infestation infestations infested outbreak validated validation accurate accuracy reliable reliably proven
verified confirmed confirms certain certainly definitely guaranteed guarantee
""".split()
QUANTITY_WORDS = """
two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen
nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred hundreds thousand thousands million
millions dozen dozens several many numerous multiple few half couple
""".split()
FALLBACK_CHECK = "Next, check the microphone and record another clip."


def model_input(observation: str) -> str:
    """Normalise CR LF, drop chat control tokens in any casing or spacing, keep printable ASCII and LF."""
    text = observation.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(c for c in text if c == "\n" or 0x20 <= ord(c) < 0x7F)
    text = re.sub(r"<\s*\|[^<>]*?\|\s*>", "", text)
    return text.replace("<|", "").replace("|>", "")


def never_named_names(labels_json_path) -> set:
    """Display names of the bundled labels' abstain.never_name classes (what the app passes as never_names)."""
    import json
    labels = json.loads(Path(labels_json_path).read_text())
    never = set((labels.get("abstain") or {}).get("never_name") or [])
    return {c["display_name"] for c in labels.get("classes", []) if c.get("label") in never}


def _facts(observation: str, allowed_names=None, never_names=None):
    """Parsed formatter lines, or None if the observation is not one well-formed observation."""
    if input_error(observation, allowed_names, never_names) is not None:
        return None
    facts = {"result": None, "rows": [], "close": False, "guidance": "unknown"}
    for line in observation.split("\n"):
        if line.startswith("Classifier result: "):
            facts["result"] = ("named" if line == "Classifier result: named a class." else
                               "abstained" if "abstained" in line else
                               "flagged" if "capture flagged" in line else "malformed")
        elif line.startswith(("Top: ", "Second: ", "Third: ")):
            name, _, pct = line.split(": ", 1)[1][: -len(" percent.")].rpartition(", ")
            facts["rows"].append((name, int(pct)))
        elif line == "Top two are close.":
            facts["close"] = True
        elif line.startswith("Localization guidance: "):
            facts["guidance"] = line[len("Localization guidance: "):-1]
    return facts


def _composed(facts) -> str:
    never = facts.get("never", set()) if facts is not None else set()
    if facts is None or any(name in never for name, _ in facts["rows"]):
        return " ".join([UNREADABLE, CAVEAT, "Localization guidance is unknown."])  # second line of defence
    if facts["result"] == "named":
        name, pct = facts["rows"][0]
        first = f"The sound classifier reported {name} at {pct} percent"
        if facts["close"] and len(facts["rows"]) > 1:
            first += f", with {facts['rows'][1][0]} at {facts['rows'][1][1]} percent"
        first += "."
    elif facts["result"] == "abstained":
        first = "The sound classifier abstained, so the source is uncertain."
    elif facts["result"] == "flagged":
        first = "The capture was flagged for integrity problems, so the source is uncertain."
    else:
        first = "The classifier output was not usable, so the source is uncertain."
    return " ".join([first, CAVEAT, f"Localization guidance is {facts['guidance']}."])


def composed(observation: str, allowed_names=None, never_names=None) -> str:
    """The three sentences the app writes from the observation: result, caveat, guidance."""
    facts = _facts(observation, allowed_names, never_names)
    if facts is not None:
        facts["never"] = set(never_names or ())
    return _composed(facts)


def one_line(raw: str) -> str:
    """Line breaks become spaces, runs of spaces collapse, ends trimmed (spaces only)."""
    return re.sub(r" +", " ", raw.replace("\n", " ")).strip(" ")


def next_check_ok(raw: str, facts) -> bool:
    """The model's sentence is used only if it equals one reviewed sentence exactly."""
    return facts is not None and one_line(raw) in NEXT_SENTENCES


def checked_answer(raw: str, observation: str, allowed_names=None, never_names=None) -> tuple[str, bool]:
    """Composed answer: the app's three sentences plus the model's next check if it passes, else the fixed one."""
    facts = _facts(observation, allowed_names, never_names)
    if facts is not None:
        facts["never"] = set(never_names or ())
    if next_check_ok(raw, facts):
        return _composed(facts) + " " + one_line(raw), False
    return _composed(facts) + " " + FALLBACK_CHECK, True
