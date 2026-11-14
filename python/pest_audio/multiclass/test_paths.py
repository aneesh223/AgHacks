"""OPENROVER_ML_DIR handling and the no-personal-path rule. Run from this directory."""
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import paths

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
COMMITTED = [HERE / 'sources.json', HERE / 'results' / 'split_manifest.json',
             ROOT / 'apps/ios/Models/PestSoundLabels.json', ROOT / 'apps/ios/pest-sound-checks/reference.json']


class PathsTest(unittest.TestCase):
    def test_unset_is_a_clear_error(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, 'OPENROVER_ML_DIR is not set'):
                paths.ml_dir()

    def test_missing_directory_is_a_clear_error(self):
        with mock.patch.dict(os.environ, {paths.ENV: '/nonexistent/openrover-ml'}):
            with self.assertRaisesRegex(RuntimeError, 'not an existing directory'):
                paths.ml_dir()

    def test_relative_round_trip(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {paths.ENV: d}):
            p = Path(d) / 'data' / 'x.wav'
            self.assertEqual(paths.relative(p), Path('data/x.wav'))
            self.assertEqual(paths.resolve('data/x.wav'), p)
            self.assertEqual(paths.relative('data/x.wav'), Path('data/x.wav'))

    def test_cache_name_independent_of_ml_dir(self):
        import data
        names = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {paths.ENV: d}):
                names.append(data.cache_path(Path(d) / 'data/a.wav').name)
        self.assertEqual(names[0], names[1])


class NoPersonalPathsTest(unittest.TestCase):
    def test_sources_never_hard_code_a_home_directory(self):
        for p in sorted(HERE.rglob('*.py')) + [HERE / 'README.md']:
            if p.name == 'test_paths.py':
                continue
            self.assertIsNone(re.search(r'/Users/|/home/', p.read_text(encoding='utf-8')), str(p))

    def test_committed_json_has_no_absolute_paths(self):
        for p in COMMITTED:
            if p.exists():
                text = p.read_text(encoding='utf-8')
                self.assertNotIn('/Users/', text, str(p))
                self.assertNotIn('/private/', text, str(p))
                json.loads(text)


    def test_no_script_rebinds_the_paths_module(self):
        """A local named `paths` hides the module and breaks every later `paths.` call."""
        import ast
        here = Path(__file__).resolve().parent
        for p in sorted(here.glob('*.py')):
            tree = ast.parse(p.read_text(encoding='utf-8'))
            imports = any(isinstance(n, ast.Import) and any(a.name == 'paths' for a in n.names)
                          for n in ast.walk(tree))
            if not imports:
                continue
            rebound = [n.lineno for n in ast.walk(tree)
                       if isinstance(n, ast.Name) and n.id == 'paths' and isinstance(n.ctx, ast.Store)]
            self.assertEqual(rebound, [], f'{p.name} rebinds paths at lines {rebound}')


if __name__ == '__main__':
    unittest.main()
