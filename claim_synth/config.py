"""Configuration: who counts as an authoritative speaker, and which words map where.

Everything domain-specific lives here rather than in the code. A mapping is a plain
``keyword -> concept title`` dict, so the same engine works for any corpus.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Config:
    #: Speakers whose long-form speech is treated as teaching, not chatter.
    speakers: tuple = ()
    #: keyword -> concept page title.
    concept_mapping: dict = field(default_factory=dict)
    #: Regexes that mark a passage as methodology rather than conversation.
    teaching_patterns: tuple = ()
    #: Topic keywords used to split an over-long block into claims.
    topic_keywords: tuple = ()
    min_words: int = 40
    max_words: int = 400
    max_claims_per_concept: int = 8
    section_header: str = "Transcript support"
    #: Section marker whose presence enables contradiction scanning on a page.
    contradiction_marker: str = "contradictions:"

    def pattern_regexes(self):
        return [re.compile(p, re.I) for p in self.teaching_patterns]


def load_config(path: str | Path) -> Config:
    """Read a JSON config. Unknown keys are rejected rather than silently ignored."""
    data = json.loads(Path(path).read_text())
    known = set(Config.__dataclass_fields__)
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"unknown config keys: {sorted(unknown)}")
    return Config(
        speakers=tuple(data.get("speakers", ())),
        concept_mapping=dict(data.get("concept_mapping", {})),
        teaching_patterns=tuple(data.get("teaching_patterns", ())),
        topic_keywords=tuple(data.get("topic_keywords", ())),
        min_words=int(data.get("min_words", 40)),
        max_words=int(data.get("max_words", 400)),
        max_claims_per_concept=int(data.get("max_claims_per_concept", 8)),
        section_header=data.get("section_header", "Transcript support"),
        contradiction_marker=data.get("contradiction_marker", "contradictions:"),
    )
