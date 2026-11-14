"""Restate the frozen M3 test read from its saved outputs (no model run, no rule change).

1. Bootstrap intervals resampling source ids (edits of one recording together), replacing the
   file-row intervals first reported.
2. InsectSet66 test files split by whether the file's recordist also has files in training
   (the recordist confound the splits do not remove).
3. Test files touched by duplicate pairs from the post-training scan (dedup_v2.json) that
   cross splits: headline with them removed (empty when there are none).
python restate_m3.py   writes results/m3_restated.json
"""
import json
from pathlib import Path

import numpy as np

import build_manifest as bm
import evaluate as ev
import evaluate_app as ea
import paths

HERE = Path(__file__).parent
KEYS = ('accuracy', 'balanced_accuracy', 'macro_f1', 'coverage', 'selective_accuracy', 'n_answered')


def summary(y, p, classes, thr, never, groups):
    m = ea.full_metrics(y, p, classes, thr, never)
    out = {k: m[k] for k in KEYS}
    out['n_windows'] = int(len(y))
    out['n_source_ids'] = int(len(set(groups.tolist())))
    out['bootstrap_95_by_source_id'] = ea.bootstrap(y, p, classes, thr, never, groups=groups)
    return out


def main():
    run = paths.runs_dir() / 'm3'
    cal = json.loads((run / 'calibration.json').read_text())
    ev_json = json.loads((HERE / 'results/m3_eval.json').read_text())
    classes = ev_json['classes']
    d = np.load(run / 'test_app_outputs_m3.npz')
    logits, ws, y, ids = d['logits'], d['win_src'], d['y'], d['ids']
    T, thr = cal['temperature'], cal['abstain_threshold']
    never = [classes.index(c) for c in cal['never_name']]
    pw, yw = ev.softmax(logits / T), y[ws]
    sid_w = ids[ws]
    groups = ea.source_groups(sid_w)
    rows = json.loads((paths.runs_dir() / 'manifest_m3.json').read_text())['rows']
    test_rows = [r for r in rows if r['split'] == 'test']
    assert [r['source_id'] for r in test_rows] == ids.tolist(), 'saved outputs follow manifest order'
    out = {'label': 'COMPUTED from the saved frozen M3 test outputs; rules unchanged; app windows',
           'headline': summary(yw, pw, classes, thr, never, groups),
           'reported_before': {k: ev_json['test_app_headline'][k] for k in KEYS} |
           {'bootstrap_95_by_file_row': ev_json['test_app_headline']['bootstrap_95']}}
    # 2. InsectSet66 recordist confound.
    train_people = {bm.person_name(r) for r in rows if r['split'] == 'train'} - {None}
    file_ds = np.array([r['dataset'] for r in test_rows])[ws]
    seen = np.array([bm.person_name(r) in train_people for r in test_rows])[ws]
    is66 = file_ds == 'insectset66'
    out['insectset66_by_recordist'] = {
        'recordist_also_in_training': summary(yw[is66 & seen], pw[is66 & seen], classes, thr, never,
                                              ea.source_groups(sid_w[is66 & seen])),
        'recordist_not_in_training': summary(yw[is66 & ~seen], pw[is66 & ~seen], classes, thr, never,
                                             ea.source_groups(sid_w[is66 & ~seen])),
        'note': 'InsectSet66 test windows only; recordists matched by normalised name'}
    # 3. Post-training duplicate scan.
    split_of = {}
    for r in rows:
        split_of.setdefault(r['source_id'], set()).add(r['split'])
    later = []
    p2 = paths.runs_dir() / 'dedup_v2.json'
    if p2.exists():
        dd = json.loads(p2.read_text())
        pairs = [(x['a'], x['b']) for x in dd['fingerprint_pairs'] + dd['secondary_pairs']]
        pairs += [(g[i], g[j]) for g in dd['exact_groups'] for i in range(len(g)) for j in range(i + 1, len(g))]
        later = sorted({tuple(sorted(p)) for p in pairs if p[0] != p[1] and p[0] in split_of and p[1] in split_of
                        and split_of[p[0]] != split_of[p[1]]})
    drop = {s for p in later for s in p if 'test' in split_of[s]}
    keep = ~np.isin(sid_w, list(drop))
    out['post_training_duplicate_scan'] = {
        'design': dd['design'] if p2.exists() else None, 'cross_split_pairs': [list(p) for p in later],
        'test_source_ids_removed': sorted(drop),
        'headline_without_them': summary(yw[keep], pw[keep], classes, thr, never, ea.source_groups(sid_w[keep]))
        if drop else 'unchanged: no cross-split pair touches test'}
    (HERE / 'results/m3_restated.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({'headline': out['headline'], 'insectset66': {k: {kk: v[kk] for kk in KEYS + ('n_windows',)}
                      for k, v in out['insectset66_by_recordist'].items() if k != 'note'},
                      'later_pairs': later}, indent=1))


if __name__ == '__main__':
    main()
