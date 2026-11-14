"""Export the fine-tuned model to Core ML and write the labels JSON, parity report
and Swift fixtures.

python export_coreml.py --stage m1 --name m1 --version pest-sound-m1
Outputs (inside the worktree):
  apps/ios/Models/PestSound.mlpackage       log-mel (1,1,128,500) in, logits (1,K) out
  apps/ios/Models/PestSoundLabels.json      classes, calibration, abstain rule, front end
  results/<name>_coreml.json                parity on real held-out clips, size, latency
  ../../../apps/ios/pest-sound-checks/reference.json  Python reference outputs for Swift
Raw fixture audio goes to $OPENROVER_ML_DIR/runs/fixtures (never git).
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np
import torch

import check_fixtures
import frontend as fe
import model as mdl
import paths
import reference
import taxonomy

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
PKG = ROOT / 'apps/ios/Models/PestSound.mlpackage'
LABELS = ROOT / 'apps/ios/Models/PestSoundLabels.json'
CHECKS = ROOT / 'apps/ios/pest-sound-checks'


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pkg_bytes(p):
    return sum(f.stat().st_size for f in Path(p).rglob('*') if f.is_file())


def convert(net, precision):
    import coremltools as ct
    x = torch.zeros(1, 1, fe.N_MELS, fe.N_FRAMES)
    with torch.no_grad():
        traced = torch.jit.trace(net, x)
    return ct.convert(traced, convert_to='mlprogram',
                      inputs=[ct.TensorType(name='logmel', shape=x.shape, dtype=np.float32)],
                      outputs=[ct.TensorType(name='logits', dtype=np.float32)],
                      minimum_deployment_target=ct.target.iOS17,
                      compute_precision=precision)


def synthetic_signal(kind, sr, seconds):
    """Deterministic signals reproduced exactly in Swift (pest-sound-checks/main.swift)."""
    n = int(sr * seconds)
    t = np.arange(n, dtype=np.float64) / sr
    if kind == 'tone_chirp':
        return (0.2 * np.sin(2 * np.pi * 4000 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 3 * t))).astype(np.float32)
    if kind == 'lcg_noise':
        state, out = 12345, np.empty(n, np.float32)
        for i in range(n):
            state = (1103515245 * state + 12345) % 2147483648
            out[i] = (state / 2147483648.0 - 0.5) * 0.2
        return out
    raise KeyError(kind)


def pick_fixtures(rows, classes, per_class=1):
    """First test source (sorted by source id) of each foreground class plus two backgrounds."""
    out = []
    for c in classes:
        cands = sorted([r for r in rows if r['split'] == 'test' and r['label'] == c],
                       key=lambda r: r['source_id'])
        if cands and (c not in taxonomy.BACKGROUND or c in ('rain', 'machinery')):
            out += cands[:per_class]
    return out


def headline_fields(ev):
    """Headline numbers for the labels JSON: app-window protocol when present (M3 on)."""
    if 'test_app_headline' in ev:
        h = ev['test_app_headline']
        return {'protocol': 'one app window (5 s) scored alone, rules frozen on validation, one test read',
                'test_app_accuracy_COMPUTED': h['accuracy'], 'test_app_balanced_accuracy_COMPUTED': h['balanced_accuracy'],
                'test_app_macro_f1_COMPUTED': h['macro_f1'], 'test_app_coverage_COMPUTED': h['coverage'],
                'test_app_selective_accuracy_COMPUTED': h['selective_accuracy']}
    return {'test_clean_accuracy_COMPUTED': ev['test_clean']['accuracy'],
            'test_clean_macro_f1_COMPUTED': ev['test_clean']['macro_f1']}


def decode_at(path, sr, seconds=12.0):
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(paths.resolve(path)), '-t', str(seconds),
                          '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def main():
    import coremltools as ct
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='m1')
    ap.add_argument('--name', default='m1')
    ap.add_argument('--version', default='pest-sound-m1')
    ap.add_argument('--precision', default='fp32', choices=['fp16', 'fp32'])
    args = ap.parse_args()
    torch.set_num_threads(4)
    run = paths.runs_dir() / args.name
    FIXTURES = paths.runs_dir() / 'fixtures'
    ck = torch.load(run / 'best.pt', map_location='cpu')
    cal = json.loads((run / 'calibration.json').read_text())
    ev = json.loads((HERE / f'results/{args.name}_eval.json').read_text())
    classes = ck['classes']
    net = mdl.build(len(classes), pretrained=False)
    net.load_state_dict(ck['state_dict'])
    wrapped = mdl.LogitsOnly(net).eval()
    prec = ct.precision.FLOAT16 if args.precision == 'fp16' else ct.precision.FLOAT32
    ml = convert(wrapped, prec)
    ml.short_description = 'OpenRover pest and nuisance sound classifier (listening aid, not a diagnosis)'
    ml.input_description['logmel'] = 'float32 [1,1,128,500] log-mel of one 5 s 32 kHz window; see PestSoundLabels.json'
    ml.output_description['logits'] = 'uncalibrated logits in PestSoundLabels.json class order; divide by temperature'
    ml.version = args.version
    ml.user_defined_metadata.update({'model_version': args.version, 'classes': json.dumps(classes),
                                     'temperature': repr(cal['temperature'])})
    if PKG.exists():
        shutil.rmtree(PKG)
    PKG.parent.mkdir(parents=True, exist_ok=True)
    ml.save(str(PKG))
    loaded = ct.models.MLModel(str(PKG), compute_units=ct.ComputeUnit.ALL)
    cpu = ct.models.MLModel(str(PKG), compute_units=ct.ComputeUnit.CPU_ONLY)

    labels = {
        'schema': 'openrover.pest_sound_labels/v1',
        'model_version': args.version,
        'coreml': {'resource': 'PestSound', 'input': 'logmel', 'input_shape': [1, 1, 128, 500],
                   'output': 'logits', 'precision': args.precision},
        'classes': [{'label': c, 'display_name': taxonomy.DISPLAY[c],
                     'kind': 'background' if c in taxonomy.BACKGROUND else 'animal'} for c in classes],
        'calibration': {'method': 'temperature scaling on validation (COMPUTED)',
                        'temperature': cal['temperature']},
        'abstain': {'threshold': cal['abstain_threshold'], 'target_precision': cal['target_precision'],
                    'never_name': cal.get('never_name', []), 'min_val_f1': cal.get('min_val_f1'),
                    'rule': ('abstain when the calibrated top probability is below threshold, or when the '
                             'top class is in never_name (validation F1 below min_val_f1); threshold null: '
                             'always abstain. never_name classes are removed from ranked in every result, '
                             'so they are never displayed by name, even as a secondary prediction; the '
                             'remaining probabilities are left as calibrated and then sum to less than 1'),
                    'also_abstains_on': ['input check failures',
                                                              'nonfinite model output']},
        'input': dict({k: v for k, v in fe.swift_params().items()},
                      accepted_sample_rates=[16000, 32000, 48000], min_seconds=1.0, max_seconds=30.0,
                      max_windows=reference.MAX_WINDOWS, silence_peak=1e-4,
                      windowing='non-overlapping 5 s windows from the start; clip of at most 5 s '
                                'centre zero-padded; mean of calibrated probabilities'),
        'model_card': {
            'summary': 'EfficientAT mn10_as (AudioSet pretrained MobileNetV3) fine-tuned on public '
                       'recordings (InsectSet, ESC-50, iNaturalist, LibriSpeech). Non-commercial demo use '
                       'only (most sources are CC BY-NC). Trained and tested on public recordings, not on '
                       'this team field audio; field performance UNMEASURED. A listening aid, not a pest '
                       'diagnosis or a treatment decision.',
            **headline_fields(ev),
            'unsupported': ['ant (no usable public airborne recordings)', 'rat and mouse (too few sources)',
                            'mosquito (one recording place per split at best)'],
            'details': 'python/pest_audio/multiclass/README.md',
        },
    }
    LABELS.write_text(json.dumps(labels, indent=1, ensure_ascii=True) + '\n')

    # Parity on real held-out test clips: full Python reference path versus Core ML.
    man = json.loads((paths.runs_dir() / f'manifest_{args.stage}.json').read_text())
    fixtures = pick_fixtures(man['rows'], classes)
    FIXTURES.mkdir(parents=True, exist_ok=True)
    basis = fe.mel_basis()
    max_logit, max_prob, agree, n_win = 0.0, 0.0, 0, 0
    lat = []
    ref_out = {'model_version': args.version, 'label': 'COMPUTED Python reference outputs',
               'fixtures': []}

    def torch_logits(m):
        with torch.no_grad():
            return wrapped(torch.tensor(m)[None, None]).numpy()[0]

    def coreml_logits(m, model=loaded):
        t0 = time.perf_counter()
        z = np.asarray(model.predict({'logmel': m[None, None]})['logits']).reshape(-1)
        lat.append(time.perf_counter() - t0)
        return z

    cases = [(r['source_id'], r['label'], r['path'], sr)
             for r, sr in zip(fixtures, [48000, 16000] * len(fixtures))]
    for i, (sid, lab, path, sr) in enumerate(cases):
        x = decode_at(path, sr)
        fname = f'fixture_{i:02d}_{sr}.f32'
        x.astype('<f4').tofile(FIXTURES / fname)
        for w in reference.windows_32k(x, sr):
            m = fe.logmel_ref(w, basis).astype(np.float32)
            a, b = torch_logits(m), coreml_logits(m)
            max_logit = max(max_logit, float(np.abs(a - b).max()))
            pa = np.exp(a / cal['temperature'] - (a / cal['temperature']).max())
            pb = np.exp(b / cal['temperature'] - (b / cal['temperature']).max())
            max_prob = max(max_prob, float(np.abs(pa / pa.sum() - pb / pb.sum()).max()))
            agree += int(a.argmax() == b.argmax())
            n_win += 1
        res = reference.classify(x, sr, torch_logits, labels)
        ref_out['fixtures'].append({'file': fname, 'sample_rate': sr, 'samples': int(len(x)),
                                    'true_label': lab, 'source_id': sid, 'result': res})
    probe_idx = [0, 1, 499, 500, 12345, 30000, 40000, 63999]
    for kind, sr, sec in [('tone_chirp', 48000, 7.0), ('lcg_noise', 16000, 3.0)]:
        x = synthetic_signal(kind, sr, sec)
        res = reference.classify(x, sr, torch_logits, labels)
        m0 = fe.logmel_ref(reference.windows_32k(x, sr)[0], basis).astype(np.float32).reshape(-1)
        ref_out['fixtures'].append({'synthetic': kind, 'sample_rate': sr, 'samples': int(len(x)),
                                    'true_label': None, 'result': res,
                                    'logmel_probe': {'index': probe_idx,
                                                     'value': [float(m0[i]) for i in probe_idx],
                                                     'mean': float(m0.astype(np.float64).mean())}})
    for kind, x, sr in [('too_short', np.zeros(8000, np.float32) + 0.1, 16000),
                        ('silent', np.zeros(48000, np.float32), 48000)]:
        ref_out['fixtures'].append({'synthetic': kind, 'sample_rate': sr, 'samples': int(len(x)),
                                    'true_label': None, 'result': reference.classify(x, sr, torch_logits, labels)})
    CHECKS.mkdir(parents=True, exist_ok=True)
    ref_out['logmel_fixtures'], ref_out['pcm_fixtures'], ref_out['pcm_abstain_fixtures'] = check_fixtures.write_all(
        man['rows'], classes, basis, torch_logits, labels)
    (CHECKS / 'reference.json').write_text(json.dumps(ref_out, indent=1, ensure_ascii=True) + '\n')
    m = fe.logmel_ref(reference.windows_32k(decode_at(fixtures[0]['path'], 48000), 48000)[0], basis).astype(np.float32)
    for _ in range(3):
        coreml_logits(m)
    lat_all = []
    for _ in range(20):
        t0 = time.perf_counter(); loaded.predict({'logmel': m[None, None]}); lat_all.append(time.perf_counter() - t0)
    lat_cpu = []
    for _ in range(20):
        t0 = time.perf_counter(); cpu.predict({'logmel': m[None, None]}); lat_cpu.append(time.perf_counter() - t0)
    report = {
        'label': 'COMPUTED on real held-out test clips (Mac); phone latency UNMEASURED',
        'model_version': args.version, 'precision': args.precision,
        'package_bytes': pkg_bytes(PKG), 'labels_json_bytes': LABELS.stat().st_size,
        'parity': {'clips': len(cases), 'windows': n_win,
                   'max_abs_logit_diff_coreml_vs_torch': max_logit,
                   'max_abs_calibrated_prob_diff': max_prob, 'top1_agreement': agree / n_win,
                   'reference': 'torch fp32 CPU on the same float64 reference log-mel',
                   'coreml_compute_units': 'ALL'},
        'mac_latency_ms_per_window': {'compute_all_median': 1000 * float(np.median(lat_all)),
                                      'cpu_only_median': 1000 * float(np.median(lat_cpu)),
                                      'machine': 'Apple M4 Pro, shared with other jobs'},
        'coremltools': ct.__version__, 'torch': torch.__version__,
        'labels_sha256': sha256(LABELS),
    }
    (HERE / f'results/{args.name}_coreml.json').write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
