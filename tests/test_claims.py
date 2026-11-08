"""Tests for speaker parsing and claim extraction."""
import unittest

from claim_synth import claims as claims_mod
from claim_synth.config import Config

CFG = Config(
    speakers=("Ada",),
    concept_mapping={"onboarding": "Onboarding"},
    teaching_patterns=(r"\b(the key|the principle|the process)\b",
                       r"\b(when a customer|when you|when someone)\b",
                       r"\b(signal|framework|method)\b"),
    topic_keywords=("pricing", "renewal"),
    min_words=10,
    max_words=40,
)

LONG_BLOCK = (
    "The process starts here and we should explain it carefully to everybody involved. "
    "When a customer asks about pricing we should treat that as a signal rather than a "
    "negotiation, because the signal tells us that value has not landed yet in their view. "
    "The renewal conversation belongs later and it should follow the same framework that "
    "we use for onboarding, which keeps the method consistent across every account."
)


class SpeakerLineTests(unittest.TestCase):
    def test_hour_minute_with_text(self):
        parsed = claims_mod.parse_speaker_line("0:04 - Ada: hello there")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed, ("Ada", "hello there"))

    def test_speaker_without_text(self):
        parsed = claims_mod.parse_speaker_line("1:02 - Ada")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed, ("Ada", ""))

    def test_hour_minute_second_stamp(self):
        parsed = claims_mod.parse_speaker_line("1:02:33 - Ada: x")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed, ("Ada", "x"))

    def test_non_speaker_line_returns_none(self):
        self.assertIsNone(claims_mod.parse_speaker_line("just a continuation line"))

    def test_colon_inside_the_utterance_is_preserved(self):
        parsed = claims_mod.parse_speaker_line("0:10 - Ada: note: keep this")
        self.assertIsNotNone(parsed)
        speaker, text = parsed
        self.assertEqual(speaker, "Ada")
        self.assertEqual(text, "note: keep this")

    def test_speaker_name_containing_a_colon_splits_early(self):
        """Documented limitation: the first colon wins, so a name with a colon in it
        loses its tail. Asserted so the behaviour cannot change silently."""
        parsed = claims_mod.parse_speaker_line("0:10 - Dr: Ada: hello")
        self.assertIsNotNone(parsed)
        speaker, text = parsed
        self.assertEqual(speaker, "Dr")
        self.assertEqual(text, "Ada: hello")


class ThemeTests(unittest.TestCase):
    BRIEF = ("# Brief\n\n## Summary\nx\n\n## Key themes\n- onboarding\n- pricing\n\n"
             "## Next\n- ignored\n")

    def test_themes_are_pulled_from_the_section(self):
        self.assertEqual(claims_mod.extract_themes(self.BRIEF), ["onboarding", "pricing"])

    def test_absent_section_yields_nothing(self):
        self.assertEqual(claims_mod.extract_themes("# Brief\n- onboarding\n"), [])


class TeachingTests(unittest.TestCase):
    def test_configured_speaker_with_pattern_is_teaching(self):
        self.assertTrue(claims_mod.is_teaching("Ada", "the key is the process", CFG))

    def test_unconfigured_speaker_is_never_teaching(self):
        self.assertFalse(claims_mod.is_teaching("Ben", "the key is the process", CFG))

    def test_patternless_speech_is_not_teaching(self):
        self.assertFalse(claims_mod.is_teaching("Ada", "we had lunch at noon", CFG))

    def test_unknown_speaker_is_not_teaching(self):
        self.assertFalse(claims_mod.is_teaching(None, "the process", CFG))


class ExtractTests(unittest.TestCase):
    def test_short_turn_is_dropped(self):
        text = "0:00 - Ada: the process is short here"
        self.assertEqual(claims_mod.extract_claims(text, CFG), [])

    def test_teaching_turn_becomes_a_claim(self):
        text = ("0:00 - Ada: The process starts with a call and continues with a review "
                "of every account we hold together as a team.")
        found = claims_mod.extract_claims(text, CFG)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].speaker, "Ada")
        self.assertEqual(found[0].topic, "teaching")

    def test_unconfigured_speaker_is_filtered(self):
        text = ("0:00 - Ben: The process starts with a call and continues with a review "
                "of every account we hold together as a team.")
        self.assertEqual(claims_mod.extract_claims(text, CFG), [])

    def test_buffer_flushes_at_every_speaker_change(self):
        text = ("0:00 - Ada: The process starts with a call and continues with a review "
                "of every account we hold together as a team.\n"
                "0:30 - Ben: ok\n"
                "0:40 - Ada: When a customer asks about pricing we treat it as a signal "
                "that value has not landed yet for them.\n")
        found = claims_mod.extract_claims(text, CFG)
        self.assertEqual(len(found), 2)

    def test_long_block_is_split_at_topic_boundaries(self):
        text = "0:00 - Ada: " + LONG_BLOCK
        found = claims_mod.extract_claims(text, CFG)
        self.assertGreater(len(found), 1)
        topics = {c.topic for c in found}
        self.assertTrue(topics & {"pricing", "renewal", "general"})

    def test_claims_are_sorted_longest_first(self):
        text = ("0:00 - Ada: The process is the key thing we follow and we review it "
                "with every account on a regular basis without exception.\n"
                "0:30 - Ben: ok\n"
                "0:40 - Ada: When you see the signal, write it down before the meeting "
                "ends and keep it with the account notes.\n")
        found = claims_mod.extract_claims(text, CFG)
        self.assertGreaterEqual(len(found), 2)
        counts = [c.word_count for c in found]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_empty_transcript_yields_nothing(self):
        self.assertEqual(claims_mod.extract_claims("", CFG), [])

    def test_claim_serialises(self):
        claim = claims_mod.Claim("Ada", "the process", 2, "teaching")
        self.assertEqual(claim.as_dict()["speaker"], "Ada")


if __name__ == "__main__":
    unittest.main()
