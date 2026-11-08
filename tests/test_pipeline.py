"""End-to-end tests of the pipeline against the example vault."""
import pathlib
import shutil
import tempfile
import unittest

from claim_synth import pipeline
from claim_synth.config import load_config

HERE = pathlib.Path(__file__).resolve().parent.parent


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.vault = pathlib.Path(self.dir.name) / "vault"
        shutil.copytree(HERE / "examples/vault", self.vault)
        self.cfg = load_config(HERE / "examples/config.json")

    def tearDown(self):
        self.dir.cleanup()

    def test_run_updates_both_concepts(self):
        summary = pipeline.run(self.vault, self.cfg, limit=5)
        self.assertEqual(summary["processed"], 1)
        result = summary["results"][0]
        self.assertEqual(result["status"], "ok")
        self.assertIn("onboarding.md", result["updated_concepts"])
        self.assertIn("pricing.md", result["updated_concepts"])
        self.assertGreater(result["claims_extracted"], 0)

    def test_claims_land_on_the_page(self):
        pipeline.run(self.vault, self.cfg, limit=5)
        onboarding = (self.vault / "wiki/concepts/onboarding.md").read_text()
        self.assertIn("## Transcript support", onboarding)
        self.assertIn("call-01", onboarding)

    def test_state_records_the_stem(self):
        pipeline.run(self.vault, self.cfg, limit=5)
        recorded = (self.vault / "wiki/.synthesized.txt").read_text().strip()
        self.assertEqual(recorded, "call-01")

    def test_second_run_is_a_no_op(self):
        pipeline.run(self.vault, self.cfg, limit=5)
        before = (self.vault / "wiki/concepts/onboarding.md").read_text()
        summary = pipeline.run(self.vault, self.cfg, limit=5)
        self.assertEqual(summary["processed"], 0)
        self.assertEqual(summary["remaining"], 0)
        self.assertEqual((self.vault / "wiki/concepts/onboarding.md").read_text(), before)

    def test_force_reprocesses_without_duplicating(self):
        pipeline.run(self.vault, self.cfg, limit=5)
        before = (self.vault / "wiki/concepts/onboarding.md").read_text()
        summary = pipeline.run(self.vault, self.cfg, limit=5, force=True)
        self.assertEqual(summary["processed"], 1)
        self.assertEqual((self.vault / "wiki/concepts/onboarding.md").read_text(), before)

    def test_target_processes_only_that_stem(self):
        summary = pipeline.run(self.vault, self.cfg, target="call-01")
        self.assertEqual(summary["processed"], 1)
        self.assertEqual(summary["remaining"], 0)

    def test_unknown_target_processes_nothing(self):
        summary = pipeline.run(self.vault, self.cfg, target="nope")
        self.assertEqual(summary["processed"], 0)

    def test_missing_brief_is_skipped_not_fatal(self):
        (self.vault / "raw/brief - call-01.md").unlink()
        summary = pipeline.run(self.vault, self.cfg, limit=5)
        self.assertEqual(summary["processed"], 0)

    def test_log_is_appended(self):
        pipeline.run(self.vault, self.cfg, limit=5)
        log = (self.vault / "wiki/synthesis-log.md").read_text()
        self.assertIn("synthesise | call-01", log)
        self.assertIn("Status: ok", log)

    def test_contradiction_scan_fires_on_a_tracked_page(self):
        summary = pipeline.run(self.vault, self.cfg, limit=5)
        self.assertTrue(summary["results"][0]["contradictions"])

    def test_transcript_variants_are_found(self):
        raw = self.vault / "raw"
        (raw / "call-01.md").rename(raw / "call_01.md")
        (raw / "brief - call-01.md").rename(raw / "brief - call_01.md")
        summary = pipeline.run(self.vault, self.cfg, limit=5)
        self.assertEqual(summary["processed"], 1)


if __name__ == "__main__":
    unittest.main()
