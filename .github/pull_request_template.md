<!-- No em dashes or en dashes anywhere in this repo, by team rule. -->

## What this changes

<!-- One or two sentences: what changed and why. Link the plan section
or issue it serves (docs/BUILD-PLAN.md, docs/FINAL-IDEA.md). -->

## How it was verified

<!-- Commands run and their results. Paste the numbers, not "it works".
For eval changes: the metric table before and after, on what data. -->

- [ ] QA suite green (see `.github/REVIEW-CHECKLIST.md` for the suite)
- [ ] New or changed numbers are labeled PROVED, COMPUTED, DESIGN,
      ASSUMED, UNTESTED, SYNTHETIC, or DEMO, and the doc says which

## Adversarial review

<!-- A second agent (not the author) must review before merge. -->

- [ ] Reviewed by a second agent: <!-- name / handle -->
- [ ] Reviewer tried to break it (edge cases, wrong inputs, stale
      numbers, cut features reappearing) and the findings are
      addressed or listed below

## Checklist

- [ ] No em dashes or en dashes added
- [ ] No raw data, audio, bags, venvs, or files over 50 MB added
- [ ] No cut feature reintroduced (PocketGuard module, one-tap
      ordering UI, rootworm story)
- [ ] Docs updated where behavior or numbers changed
