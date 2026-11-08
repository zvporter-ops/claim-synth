"""Tests for the processed-stem state file."""
import pathlib
import tempfile
import unittest

from claim_synth import state


class StateTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.dir.name) / ".synthesized.txt"

    def tearDown(self):
        self.dir.cleanup()

    def test_missing_file_reads_as_empty(self):
        self.assertEqual(state.load_stems(self.path), [])

    def test_save_then_load_round_trips(self):
        state.save_stems(self.path, ["a", "b"])
        self.assertEqual(state.load_stems(self.path), ["a", "b"])

    def test_duplicates_are_collapsed_on_save(self):
        state.save_stems(self.path, ["a", "a", "b", "a"])
        self.assertEqual(self.path.read_text().strip().splitlines(), ["a", "b"])

    def test_blank_lines_are_dropped(self):
        self.path.write_text("a\n\n  \nb\n")
        self.assertEqual(state.load_stems(self.path), ["a", "b"])

    def test_order_is_preserved(self):
        state.save_stems(self.path, ["z", "y", "x"])
        self.assertEqual(state.load_stems(self.path), ["z", "y", "x"])

    def test_empty_save_writes_empty_file(self):
        state.save_stems(self.path, [])
        self.assertEqual(self.path.read_text(), "")


if __name__ == "__main__":
    unittest.main()
