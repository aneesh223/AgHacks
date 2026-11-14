"""Build the grouped split manifest, decode every source, keep supported classes.

python build_manifest.py --stage m1|m2|m3
m3 is m2 without iNaturalist files under no-derivatives licences.
Writes $OPENROVER_ML_DIR/runs/manifest_<stage>.json (paths relative to OPENROVER_ML_DIR,
never committed) and
results/split_manifest.json (ids, splits, labels only; committed and tested).
"""
import argparse
import hashlib
import json
from pathlib import Path

import data
import paths
import splits

D = Path('data')  # relative to OPENROVER_ML_DIR; manifests store relative paths
HERE = Path(__file__).parent
MIN_SECONDS = 1.0  # DESIGN: shortest recording accepted into a manifest
NO_DERIVATIVES = {'cc-by-nd', 'cc-by-nc-nd'}


def esc50():
    return splits.esc50_rows(paths.resolve(D / 'esc50/ESC-50-master/meta/esc50.csv'), D / 'esc50/ESC-50-master/audio')


def insectset32(exclude=()):
    ex = D / 'insectset32/ex'
    return splits.insectset32_rows([paths.resolve(D / 'insectset32/Orthoptera.csv'),
                                    paths.resolve(D / 'insectset32/Cicadidae.csv')],
                                   [ex / 'Orthoptera', ex / 'Cicadidae'], exclude)


def insectset66():
    return splits.insectset66_rows(paths.resolve(D / 'zenodo/InsectSet66_Train_Val_Test_Annotation.csv'),
                                   D / 'insectset66/ex')


def inat():
    p = paths.resolve(D / 'inat/inat_rows.json')
    rows = json.loads(p.read_text()) if p.exists() else []
    for r in rows:
        r['path'] = str(paths.relative(r['path']))
    return rows


def librispeech(per_speaker=4):
    """Speech for the human class and as speech noise. DESIGN: dev-clean speakers split
    75/25 train/validation by seeded hash, test-clean speakers are test; up to
    per_speaker utterances each (longest first). Grouped by speaker."""
    rows = []
    for subset, split_of in (('dev-clean', None), ('test-clean', 'test')):
        root = paths.resolve(D / 'librispeech/LibriSpeech' / subset)
        if not root.exists():
            continue
        for spk in sorted(p.name for p in root.iterdir() if p.is_dir()):
            if split_of:
                split = split_of
            else:
                split = 'validation' if int(splits._rank(spk, 0), 16) % 4 == 0 else 'train'
            files = sorted((root / spk).rglob('*.flac'), key=lambda f: (-f.stat().st_size, f.name))
            for f in files[:per_speaker]:
                rows.append(splits._row('librispeech', paths.relative(f), 'human', split, f'librispeech:{f.stem}',
                                        [f'librispeech_speaker:{spk}'], license='CC BY 4.0'))
    return rows


# Pairs the independent verifier confirmed by listening and alignment that the automatic
# search scored below its cut (one recording contained in another); merged by hand.
VERIFIER_CONFIRMED = [('insectset66:Tettigoniacantans_XC751948-dat035-007',
                       'insectset66:Tettigoniacantans_XC751933-dat040-001')]


def person_name(r):
    """Normalized recordist name: InsectSet66 contributor, or the name in an iNaturalist
    attribution string '(c) Name, some rights reserved (...)'."""
    import re
    import unicodedata
    if r['dataset'] == 'insectset66':
        raw = r.get('contributor', '')
    elif r['dataset'] == 'inaturalist':
        m = re.match(r'\(c\)\s*(.+?),\s*(some|no|all) rights', r.get('attribution', ''))
        raw = m.group(1) if m else ''
    else:
        return None
    raw = ''.join(c for c in unicodedata.normalize('NFKD', raw) if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', raw).strip().casefold() or None


def apply_dedup_and_people(rows):
    """M3 grouping: content duplicates and people who appear in both InsectSet66 and
    iNaturalist become shared group ids; components move to their most held-out split;
    exact duplicates inside a split are dropped. Returns a summary of ids and counts."""
    dd = json.loads((paths.runs_dir() / 'dedup.json').read_text())
    by_sid = {}
    for r in rows:
        by_sid.setdefault(r['source_id'], []).append(r)
    by_path = {r['path']: r for r in rows}
    pairs = [(p['a'], p['b']) for p in dd['fingerprint_pairs'] + dd['secondary_pairs']] + VERIFIER_CONFIRMED
    pairs = sorted({tuple(sorted(p)) for p in pairs if p[0] != p[1]})
    for k, (a, b) in enumerate(pairs):
        for sid in (a, b):
            for r in by_sid.get(sid, []):
                r['group_ids'].append(f'dup:{k}')
    exact = []
    for k, group in enumerate(dd['exact_group_rows']):
        present = [by_path[p] for p in group if p in by_path]
        for r in present:
            r['group_ids'].append(f'exact:{k}')
        exact.append([r['source_id'] for r in present])
    names = {}
    for r in rows:
        n = person_name(r)
        if n:
            names.setdefault(n, set()).add(r['dataset'])
    shared = {n for n, ds in names.items() if len(ds) > 1}
    for r in rows:
        if person_name(r) in shared:
            r['group_ids'].append('person:' + hashlib.sha1(person_name(r).encode()).hexdigest()[:12])
    before = {id(r): r['split'] for r in rows}
    moved = splits.merge_components(rows)
    moved_ids = sorted({r['source_id'] for r in rows if before[id(r)] != r['split']})
    kept, dropped = splits.drop_exact_duplicates(rows)
    summary = {'label': 'COMPUTED content-duplicate and person grouping applied to the M3 manifest',
               'design': dd['design'], 'duplicate_pairs': [list(p) for p in pairs],
               'exact_groups': exact, 'fingerprint_pairs': [{'a': a, 'b': b} for a, b in pairs],
               'verifier_confirmed_by_hand': [list(p) for p in VERIFIER_CONFIRMED],
               'people_in_both_insectset66_and_inaturalist': len(shared),
               'rows_moved_to_more_held_out_split': moved, 'sources_moved': moved_ids,
               'exact_duplicates_dropped': dropped}
    return kept, summary


def recordist_spans(rows):
    """Hashed recordists whose files sit in more than one split."""
    where = {}
    for r in rows:
        if r.get('recordist'):
            where.setdefault(r['recordist'], set()).add(r['split'])
    return sorted(k for k, v in where.items() if len(v) > 1)


def synthetic_rows():
    import synth
    rows = []
    for split in ('train', 'validation'):
        out = paths.data_dir() / 'synthetic' / split
        for f, kind, i in synth.write_split(split, out):
            rows.append(splits._row('synthetic', paths.relative(f), 'other_background', split,
                                    f'synthetic:{split}:{i:04d}', [], synth_kind=kind, noise_ok=False,
                                    license='generated here, no third-party rights'))
    return rows


def build(stage):
    if stage == 'm1':
        rows = esc50() + insectset32()
    else:
        r66 = insectset66()
        sp66 = {r['species'] for r in r66}
        rows = esc50() + r66 + insectset32(exclude=sp66) + inat() + librispeech()
    if stage == 'm3':
        removed = [r['source_id'] for r in rows if r.get('license') in NO_DERIVATIVES]
        rows = [r for r in rows if r.get('license') not in NO_DERIVATIVES]
    else:
        removed = []
    dedup_summary = None
    if stage == 'm3':
        rows, dedup_summary = apply_dedup_and_people(rows)
        rows += synthetic_rows()
    splits.assert_disjoint(rows)
    ok = data.decode_all([r['path'] for r in rows])
    failed = [r['source_id'] for r, o in zip(rows, ok) if o is None]
    rows = [r for r, o in zip(rows, ok) if o is not None]
    for r in rows:
        x = data.load(r['path'])
        r['seconds'] = round(len(x) / 32000, 3)
    rows = [r for r in rows if r['seconds'] >= MIN_SECONDS]
    all_counts = splits.source_counts(rows)
    keep = set(splits.supported_classes(rows))
    dropped = {k: v for k, v in all_counts.items() if k not in keep}
    rows = [r for r in rows if r['label'] in keep]
    splits.assert_disjoint(rows)
    out = {'stage': stage, 'classes': sorted(keep), 'source_counts': splits.source_counts(rows),
           'dropped_classes': dropped, 'decode_failures': failed,
           'min_sources_rule': 'DESIGN: at least 10 train, 3 validation, 3 test sources',
           'removed_no_derivatives': removed}
    paths.runs_dir().mkdir(exist_ok=True)
    (paths.runs_dir() / f'manifest_{stage}.json').write_text(json.dumps(dict(out, rows=rows), indent=1))
    slim = []
    for r in rows:
        row = {k: r[k] for k in ('source_id', 'group_ids', 'split', 'label', 'dataset')}
        name = person_name(r)
        if name:  # hashed recordist key: lets the tests report who spans splits without names
            row['recordist'] = hashlib.sha1(name.encode()).hexdigest()[:12]
        slim.append(row)
    spans = recordist_spans(slim)
    out['known_limits'] = {
        'recordists_spanning_splits': len(spans),
        'note': 'split keys do not include the recordist inside InsectSet66 (its predefined subsets); '
                'only people found in both InsectSet66 and iNaturalist are grouped'}
    (HERE / 'results').mkdir(exist_ok=True)
    if dedup_summary:
        (HERE / 'results/dedup_summary.json').write_text(json.dumps(dedup_summary, indent=1) + '\n')
    (HERE / 'results/split_manifest.json').write_text(
        json.dumps(dict(out, rows=slim), indent=0, ensure_ascii=True) + '\n')
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='m1')
    o = build(ap.parse_args().stage)
    print(json.dumps({k: o[k] for k in ('classes', 'source_counts', 'dropped_classes')}, indent=1))
    print('decode failures', len(o['decode_failures']))
