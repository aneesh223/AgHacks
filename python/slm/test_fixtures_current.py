"""Review A3: the committed fixtures must equal what the current Python mirror writes."""
import json
import unittest

import write_fixtures


class FixturesCurrent(unittest.TestCase):
    def test_committed_fixtures_match_current_python(self):
        obs, guard = write_fixtures.build_fixtures()
        self.assertEqual(json.loads(write_fixtures.OUT.read_text()), obs)
        self.assertEqual(json.loads(write_fixtures.GUARD_OUT.read_text()), guard)

    def test_whitespace_cases_present(self):
        ids = {f["id"] for f in write_fixtures.build_fixtures()[0]}
        self.assertTrue({"guidance_zero_width", "guidance_file_separator", "all_zero", "close_without_second",
                         "name_instruction", "name_number"} <= ids)


if __name__ == "__main__":
    unittest.main()
