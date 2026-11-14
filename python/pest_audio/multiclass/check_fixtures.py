"""Committed check fixtures for apps/ios/pest-sound-checks (positive cases that live in git).

Two kinds, both from held-out test sources whose licence allows redistribution
(iNaturalist cc0 or cc-by, LibriSpeech CC BY 4.0), each with attribution and licence link:
  logmel  float16 log-mel of the loudest 5 s window (128 x 500), scored with score(logmelWindows:)
  pcm     a few seconds of int16 PCM at 16 or 48 kHz, classified end to end with
          classify(samples:sampleRate:) so resampling, windowing and the abstain path are covered
The first source by id whose reference result names its true class is kept: this picks check
cases, it is not a metric. Writes fixtures/, fixtures/NOTICE.md and the reference.json sections.

python check_fixtures.py --name m3   rewrites the fixture sections of reference.json in place
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np

import frontend as fe
import paths
import reference

HERE = Path(__file__).parent
CHECKS = HERE.parents[2] / 'apps/ios/pest-sound-checks'
LABELS = HERE.parents[2] / 'apps/ios/Models/PestSoundLabels.json'
REDISTRIBUTABLE = {'cc0', 'cc-by'}  # DESIGN
LICENSE_URLS = {  # iNaturalist codes map to the 4.0 deeds; LibriSpeech is CC BY 4.0
    'cc0': 'https://creativecommons.org/publicdomain/zero/1.0/',
    'cc-by': 'https://creativecommons.org/licenses/by/4.0/',
    'CC BY 4.0': 'https://creativecommons.org/licenses/by/4.0/',
}
LIBRISPEECH = 'LibriSpeech ASR corpus (Panayotov, Chen, Povey, Khudanpur 2015), www.openslr.org/12'
LOGMEL_CLASSES = ['cicada', 'cricket', 'katydid', 'grasshopper', 'coyote', 'raccoon', 'crow',
                  'starling', 'frog', 'human']  # DESIGN
PCM_CASES = [('cricket', 16000), ('starling', 48000), ('raccoon', 48000), ('coyote', 16000),
             ('human', 16000)]  # DESIGN
PCM_SECONDS = 4.0  # DESIGN


def candidates(rows, label):
    return sorted((r for r in rows if r['split'] == 'test' and r['label'] == label and
                   (r.get('license') in REDISTRIBUTABLE or r['dataset'] == 'librispeech')),
                  key=lambda r: r['source_id'])


def notice(r, file, kind):
    lic = r.get('license') or 'CC BY 4.0'
    return {'file': file, 'kind': kind, 'source_id': r['source_id'], 'license': lic,
            'license_url': LICENSE_URLS[lic], 'attribution': r.get('attribution') or LIBRISPEECH,
            'source_url': (f"https://www.inaturalist.org/observations/{r['obs_id']}" if r.get('obs_id')
                           else 'https://www.openslr.org/12' if r['dataset'] == 'librispeech' else r.get('url')),
            'changes': 'excerpted and converted (log-mel or resampled PCM)'}


def write_logmel(rows, classes, basis, logits_fn, labels, out_dir):
    import data
    out = []
    for c in LOGMEL_CLASSES:
        if c not in classes:
            continue
        for r in candidates(rows, c):
            x = data.load(r['path'])
            starts = data.eval_windows(x) if len(x) > fe.N_SAMPLES else [0]
            if not starts:
                continue
            m16 = fe.logmel_ref(data.crop(x, starts[0]).astype(np.float64), basis).astype(np.float16)
            res = reference.score_logmels([m16.astype(np.float32)], logits_fn, labels)
            if res['abstained'] or res['ranked'][0]['label'] != c:
                continue
            name = f'{c}.f16'
            m16.astype('<f2').tofile(out_dir / name)
            out.append(dict(notice(r, name, 'logmel'), true_label=c, window_start_sample_32k=int(starts[0]),
                            shape=[fe.N_MELS, fe.N_FRAMES], dtype='float16 little endian, mel band major',
                            result=res))
            break
    return out


def write_pcm(rows, classes, logits_fn, labels, out_dir):
    import data
    out = []
    for c, sr in PCM_CASES:
        if c not in classes:
            continue
        for r in candidates(rows, c):
            x32 = data.load(r['path'])
            starts = data.eval_windows(x32) if len(x32) > fe.N_SAMPLES else [0]
            if not starts:
                continue
            start_s = starts[0] / fe.SR
            raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{start_s:.3f}',
                                  '-i', str(paths.resolve(r['path'])), '-t', str(PCM_SECONDS), '-ac', '1',
                                  '-ar', str(sr), '-f', 's16le', '-'], capture_output=True, check=True).stdout
            pcm = np.frombuffer(raw, '<i2')
            if len(pcm) < sr:
                continue
            res = reference.classify(pcm.astype(np.float32) / 32768.0, sr, logits_fn, labels)
            if res['abstained'] or res['ranked'][0]['label'] != c:
                continue
            name = f'{c}_{sr // 1000}k.s16'
            pcm.tofile(out_dir / name)
            out.append(dict(notice(r, name, 'pcm'), true_label=c, sample_rate=sr, samples=int(len(pcm)),
                            start_seconds=round(start_s, 3), dtype='int16 little endian mono, scale 1/32768',
                            result=res))
            break
    return out


ABSTAIN_RATES = [16000, 48000]  # DESIGN: one below_threshold PCM case per phone rate


def write_pcm_abstain(rows, logits_fn, labels, out_dir):
    """Negative cases that must abstain with below_threshold through classify(): the first
    redistributable test source (by id, any class) whose clip the frozen rule rejects."""
    import data
    out = []
    pool = sorted((r for r in rows if r['split'] == 'test' and
                   (r.get('license') in REDISTRIBUTABLE or r['dataset'] == 'librispeech')),
                  key=lambda r: r['source_id'])
    for sr in ABSTAIN_RATES:
        for r in pool:
            if any(o['source_id'] == r['source_id'] for o in out):
                continue
            x32 = data.load(r['path'])
            starts = data.eval_windows(x32) if len(x32) > fe.N_SAMPLES else [0]
            if not starts:
                continue
            start_s = starts[0] / fe.SR
            raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{start_s:.3f}',
                                  '-i', str(paths.resolve(r['path'])), '-t', str(PCM_SECONDS), '-ac', '1',
                                  '-ar', str(sr), '-f', 's16le', '-'], capture_output=True, check=True).stdout
            pcm = np.frombuffer(raw, '<i2')
            if len(pcm) < sr:
                continue
            res = reference.classify(pcm.astype(np.float32) / 32768.0, sr, logits_fn, labels)
            if res['reason'] != 'below_threshold':
                continue
            name = f"abstain_{r['label']}_{sr // 1000}k.s16"
            pcm.tofile(out_dir / name)
            out.append(dict(notice(r, name, 'pcm'), true_label=r['label'], sample_rate=sr, samples=int(len(pcm)),
                            start_seconds=round(start_s, 3), dtype='int16 little endian mono, scale 1/32768',
                            expect='below_threshold', result=res))
            break
    return out


def write_notice(items, out_dir):
    lines = ['# Fixture notices', '',
             'Excerpts of held-out test recordings, converted (log-mel or resampled PCM) for the',
             'Mac check. Each is redistributed under its own licence:', '']
    for it in items:
        src = f" ({it['source_url']})" if it.get('source_url') else ''
        lines.append(f"- `{it['file']}`: {it['attribution']}{src}. Licence {it['license']}: "
                     f"{it['license_url']}. Changes: {it['changes']}.")
    (out_dir / 'NOTICE.md').write_text('\n'.join(lines) + '\n')


def write_all(rows, classes, basis, logits_fn, labels):
    out_dir = CHECKS / 'fixtures'
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    logmel = write_logmel(rows, classes, basis, logits_fn, labels, out_dir)
    pcm = write_pcm(rows, classes, logits_fn, labels, out_dir)
    abstain = write_pcm_abstain(rows, logits_fn, labels, out_dir)
    write_notice(logmel + pcm + abstain, out_dir)
    return logmel, pcm, abstain


def main():
    import torch
    import model as mdl
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='m3')
    ap.add_argument('--stage', default='m3')
    args = ap.parse_args()
    labels = json.loads(LABELS.read_text())
    ck = torch.load(paths.runs_dir() / args.name / 'best.pt', map_location='cpu')
    assert [c['label'] for c in labels['classes']] == ck['classes']
    net = mdl.LogitsOnly(mdl.build(len(ck['classes']), pretrained=False))
    net.net.load_state_dict(ck['state_dict'])
    net.eval()

    def logits(m):
        with torch.no_grad():
            return net(torch.tensor(m)[None, None]).numpy()[0]

    rows = json.loads((paths.runs_dir() / f'manifest_{args.stage}.json').read_text())['rows']
    logmel, pcm, abstain = write_all(rows, ck['classes'], fe.mel_basis(), logits, labels)
    ref_path = CHECKS / 'reference.json'
    ref = json.loads(ref_path.read_text())
    assert ref['model_version'] == labels['model_version']
    ref['logmel_fixtures'], ref['pcm_fixtures'], ref['pcm_abstain_fixtures'] = logmel, pcm, abstain
    ref_path.write_text(json.dumps(ref, indent=1, ensure_ascii=True) + '\n')
    print(f'logmel {len(logmel)}, pcm {len(pcm)}, abstain {len(abstain)}: '
          + ', '.join(p['file'] + ' ' + str(round(p['result']['ranked'][0]['probability'], 3)) for p in pcm + abstain))


if __name__ == '__main__':
    main()
