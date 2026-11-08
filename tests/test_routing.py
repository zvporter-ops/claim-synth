"""Tests for concept routing: word boundaries and specificity."""
import unittest

from claim_synth import routing
from claim_synth.config import Config

CFG = Config(concept_mapping={
    "map": "Maps",
    "mapping": "Mappings",
    "training": "Training",
    "training methods": "Training Methods",
    "sign up": "Sign-up",
    "pricing": "Pricing",
})


class WordBoundaryTests(unittest.TestCase):
    def test_key_does_not_match_inside_a_longer_word(self):
        self.assertEqual(routing.match_concepts("the mapping is done", CFG), ["Mappings"])

    def test_short_key_does_not_match_a_prefix(self):
        self.assertEqual(routing.match_concepts("partial results", CFG), [])

    def test_key_matches_as_a_whole_word(self):
        self.assertEqual(routing.match_concepts("the map is done", CFG), ["Maps"])

    def test_hyphen_and_underscore_are_separators(self):
        self.assertEqual(routing.match_concepts("complete the sign-up flow", CFG),
                         ["Sign-up"])
        self.assertEqual(routing.match_concepts("complete the sign_up flow", CFG),
                         ["Sign-up"])

    def test_matching_is_case_insensitive(self):
        self.assertEqual(routing.match_concepts("PRICING discussion", CFG), ["Pricing"])


class SpecificityTests(unittest.TestCase):
    def test_longest_key_wins(self):
        """'training methods' must route to Training Methods, not Training: config
        order must not decide this."""
        matched = routing.match_concepts("we use training methods weekly", CFG)
        self.assertEqual(matched[0], "Training Methods")
        self.assertNotIn("Training", matched)

    def test_best_concept_returns_the_specific_one(self):
        self.assertEqual(routing.best_concept("our training methods", CFG),
                         "Training Methods")

    def test_distinct_concepts_are_all_returned(self):
        matched = routing.match_concepts("pricing and the map", CFG)
        self.assertEqual(set(matched), {"Pricing", "Maps"})

    def test_no_match_returns_empty(self):
        self.assertEqual(routing.match_concepts("nothing relevant here", CFG), [])

    def test_best_concept_none_when_nothing_matches(self):
        self.assertIsNone(routing.best_concept("nothing relevant here", CFG))

    def test_empty_mapping_matches_nothing(self):
        self.assertEqual(routing.match_concepts("pricing", Config()), [])

    def test_empty_key_is_ignored_rather_than_matching_everything(self):
        cfg = Config(concept_mapping={"": "Everything", "pricing": "Pricing"})
        self.assertEqual(routing.match_concepts("pricing", cfg), ["Pricing"])


if __name__ == "__main__":
    unittest.main()
