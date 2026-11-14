# Codebase querying: Graphiti evaluation and the codeindex fallback

## The "GaffiFi" reading (UNCONFIRMED)

The user asked for "GaffiFi". This workstream read that as Zep
Graphiti, a knowledge-graph framework for codebase querying. That
reading is UNCONFIRMED. If the user meant something else, this doc
and the tooling below still stand on their own: they deliver a
working query path over the repo, and the Graphiti upgrade path is
in the last section.

## Verdict: full Graphiti is too heavy for this weekend

Full Graphiti was evaluated and NOT adopted for the hackathon. The
fallback below (tools/codeindex/) is the working query path.

Evidence, checked Fri Nov 13, 10:35pm CT on the build VM:

- No graph backend. No Docker on the VM (`docker: command not
  found`), no Neo4j or FalkorDB installed, no local install path
  that does not need root or a long setup. Graphiti needs Neo4j or
  FalkorDB running before anything else works.
- No LLM key. `OPENAI_API_KEY` is unset on the VM, and Graphiti
  needs an LLM client for entity extraction at ingest time. No key
  was hunted for and none is stored anywhere in this repo.
- Package install is blocked by the same gaps. Even in a venv,
  installing graphiti-core only buys the client library; with no
  backend and no LLM key it cannot ingest or answer anything.
- The Mac has Docker, but nobody can drive the Mac terminal from
  here, and standing up Neo4j plus a key plus ingest on the Mac
  would eat Saturday. Finals are Sun Nov 15, 1pm CT; internal
  done-o-clock is Sun noon. Anything that eats Saturday is too
  heavy.

So: no backend, no LLM key, no Mac terminal access, and a
48-hour deadline. The pragmatic equivalent below was built
instead. It answers the same day-to-day questions
("where is X defined", "what calls Y", "which docs mention Z")
with zero services and a 3-second index build.

## The fallback: tools/codeindex/

Stdlib-only Python. No pip installs, no services, no API keys,
no root. Works on the Linux VM and on the Macs identically.

Files:

- `tools/codeindex/index.py`: builds the index
  (`<repo>/.codeindex/index.json`). Python symbols and call edges
  come from `ast`; Swift, C/C++/Arduino, JS/TS, and shell symbols
  come from regexes; markdown headings are indexed too. Binary
  files, data dirs, venvs, `__pycache__`, and files over 512 KiB
  are skipped. The `.codeindex/` dir is self-ignoring via its own
  `.gitignore`, so no root `.gitignore` change is needed.
- `tools/codeindex/query.py`: the query CLI.
- `tools/codeindex/build_index.sh`: rebuild wrapper.
- `tools/codeindex/test_codeindex.py`: 12 tests, green.

### Setup (measured setup time: under 1 minute)

There is nothing to install. From the repo root:

```bash
bash tools/codeindex/build_index.sh
```

That is the whole setup. Re-run it after a big refactor; `docs`
and `search` queries scan files live, so they are never stale
between rebuilds, but `def` / `callers` / `callees` read the
index file.

Measured on the build tree Fri Nov 13, 10:37pm CT (COMPUTED,
from the index run itself): 225 files, 1357 symbols, 6539 call
edges, 871 headings, indexed in 2.5 s (3.0 s wall). The build
tree is the pre-staging source under `build/`; the staging repo
tree was still being assembled when this was measured, so these
numbers describe `build/`, not the final repo layout. Re-run
`build_index.sh` against the staging repo root once the tree
lands and the numbers will update themselves.

### How agents query it

Run from the repo root. `--root` points at any repo root, so the
same commands work against `build/` or the staging tree.

```bash
python3 tools/codeindex/query.py def <name>       # where is X defined?
python3 tools/codeindex/query.py callers <name>   # what calls X?
python3 tools/codeindex/query.py callees <name>   # what does X call?
python3 tools/codeindex/query.py docs <term>      # which docs mention term?
python3 tools/codeindex/query.py search <term>    # text search, code plus docs
python3 tools/codeindex/query.py file <pattern>   # files matching a substring
python3 tools/codeindex/query.py stats            # index summary
```

`--limit <n>` caps results (default 30).

### Example queries with real output

Run Fri Nov 13, 10:37pm CT against the build tree
(`--root build --index /tmp/build-index.json`). Output is
verbatim, lightly trimmed for length.

Where is the gate decision made?

```
$ query.py def decide_gate
function  decide_gate   pocketnav/python/pocketnav/gate.py:144
```

What calls it?

```
$ query.py callers decide_gate --limit 8
call  apply_gate                               pocketnav/python/pocketnav/gate.py:227
call  TestDecideGate.test_treat_within_tolerance pocketnav/python/tests/test_challenge1.py:62
call  TestDecideGate.test_hold_first_exceed     pocketnav/python/tests/test_challenge1.py:68
call  TestDecideGate.test_stop_when_growing     pocketnav/python/tests/test_challenge1.py:76
call  TestDecideGate.test_stop_two_quarantined_even_when_within_tolerance pocketnav/python/tests/test_challenge1.py:86
```

What does the gate wrapper call?

```
$ query.py callees apply_gate --limit 12
decide_gate   defined at pocketnav/python/pocketnav/gate.py:144
GateDecision  defined at pocketnav/python/pocketnav/gate.py:92
```

(Builtins such as `len` and `float` show as "(no def found)";
that is correct, they have no definition in the repo.)

Which docs mention the headline metric?

```
$ query.py docs wrong-target --limit 6
BUILD-PLAN.md:38: 2. Wrong-target rate metric, the headline. Definition: a TREAT
BUILD-PLAN.md:39: decision counts as wrong-target when the robot's actual
BUILD-PLAN.md:42: are wrong-target, measured against ground truth. Supporting
```

Where is the Challenge 1 eval driver?

```
$ query.py file run_challenge1
pocketnav/python/run_challenge1.py
```

Index summary:

```
$ query.py stats
files: 225  symbols: 1357  call edges: 6539  headings: 871  build: 2.5s
by language: markdown 76, python 65, swift 33, json 24, javascript 7,
  text 6, html 5, css 3, shell 2, xml 2, cpp 2
```

### What it answers, and what it does not

Answers well: where a symbol is defined, what calls a Python
function (exact, from `ast`), what a Python function calls, which
files or docs mention a term, which files match a name.

Limitations, stated plainly:

- Call edges exist for Python only. For other languages,
  `callers` falls back to identifier mentions (every file:line
  where the name appears outside its definition). Mentions are
  not proof of a call.
- Name-based resolution can collide: two symbols with the same
  name in different files or languages. `callees` prefers a
  definition in the caller's language, but the file:line shown
  is the best match, not a proof. Check the file before citing it.
- There is no semantic search and no natural-language question
  answering. "What does the gate do?" is a docs question; use
  `docs` and read the file. That is the gap full Graphiti would
  fill, per the upgrade path below.
- The index is a snapshot. Rebuild after refactors.

### Tests

```bash
python3 tools/codeindex/test_codeindex.py
```

12 tests, green as of Fri Nov 13, 10:36pm CT. They build a
fixture repo (Python, Arduino, markdown, plus a venv and a data
file that must be skipped) and check every query command.

## Upgrade path to full Graphiti (later, not this weekend)

When there is time after the hackathon, the upgrade is:

1. Backend: run Neo4j (or FalkorDB) on a machine the team
   controls. On a Mac with Docker: `docker run -p 7474:7474
   -p 7687:7687 -e NEO4J_AUTH=neo4j/<password> neo4j`. Keep the
   password out of the repo; pass it via env vars only.
2. LLM: set `OPENAI_API_KEY` (or point Graphiti at another
   supported LLM client) in the environment where ingest runs.
   Never commit a key.
3. Install: `python3 -m venv .venv && .venv/bin/pip install
   graphiti-core neo4j`, then add `graphiti/setup.sh` (start
   backend, check env vars) and `graphiti/ingest.py` (walk the
   repo, feed episodes to Graphiti, same skip rules as
   `tools/codeindex/index.py`: no data dirs, no venvs, no
   binaries).
4. Query: add a `graphiti/query.py` CLI with the same command
   names as codeindex (`def`, `callers`, `docs`, `search`) so
   agents switch backends without relearning commands, plus a
   natural-language `ask` command backed by Graphiti search.
5. Keep codeindex as the offline fallback. If the backend is
   down or the key is missing, agents fall back to
   `tools/codeindex/query.py` and keep working.

Do not start this upgrade during the hackathon. The fallback
above is the query path for the weekend.
