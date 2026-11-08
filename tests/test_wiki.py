"""Tests for wiki appends: idempotency, ordering, and the dedup regression."""
import pathlib
import tempfile
import unittest

from claim_synth import wiki

PAGE = """# Onboarding

The first week decides whether the customer reaches value.

## Evidence

- an existing bullet

## Next steps

- something else
"""


class AppendTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.dir.name) / "onboarding.md"
        self.path.write_text(PAGE)

    def tearDown(self):
        self.dir.cleanup()

    def test_creates_the_section_when_absent(self):
        written = wiki.append_bullets(self.path, "Transcript support", ["first claim"])
        self.assertEqual(written, ["first claim"])
        text = self.path.read_text()
        self.assertIn("## Transcript support", text)
        self.assertIn("- first claim", text)

    def test_inserts_before_the_next_header(self):
        wiki.append_bullets(self.path, "Evidence", ["second bullet"])
        text = self.path.read_text()
        evidence = text.index("## Evidence")
        added = text.index("- second bullet")
        next_header = text.index("## Next steps")
        self.assertLess(evidence, added)
        self.assertLess(added, next_header)

    def test_second_identical_call_writes_nothing(self):
        first = wiki.append_bullets(self.path, "Evidence", ["new bullet"])
        second = wiki.append_bullets(self.path, "Evidence", ["new bullet"])
        self.assertEqual(first, ["new bullet"])
        self.assertEqual(second, [])
        self.assertEqual(self.path.read_text().count("- new bullet"), 1)

    def test_duplicate_within_one_batch_is_written_once(self):
        """Regression: the original compared bullets before stripping the '- '
        marker, so '- x' and 'x' both got through."""
        written = wiki.append_bullets(self.path, "Evidence", ["- dup", "dup", "- dup"])
        self.assertEqual(written, ["dup"])
        self.assertEqual(self.path.read_text().count("- dup"), 1)

    def test_bullet_already_present_as_plain_line_is_skipped(self):
        self.path.write_text("# P\n\nthe existing bullet\n")
        self.assertEqual(wiki.append_bullets(self.path, "S", ["the existing bullet"]), [])

    def test_empty_bullets_are_ignored(self):
        self.assertEqual(wiki.append_bullets(self.path, "S", ["", "  ", "- "]), [])

    def test_missing_file_writes_nothing(self):
        self.assertEqual(wiki.append_bullets(pathlib.Path(self.dir.name) / "nope.md",
                                             "S", ["x"]), [])

    def test_returns_normalised_text(self):
        self.assertEqual(wiki.append_bullets(self.path, "S", ["- with marker"]),
                         ["with marker"])


class NormaliseTests(unittest.TestCase):
    def test_marker_forms_are_stripped(self):
        self.assertEqual(wiki.normalise_bullet("- x"), "x")
        self.assertEqual(wiki.normalise_bullet("-x"), "x")
        self.assertEqual(wiki.normalise_bullet("  x  "), "x")

    def test_existing_bullets_collects_every_line(self):
        found = wiki.existing_bullets(PAGE)
        self.assertIn("an existing bullet", found)


class ContradictionTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.dir.name) / "page.md"

    def tearDown(self):
        self.dir.cleanup()

    def test_flags_a_new_claim_on_a_tracked_page(self):
        self.path.write_text("# P\n\nContradictions:\n- none\n\nOnboarding is week one.\n")
        warnings = wiki.scan_contradictions(self.path, "onboarding",
                                            "a new claim about a different week entirely")
        self.assertEqual(len(warnings), 1)
        self.assertIn("potential contradiction", warnings[0])

    def test_ignores_pages_without_the_marker(self):
        self.path.write_text("# P\n\nOnboarding is week one.\n")
        self.assertEqual(wiki.scan_contradictions(self.path, "onboarding",
                                                  "a new claim about something else"), [])

    def test_ignores_claims_already_present(self):
        self.path.write_text("# P\n\nContradictions:\nOnboarding is week one.\n")
        self.assertEqual(wiki.scan_contradictions(self.path, "onboarding",
                                                  "Onboarding is week one."), [])

    def test_ignores_short_claims(self):
        self.path.write_text("# P\n\nContradictions:\nOnboarding is week one.\n")
        self.assertEqual(wiki.scan_contradictions(self.path, "onboarding", "short"), [])


if __name__ == "__main__":
    unittest.main()
