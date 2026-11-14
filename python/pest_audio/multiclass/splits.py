"""Leak-free grouped splits for the pest-sound manifest.

Every row is one audio file (a source). Keys that must never span splits:
  source_id  the original recording (InsectSet unique_file or link, ESC-50 src_file,
             iNaturalist observation)
  group_ids  extra grouping keys (iNaturalist observer, InsectSet observation link)
Clips cut from one file inherit its split, so they always stay together.
"""
import csv
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

import taxonomy

SPLITS = ('train', 'validation', 'test')
ESC50_FOLDS = {1: 'train', 2: 'train', 3: 'train', 4: 'validation', 5: 'test'}  # DESIGN


def _row(dataset, path, label, split, source_id, groups=(), **extra):
    r = {'dataset': dataset, 'path': str(path), 'label': label, 'split': split,
         'source_id': source_id, 'group_ids': list(groups)}
    r.update(extra)
    return r


def _most_held_out(subsets):
    return 'test' if 'test' in subsets else 'validation' if 'validation' in subsets else 'train'


def esc50_rows(meta_csv, audio_dir):
    """Split by fold. A few freesound src_file ids occur in two folds (COMPUTED: 2 in
    ESC-50 master); those move to the most held-out split they touch."""
    raw = list(csv.DictReader(open(meta_csv, encoding='utf-8')))
    by_src = defaultdict(set)
    for r in raw:
        by_src[r['src_file']].add(ESC50_FOLDS[int(r['fold'])])
    rows = []
    for r in raw:
        rows.append(_row('esc50', Path(audio_dir) / r['filename'],
                         taxonomy.esc50_class(r['category']), _most_held_out(by_src[r['src_file']]),
                         f"esc50:{r['src_file']}", esc50_category=r['category'], fold=int(r['fold']),
                         license='per clip, see ESC-50 LICENSE (CC BY-NC 3.0 or CC0/CC BY)'))
    return rows


def insectset66_rows(annotation_csv, audio_dir):
    """Predefined subsets, but an observation link that spans subsets is a leak:
    move all its files to the most held-out subset it touches (test, then validation)."""
    raw = list(csv.DictReader(open(annotation_csv, encoding='utf-8-sig')))
    by_link = defaultdict(set)
    for r in raw:
        by_link[r['link']].add(r['subset'])
    rows = []
    for r in raw:
        split = _most_held_out(by_link[r['link']])
        rows.append(_row('insectset66', Path(audio_dir) / r['file_name'],
                         taxonomy.insect_class(r['species']), split,
                         f"insectset66:{r['unique_file']}", [f"link:{r['link']}"],
                         species=r['species'], contributor=r['contributor'],
                         link=r['link'], original_subset=r['subset'],
                         license='CC BY 4.0 (Zenodo record); README states CC BY-SA 4.0'))
    return rows


def insectset32_rows(csvs, audio_dirs, exclude_species=()):
    rows = []
    for c, d in zip(csvs, audio_dirs):
        for r in csv.DictReader(open(c, encoding='utf-8-sig')):
            if r['species'] in exclude_species:
                continue
            rows.append(_row('insectset32', Path(d) / r['species'] / r['file_name'],
                             taxonomy.insect_class(r['species']), r['data_set'],
                             f"insectset32:{r['original_file_name']}",
                             species=r['species'], license='CC BY 4.0'))
    return rows


def _rank(key, seed):
    return hashlib.sha256(f'{seed}:{key}'.encode()).hexdigest()


def assign_observer_splits(rows, seed=0, fractions=(0.6, 0.2, 0.2)):
    """iNaturalist: one observer belongs to exactly one split across all classes.
    Greedy per class (smallest class first), observers in seeded hash order, filling
    test, then validation, then train by source count. Mutates and returns rows."""
    assigned = {}
    by_class = defaultdict(list)
    for r in rows:
        by_class[r['label']].append(r)
    for label in sorted(by_class, key=lambda k: len(by_class[k])):
        members = by_class[label]
        counts = Counter(r['observer'] for r in members)
        total = len(members)
        target = {'test': fractions[2] * total, 'validation': fractions[1] * total}
        have = Counter()
        for r in members:
            if r['observer'] in assigned:
                have[assigned[r['observer']]] += 1
        for obs in sorted(counts, key=lambda o: _rank(o, seed)):
            if obs in assigned:
                continue
            if have['test'] < target['test']:
                s = 'test'
            elif have['validation'] < target['validation']:
                s = 'validation'
            else:
                s = 'train'
            assigned[obs] = s
            have[s] += counts[obs]
    for r in rows:
        r['split'] = assigned[r['observer']]
    return rows


def leaks(rows):
    """Return every key (source_id or group id) that appears in more than one split."""
    where = defaultdict(set)
    for r in rows:
        where[r['source_id']].add(r['split'])
        for g in r.get('group_ids', ()):
            where[g].add(r['split'])
    return {k: sorted(v) for k, v in where.items() if len(v) > 1}


def assert_disjoint(rows):
    bad = leaks(rows)
    if bad:
        raise AssertionError(f'{len(bad)} keys span splits, e.g. {list(bad.items())[:3]}')
    for r in rows:
        if r['split'] not in SPLITS:
            raise AssertionError(f"bad split {r['split']}")


def source_counts(rows):
    """Distinct source_id per class per split."""
    seen = defaultdict(set)
    for r in rows:
        seen[(r['label'], r['split'])].add(r['source_id'])
    out = defaultdict(dict)
    for (label, split), ids in seen.items():
        out[label][split] = len(ids)
    return {k: {s: v.get(s, 0) for s in SPLITS} for k, v in sorted(out.items())}


def supported_classes(rows, min_sources=(10, 3, 3)):
    """DESIGN: a class ships only with at least min_sources distinct sources per split."""
    counts = source_counts(rows)
    return sorted(k for k, v in counts.items()
                  if all(v[s] >= m for s, m in zip(SPLITS, min_sources)))


def merge_components(rows):
    """Rows that share any key (source_id or a group id, including content-duplicate and
    person groups) form one component; every row of a component moves to the most held-out
    split any member has. Mutates rows; returns how many rows changed split."""
    parent = {}

    def find(k):
        while parent.setdefault(k, k) != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for r in rows:
        keys = [r['source_id']] + list(r.get('group_ids', ()))
        for k in keys[1:]:
            ra, rb = find(keys[0]), find(k)
            if ra != rb:
                parent[ra] = rb
    comp = defaultdict(set)
    for r in rows:
        comp[find(r['source_id'])].add(r['split'])
    moved = 0
    for r in rows:
        s = _most_held_out(comp[find(r['source_id'])])
        if s != r['split']:
            r['split'] = s
            moved += 1
    return moved


def drop_exact_duplicates(rows):
    """Keep the first row (by source id) of each exact:<n> group; return (kept, dropped ids)."""
    seen, kept, dropped = set(), [], []
    for r in sorted(rows, key=lambda r: r['source_id']):
        ex = [g for g in r.get('group_ids', ()) if g.startswith('exact:')]
        if ex and ex[0] in seen:
            dropped.append(r['source_id'])
            continue
        seen.update(ex)
        kept.append(r)
    order = {id(r): i for i, r in enumerate(rows)}
    return sorted(kept, key=lambda r: order[id(r)]), dropped
