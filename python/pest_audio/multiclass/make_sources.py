"""Write sources.json: every downloaded archive or file with URL, bytes, SHA256, license,
plus one row per iNaturalist file. python make_sources.py"""
import hashlib
import json
from pathlib import Path

import paths

D = Path('data')  # relative to OPENROVER_ML_DIR
HERE = Path(__file__).parent

ARCHIVES = [
    (D / 'esc50/ESC-50-master.zip', 'https://github.com/karoldvl/ESC-50/archive/master.zip',
     'ESC-50 (Piczak 2015); clips CC BY-NC 3.0 overall, individual clip licenses in meta (CC0, CC BY, CC BY-NC)'),
    (D / 'insectset32/Orthoptera.zip', 'https://zenodo.org/api/records/7072196/files/Orthoptera.zip/content', 'CC BY 4.0'),
    (D / 'insectset32/Cicadidae.zip', 'https://zenodo.org/api/records/7072196/files/Cicadidae.zip/content', 'CC BY 4.0'),
    (D / 'insectset32/Orthoptera.csv', 'https://zenodo.org/api/records/7072196/files/Orthoptera.csv/content', 'CC BY 4.0'),
    (D / 'insectset32/Cicadidae.csv', 'https://zenodo.org/api/records/7072196/files/Cicadidae.csv/content', 'CC BY 4.0'),
    (D / 'insectset32/README.txt', 'https://zenodo.org/api/records/7072196/files/README.txt/content', 'CC BY 4.0'),
    (D / 'insectset66/InsectSet66_Train_Val_Test.zip',
     'https://zenodo.org/api/records/8252141/files/InsectSet66_Train_Val_Test.zip/content',
     'Zenodo record lists CC BY 4.0; README text says CC BY-SA 4.0 (treat as CC BY-SA 4.0); copyright held by recordists'),
    (D / 'zenodo/InsectSet66_Train_Val_Test_Annotation.csv',
     'https://zenodo.org/api/records/8252141/files/InsectSet66_Train_Val_Test_Annotation.csv/content', 'as above'),
    (D / 'zenodo/InsectSet47_Train_Val_Test_Annotation.csv',
     'https://zenodo.org/api/records/8252141/files/InsectSet47_Train_Val_Test_Annotation.csv/content', 'as above'),
    (D / 'zenodo/README.txt', 'https://zenodo.org/api/records/8252141/files/README.txt/content', 'as above'),
    (Path('runs/weights/mn10_as_mAP_471.pt'),
     'https://github.com/fschmid56/EfficientAT/releases/download/v0.0.1/mn10_as_mAP_471.pt',
     'EfficientAT repository MIT; weights released in the same repository with no separate terms; '
     'pretrained on AudioSet (labels CC BY 4.0, audio from YouTube)'),
    (D / 'humbugdb/neurips_2021_zenodo_0_0_1.csv',
     'https://zenodo.org/api/records/4904800/files/neurips_2021_zenodo_0_0_1.csv/content',
     'CC BY 4.0 (HumBugDB metadata only; audio not used)'),
    (D / 'librispeech/dev-clean.tar.gz', 'https://www.openslr.org/resources/12/dev-clean.tar.gz', 'CC BY 4.0'),
    (D / 'librispeech/test-clean.tar.gz', 'https://www.openslr.org/resources/12/test-clean.tar.gz', 'CC BY 4.0'),
]


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    old = {}
    out_path = HERE / 'sources.json'
    if out_path.exists():
        old = {a['url']: a for a in json.loads(out_path.read_text())['archives']}
    archives = []
    for rel, url, lic in ARCHIVES:
        p = paths.resolve(rel)
        if not p.exists():
            continue
        size = p.stat().st_size
        prev = old.get(url)
        digest = prev['sha256'] if prev and prev['bytes'] == size else sha256(p)
        archives.append({'file': p.name, 'url': url, 'bytes': size, 'sha256': digest, 'license': lic})
    inat = []
    rows_path = paths.resolve(D / 'inat/inat_rows.json')
    shipped = paths.runs_dir() / 'manifest_m3.json'
    used = {r['source_id']: r['split'] for r in json.loads(shipped.read_text())['rows']} if shipped.exists() else None
    if rows_path.exists():
        for r in json.loads(rows_path.read_text()):
            inat.append({'observation_id': r['obs_id'], 'sound_id': r['sound_id'], 'url': r['url'],
                         'bytes': r['bytes'], 'sha256': r['sha256'], 'license_code': r['license'],
                         'attribution': r['attribution'], 'taxon': r['taxon'], 'class': r['label'],
                         'split': (used or {}).get(f"inat:{r['obs_id']}", r['split']),
                         'used_in_shipped_model': None if used is None else f"inat:{r['obs_id']}" in used})
    discarded = {'file': 'humbugdb_neurips_2021_4.zip (partial, deleted unused)',
                 'url': 'https://zenodo.org/api/records/4904800/files/humbugdb_neurips_2021_4.zip/content',
                 'bytes': 577515520, 'license': 'CC BY 4.0',
                 'reason': 'mosquito clips come from only 6 recording places, so a held-out test would be one place; dropped'}
    total = sum(a['bytes'] for a in archives) + sum(r['bytes'] for r in inat) + discarded['bytes']
    doc = {'label': 'COMPUTED byte counts and hashes of files on disk',
           'total_bytes_downloaded': total, 'archives': archives,
           'inaturalist': {'api': 'https://api.inaturalist.org/v1/observations', 'files': inat},
           'downloaded_and_discarded': [discarded],
           'not_downloaded': {
               'InsectSet47 zip': 'skipped: InsectSet66 contains it (2263 of 2266 files by name)',
               'InsectSet459': 'skipped: 83.7 GB',
               'USDA Bug Bytes': 'not refetched: 12 airborne USDA files already in the main checkout are too few and mostly substrate-borne; not used',
               'HumBugDB parts 1 to 3': 'skipped, see downloaded_and_discarded'},
           'reused_local': 'none; the 400-clip ESC subset in the main checkout was superseded by full ESC-50'}
    out_path.write_text(json.dumps(doc, indent=1, ensure_ascii=True) + '\n')
    print('total bytes', total, 'archives', len(archives), 'inat files', len(inat))


if __name__ == '__main__':
    main()
