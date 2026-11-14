"""COMPUTED/SYNTHETIC conversion and native frontend checks; no field claims."""
import unittest
import numpy as np
import export_coreml as export

class ConversionBoundaryTests(unittest.TestCase):
    def test_features_reject_invalid(self):
        for x in (np.zeros((64, 156)), np.full((64,157), np.nan), np.full((64,157), 1.1)):
            with self.assertRaises(ValueError):
                export.checked_features(x)
        self.assertEqual(export.checked_features(np.zeros((64,157))).shape, (1,1,64,157))

    def test_null_policy(self):
        for score in (0., 0.99, 1., float('nan')):
            self.assertEqual(export.operational_decision(score), "uncertain")

# Native checks deliberately use the same Float32 raw buffers as the phone recorder.
import json
import platform
import subprocess
import tempfile
from pathlib import Path
import audio_screen as screen

@unittest.skipUnless(platform.system() == 'Darwin', 'Apple Accelerate/CoreML native check requires macOS')
class NativeFrontendTests(unittest.TestCase):
    def test_swift_frontend_matches_frozen_python(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d/'params.json').write_text(json.dumps(export.frontend_parameters()))
            (d/'main.swift').write_text(r'''
import Foundation
let params = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
let frontend = try OnDeviceAudioFeatures(parameters: params)
let input = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))
var samples = [Float](repeating: 0, count: input.count / MemoryLayout<Float>.size)
_ = samples.withUnsafeMutableBytes { input.copyBytes(to: $0) }
let rate = Double(CommandLine.arguments[3])!
do {
    let features = try frontend.logmel(samples: samples, sampleRate: rate)
    try features.withUnsafeBytes { try Data($0).write(to: URL(fileURLWithPath: CommandLine.arguments[4])) }
    print("ok")
} catch let error as OnDeviceAudioError {
    print(error.reason)
}
''')
            src = export.ROOT / 'apps/ios/OnDeviceAudioFeatures.swift'
            subprocess.run(['swiftc', str(src), str(d/'main.swift'), '-o', str(d/'check')], check=True)
            t = np.arange(240000)/48000
            rng = np.random.default_rng(31)
            valid = [('tone48', (0.2*np.sin(2*np.pi*480*t)).astype(np.float32), 48000),
                     ('noise48', rng.uniform(-.2,.2, 240000).astype(np.float32), 48000),
                     ('short48', rng.uniform(-.2,.2, 48001).astype(np.float32), 48000),
                     ('crop48', rng.uniform(-.2,.2, 336003).astype(np.float32), 48000),
                     ('tone16', (0.2*np.sin(2*np.pi*480*np.arange(80000)/16000)).astype(np.float32), 16000)]
            errors = {}
            def run(y, sr):
                y.tofile(d/'raw.f32')
                return subprocess.check_output([str(d/'check'), str(d/'params.json'),
                    str(d/'raw.f32'), str(sr), str(d/'features.f32')], text=True).strip()
            for name, y, sr in valid:
                self.assertEqual(run(y,sr), 'ok', name)
                got = np.fromfile(d/'features.f32', dtype=np.float32).reshape(64,157)
                expected = screen.waveform_features(y,sr)
                errors[name] = float(np.max(np.abs(got-expected)))
                np.testing.assert_allclose(got, expected, atol=4e-4, rtol=4e-4, err_msg=name)
            invalid = [(np.array([], np.float32), 48000, 'empty'),
                       (np.zeros(48000,np.float32),48000,'silent'),
                       (np.ones(48000,np.float32),48000,'clipped'),
                       (np.full(48000,np.nan,np.float32),48000,'nonfinite_samples'),
                       (np.full(400,np.float32(.1)),48000,'too_short'),
                       (np.full(48000*30+1,np.float32(.1)),48000,'too_long'),
                       (np.full(48000,np.float32(.1)),44100,'unsupported_sample_rate'),
                       (np.full(48000,np.float32(.1)),float('nan'),'unsupported_sample_rate')]
            burst = np.zeros(48000*30,np.float32)
            burst[:48000] = .1
            invalid.append((burst,48000,'prepared_segment_silent'))
            for y,sr,reason in invalid:
                self.assertEqual(run(y,sr),reason)
            print('COMPUTED SYNTHETIC Swift/Python max feature error:', errors)

@unittest.skipUnless(platform.system() == 'Darwin', 'CoreML native check requires macOS')
class NativeModelTests(unittest.TestCase):
    def test_native_inference_keeps_frozen_abstention(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            subprocess.run(['xcrun','coremlcompiler','compile',str(export.OUTPUT),str(d)], check=True,
                           stdout=subprocess.DEVNULL)
            (d/'main.swift').write_text(r'''
import Foundation
let model = try OnDeviceAudioModel(compiledURL: URL(fileURLWithPath: CommandLine.arguments[1]))
let tone = (0..<240000).map { Float(0.2 * sin(2 * .pi * 480 * Double($0) / 48000)) }
let result = model.analyze(samples: tone, sampleRate: 48000)
assert(result.decision == "uncertain" && result.reason == "frozen_validation_threshold_unavailable")
assert(result.rawInsectScore != nil && result.rawInsectScore!.isFinite)
assert(model.analyze(samples: [Float](repeating: 0, count: 48000), sampleRate: 48000).reason == "silent")
assert(model.analyze(samples: tone, sampleRate: 48000, integrityReasons: ["input_sample_gap"]).reason == "capture_integrity_failed: input_sample_gap")
assert(OnDeviceAudioModel.operationalDecision(rawScore: 1) == "uncertain")
assert(OnDeviceAudioModel.operationalDecision(rawScore: 0) == "uncertain")
assert(OnDeviceAudioModel.operationalDecision(rawScore: .nan) == "uncertain")
let data = try JSONEncoder().encode(result)
print(String(data: data, encoding: .utf8)!)
''')
            sources = [str(export.ROOT/'apps/ios'/name) for name in
                       ('OnDeviceAudioFeatures.swift','OnDeviceAudioModel.swift')]
            subprocess.run(['swiftc'] + sources + [str(d/'main.swift'),'-o',str(d/'check')],check=True)
            output = subprocess.check_output([str(d/'check'),str(d/'InsectActivity.mlmodelc')],text=True)
            result = json.loads(output)
            loaded = screen.load_model(export.MODEL_DIR)
            y = (0.2*np.sin(2*np.pi*480*np.arange(240000)/48000)).astype(np.float32)
            expected = float(screen.model_scores(loaded, screen.waveform_features(y,48000)[None])[0])
            self.assertAlmostEqual(result['rawInsectScore'], expected, delta=2e-5)
            self.assertEqual(result['decision'],'uncertain')
            print('COMPUTED SYNTHETIC native CoreML raw score',result['rawInsectScore'],
                  'PyTorch',expected,'absolute error',abs(result['rawInsectScore']-expected))

if __name__ == "__main__":
    unittest.main()
