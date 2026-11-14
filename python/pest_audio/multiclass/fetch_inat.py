"""Fetch licensed iNaturalist sound observations for the vertebrate and North American
insect classes, politely.

DESIGN manners: one API request per second at most, at most four parallel media
downloads, exponential backoff on 429 or 5xx, generic User-Agent, research grade
only, skip sounds without a license code (all rights reserved), at most
PER_OBSERVER observations per observer per query, newest first, skip media over 20 MB,
skip observations already inside InsectSet66.

python fetch_inat.py            fetch and write data/inat/inat_rows.json
python fetch_inat.py --count    only count rodent observations and observers (no audio)
"""
import argparse
import csv
import hashlib
import json
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

import paths
import splits



def out_dir():
    return paths.data_dir() / 'inat'

UA = {'User-Agent': 'pest-audio-research/0.1'}
API = 'https://api.inaturalist.org/v1/observations'
PER_OBSERVER = 10  # DESIGN
MAX_BYTES = 20 * 1024 * 1024  # DESIGN
SEED = 0  # DESIGN observer split seed

# (query key, class, cap on observations, extra params)
QUERIES = [
    ('Procyon lotor', 'raccoon', 300, {}),
    ('Canis latrans', 'coyote', 300, {}),
    ('Corvus brachyrhynchos', 'crow', 250, {}),
    ('Sturnus vulgaris', 'starling', 250, {}),
    ('Agelaius phoeniceus', 'blackbird', 250, {}),
    ('Odocoileus virginianus', 'deer', 160, {}),
    ('Sus scrofa', 'wild_boar', 120, {}),
    ('taxon_id:20979', 'frog', 300, {'place_id': 1}),
    ('taxon_id:50186', 'cicada', 250, {'place_id': 1}),
    ('taxon_id:52884', 'cricket', 250, {'place_id': 1}),
    ('taxon_id:48124', 'katydid', 250, {'place_id': 1}),
    ('taxon_id:47649', 'grasshopper', 150, {'place_id': 1}),
    ('Turdus migratorius', 'other_bird', 40, {}),
    ('Cardinalis cardinalis', 'other_bird', 40, {}),
    ('Melospiza melodia', 'other_bird', 40, {}),
    ('Passer domesticus', 'other_bird', 40, {}),
    ('Zenaida macroura', 'other_bird', 40, {}),
    ('Sturnella magna', 'other_bird', 40, {}),
    ('Charadrius vociferus', 'other_bird', 40, {}),
]

_last = [0.0]


def api_get(params):
    for attempt in range(8):
        wait = 1.05 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        r = requests.get(API, params=params, headers=UA, timeout=60)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(120, 5 * 2 ** attempt))
            continue
        r.raise_for_status()
    raise RuntimeError('API kept failing')


def clean(s):
    return re.sub('[' + chr(0x2013) + chr(0x2014) + ']', '-', s or '')


def query_params(key, extra):
    p = {'sounds': 'true', 'quality_grade': 'research', 'per_page': 200,
         'order_by': 'created_at', 'order': 'desc'}
    if key.startswith('taxon_id:'):
        p['taxon_id'] = key.split(':')[1]
    else:
        p['taxon_name'] = key
    p.update(extra)
    return p


def candidates(key, cap, extra, exclude_obs):
    out, per_user, page = [], {}, 1
    while len(out) < cap and page <= 10:
        res = api_get(dict(query_params(key, extra), page=page))
        if not res['results']:
            break
        for o in res['results']:
            if o['id'] in exclude_obs:
                continue
            uid = (o.get('user') or {}).get('id')
            snd = next((s for s in o.get('sounds') or [] if s.get('license_code') and s.get('file_url')), None)
            if uid is None or snd is None or per_user.get(uid, 0) >= PER_OBSERVER:
                continue
            per_user[uid] = per_user.get(uid, 0) + 1
            out.append({'obs_id': o['id'], 'observer_id': uid, 'sound_id': snd['id'],
                        'file_url': snd['file_url'], 'license_code': snd['license_code'],
                        'attribution': clean(snd.get('attribution')),
                        'taxon': (o.get('taxon') or {}).get('name'), 'query': key})
            if len(out) >= cap:
                break
        page += 1
    return out


def download(c):
    ext = Path(urllib.parse.urlparse(c['file_url']).path).suffix or '.audio'
    dest = out_dir() / 'audio' / f"{c['obs_id']}_{c['sound_id']}{ext}"
    if dest.exists():
        return dest
    for attempt in range(6):
        try:
            with requests.get(c['file_url'], headers=UA, timeout=120, stream=True) as r:
                if r.status_code == 429 or r.status_code >= 500:
                    time.sleep(min(120, 5 * 2 ** attempt))
                    continue
                if r.status_code != 200:
                    return None
                if int(r.headers.get('Content-Length') or 0) > MAX_BYTES:
                    return None
                buf, n = [], 0
                for chunk in r.iter_content(1 << 16):
                    n += len(chunk)
                    if n > MAX_BYTES:
                        return None
                    buf.append(chunk)
            tmp = dest.with_suffix(dest.suffix + '.part')
            tmp.write_bytes(b''.join(buf))
            tmp.rename(dest)
            return dest
        except requests.RequestException:
            time.sleep(5 * 2 ** attempt)
    return None


def insectset66_obs():
    p = paths.data_dir() / 'zenodo/InsectSet66_Train_Val_Test_Annotation.csv'
    ids = set()
    for r in csv.DictReader(open(p, encoding='utf-8-sig')):
        m = re.search(r'inaturalist.org/observations/(\d+)', r['link'])
        if m:
            ids.add(int(m.group(1)))
    return ids


def count_rodents():
    out = {}
    for key in ['Rattus', 'Mus musculus', 'taxon_id:43698']:
        for grade in ['research', 'any']:
            p = query_params(key, {})
            if grade == 'any':
                p.pop('quality_grade')
            obs, users, page = 0, set(), 1
            while page <= 5:
                res = api_get(dict(p, page=page))
                for o in res['results']:
                    if any(s.get('license_code') for s in o.get('sounds') or []):
                        obs += 1
                        users.add((o.get('user') or {}).get('id'))
                if len(res['results']) < 200:
                    break
                page += 1
            out[f'{key} ({grade})'] = {'total_with_sound': res['total_results'],
                                       'licensed_observations_seen': obs, 'observers': len(users),
                                       'pages_scanned': page}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--count', action='store_true')
    args = ap.parse_args()
    OUT = out_dir()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.count:
        c = count_rodents()
        (OUT / 'rodent_counts.json').write_text(json.dumps(c, indent=1))
        print(json.dumps(c, indent=1))
        return
    (OUT / 'audio').mkdir(exist_ok=True)
    exclude = insectset66_obs()
    cands, seen = [], set()
    for key, label, cap, extra in QUERIES:
        got = [c for c in candidates(key, cap, extra, exclude) if c['obs_id'] not in seen]
        for c in got:
            c['label'] = label
            seen.add(c['obs_id'])
        cands += got
        print(f'{key} -> {label}: {len(got)} candidates', flush=True)
        (OUT / 'candidates.json').write_text(json.dumps(cands, indent=0))
    with ThreadPoolExecutor(4) as ex:
        downloaded = list(ex.map(download, cands))
    rows = []
    for c, p in zip(cands, downloaded):
        if p is None:
            continue
        rows.append({'dataset': 'inaturalist', 'path': str(paths.relative(p)), 'label': c['label'], 'split': None,
                     'source_id': f"inat:{c['obs_id']}", 'observer': f"inat_user:{c['observer_id']}",
                     'group_ids': [f"inat_user:{c['observer_id']}"],
                     'obs_id': c['obs_id'], 'sound_id': c['sound_id'], 'taxon': c['taxon'],
                     'license': c['license_code'], 'attribution': c['attribution'],
                     'url': c['file_url'], 'bytes': p.stat().st_size,
                     'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    splits.assign_observer_splits(rows, seed=SEED)
    splits.assert_disjoint(rows)
    (OUT / 'inat_rows.json').write_text(json.dumps(rows, indent=0))
    print(json.dumps(splits.source_counts(rows), indent=1))
    print('bytes', sum(r['bytes'] for r in rows))


if __name__ == '__main__':
    main()
