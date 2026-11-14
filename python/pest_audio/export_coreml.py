"""Convert the frozen binary acoustic screen. Conversion only, never training.

DESIGN input: float32 normalized logmel (batch, channel, mel, time).
Output: raw logits, not calibrated probability or agricultural species.
Run from root: .venv/bin/python python/pest_audio/export_coreml.py
Requires optional conversion dependency coremltools==9.0 on macOS.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import audio_screen as screen

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = Path(__file__).parent / 'models/esc50_local'
OUTPUT = ROOT / 'apps/ios/Models/InsectActivity.mlpackage'


def checked_features(features):
    x = np.asarray(features, dtype=np.float32)
    if x.shape != (screen.N_MELS, screen.N_FRAMES) or not np.isfinite(x).all():
        raise ValueError('expected finite logmel of DESIGN shape (64, 157)')
    if np.any(x < 0) or np.any(x > 1):
        raise ValueError('normalized logmel outside DESIGN [0, 1]')
    return x[None, None]


def operational_decision(score):
    # ponytail: this frozen model has no valid threshold; a future model needs a new card.
    return screen.decide(score, None)


def frontend_parameters():
    import librosa
    from scipy.signal import firwin
    return {
        'schema': 'bitecount.audio_frontend/v1',
        # scipy resample_poly(up=1, down=3) default window. Float64 taps.
        'decimation_taps': firwin(61, 1/3, window=('kaiser', 5.0)).tolist(),
        'mel_weights': librosa.filters.mel(sr=16000, n_fft=512, n_mels=64,
                                         fmin=50, fmax=8000).reshape(-1).tolist(),
    }


def package_files(path):
    return {str(p.relative_to(path)): {'bytes': p.stat().st_size,
            'sha256': screen.sha256_file(p)} for p in sorted(Path(path).rglob('*')) if p.is_file()}


def export(output=OUTPUT):
    import coremltools as ct
    import torch
    loaded = screen.load_model(MODEL_DIR)
    if loaded['type'] != 'cnn' or loaded['card']['threshold'] is not None:
        raise ValueError('expected the frozen CNN with null operational threshold')
    model = loaded['cnn'].eval()
    x = torch.zeros((1, 1, screen.N_MELS, screen.N_FRAMES), dtype=torch.float32)
    with torch.no_grad():
        traced = torch.jit.trace(model, x)
    converted = ct.convert(traced, convert_to='mlprogram',
        inputs=[ct.TensorType(name='logmel', shape=x.shape, dtype=np.float32)],
        outputs=[ct.TensorType(name='logits', dtype=np.float32)],
        minimum_deployment_target=ct.target.iOS16,
        compute_precision=ct.precision.FLOAT32, compute_units=ct.ComputeUnit.CPU_ONLY)
    converted.short_description = 'Binary insect acoustic diagnostic; operational decision always uncertain'
    converted.input_description['logmel'] = 'DESIGN float32 [1,1,64,157]; frozen normalized logmel'
    converted.output_description['logits'] = 'Uncalibrated logits: background, insect_sound_present'
    converted.user_defined_metadata.update({
        'scope': screen.SCOPE, 'score_kind': screen.SCORE_KIND,
        'threshold': 'null', 'classes': json.dumps(screen.CLASS_NAMES),
        'checkpoint_sha256': loaded['card']['model_sha256'],
        'inference_card_sha256': screen.sha256_file(MODEL_DIR / 'inference.json'),
        'feature_spec': json.dumps(screen.FEATURE_SPEC, sort_keys=True),
        'frontend': json.dumps(frontend_parameters(), separators=(',', ':')),
    })
    output = Path(output)
    if output.exists():
        raise FileExistsError(f'refusing to overwrite existing package: {output}')
    output.parent.mkdir(parents=True, exist_ok=True)
    converted.save(str(output))
    report = validate(converted, loaded)
    report.update({'label': 'COMPUTED on SYNTHETIC inputs; physical phone performance UNMEASURED',
        'coremltools': ct.__version__, 'torch': torch.__version__, 'numpy': np.__version__,
        'checkpoint_sha256': loaded['card']['model_sha256'],
        'frozen_sha256': screen.sha256_file(MODEL_DIR / 'frozen.json'),
        'inference_card_sha256': screen.sha256_file(MODEL_DIR / 'inference.json'),
        'files': package_files(output), 'threshold': None,
        'policy': 'always uncertain; no validation threshold met the frozen policy'})
    report['total_bytes'] = sum(f['bytes'] for f in report['files'].values())
    return report


def validate(converted, loaded):
    import torch
    cases = {'zeros': np.zeros((64,157), np.float32),
             'ones': np.ones((64,157), np.float32),
             'seeded_noise': np.random.default_rng(120).random((64,157), dtype=np.float32),
             'tone_48k': screen.waveform_features(
                 (0.1*np.sin(2*np.pi*480*np.arange(240000)/48000)).astype(np.float32), 48000)}
    errors = {}
    for name, feature in cases.items():
        x = checked_features(feature)
        with torch.no_grad():
            expected = loaded['cnn'](torch.from_numpy(x)).numpy()
        got = np.asarray(converted.predict({'logmel': x})['logits'])
        if got.shape != expected.shape or not np.isfinite(got).all():
            raise ValueError(f'nonfinite or wrong output shape: {name}')
        errors[name] = float(np.max(np.abs(got-expected)))
        np.testing.assert_allclose(got, expected, atol=2e-5, rtol=2e-5)
    return {'coreml_vs_pytorch_max_abs_logit_error': errors,
            'design_parity_atol': 2e-5, 'design_parity_rtol': 2e-5,
            'compute_units': 'CPU_ONLY on Mac', 'cases': 'SYNTHETIC; no held-out labels read'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--report', type=Path,
        default=Path('/private/tmp/bitecount-v2/coreml/conversion.json'))
    args = parser.parse_args()
    result = export(args.output)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2, sort_keys=True))
