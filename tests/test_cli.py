"""CLI tests, run in-process against a copy of the example vault."""
import contextlib
import io
import json
import pathlib
import shutil
import tempfile
import unittest

from claim_synth import cli

HERE = pathlib.Path(__file__).resolve().parent.parent


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_extract_prints_claims(self):
        code, out, _ = run(["extract", "--transcript",
                            str(HERE / "examples/vault/raw/call-01.md"),
                            "--config", str(HERE / "examples/config.json")])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertGreater(len(payload["claims"]), 0)
        self.assertEqual(payload["claims"][0]["speaker"], "Ada")

    def test_extract_can_include_themes(self):
        code, out, _ = run(["extract", "--transcript",
                            str(HERE / "examples/vault/raw/brief - call-01.md"),
                            "--config", str(HERE / "examples/config.json"), "--themes"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["themes"], ["onboarding", "pricing"])

    def test_match_reports_specificity(self):
        code, out, _ = run(["match", "--text", "our pricing discussion",
                            "--config", str(HERE / "examples/config.json")])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["best"], "Pricing")

    def test_run_processes_the_vault(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = pathlib.Path(tmp) / "vault"
            shutil.copytree(HERE / "examples/vault", vault)
            code, out, _ = run(["run", "--vault", str(vault),
                                "--config", str(HERE / "examples/config.json")])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["processed"], 1)

    def test_run_without_raw_dir_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run(["run", "--vault", tmp,
                                "--config", str(HERE / "examples/config.json")])
            self.assertEqual(code, 2)
            self.assertIn("no raw/ directory", err)

    def test_unknown_config_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = pathlib.Path(tmp) / "bad.json"
            cfg.write_text(json.dumps({"speakers": ["Ada"], "surprise": 1}))
            with self.assertRaises(ValueError):
                run(["match", "--text", "x", "--config", str(cfg)])


if __name__ == "__main__":
    unittest.main()
