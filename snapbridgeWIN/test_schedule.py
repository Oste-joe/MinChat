import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import schedule


class ScheduleTests(unittest.TestCase):
    def test_json_reader_accepts_utf8_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.json").write_text(
                '\ufeff{"dry_run": false}', encoding="utf-8")
            with patch.object(schedule, "ROOT", root):
                self.assertEqual(schedule.config()["dry_run"], False)

    def test_dry_run_does_not_block_live_send_later_that_day(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "schedule.json").write_text(
                json.dumps({"time": "00:00", "jitter": 0}), encoding="utf-8")
            (root / "config.json").write_text(
                json.dumps({"dry_run": True}), encoding="utf-8")
            with patch.object(schedule, "ROOT", root):
                schedule.mark_dry_run()
                self.assertFalse(schedule.due())
                (root / "config.json").write_text(
                    json.dumps({"dry_run": False}), encoding="utf-8")
                self.assertTrue(schedule.due())


if __name__ == "__main__":
    unittest.main()
