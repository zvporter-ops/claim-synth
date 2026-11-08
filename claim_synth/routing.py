"""Map text to concept pages.

Two matching rules, both of which exist because the naive version was wrong:

  * **word boundaries.** A plain substring test makes ``map`` match ``mapping`` and
    ``art`` match ``partial``. Keywords are matched as whole words/phrases, with
    ``-`` and ``_`` treated as separators, so ``sign-up`` matches ``sign up``.
  * **longest key first.** When several keys match, the most specific one wins:
    ``training methods`` routes to *Training Methods*, not to *Training* because
    ``training`` appears earlier in a dict. Order in the config is irrelevant.
"""
from __future__ import annotations

import re


def _key_pattern(key: str) -> re.Pattern:
    parts = [re.escape(p) for p in re.split(r"[\s_-]+", key.strip()) if p]
    if not parts:
        return re.compile(r"(?!x)x")  # never matches
    return re.compile(r"(?<![A-Za-z0-9])" + r"[\s_-]+".join(parts) + r"(?![A-Za-z0-9])",
                      re.I)


def match_concepts(text: str, cfg) -> list[str]:
    """Return concept titles whose keywords appear in *text*, most specific first.

    A match whose span sits *inside* a longer matched key is suppressed: when
    ``training methods`` hits, the ``training`` key that it contains must not also
    route the passage to the generic page. Distinct concepts that merely co-occur
    are all returned.
    """
    spans: list[tuple[int, str, int, int]] = []
    for key, title in cfg.concept_mapping.items():
        for match in _key_pattern(key).finditer(text):
            spans.append((len(key), title, match.start(), match.end()))

    kept: list[tuple[int, str]] = []
    seen: set[str] = set()
    for length, title, start, end in spans:
        contained = any(other_len > length and other_start <= start and end <= other_end
                        for other_len, _, other_start, other_end in spans)
        if contained or title in seen:
            continue
        seen.add(title)
        kept.append((length, title))
    kept.sort(key=lambda item: item[0], reverse=True)
    return [title for _, title in kept]


def best_concept(text: str, cfg) -> str | None:
    """The single most specific concept for *text*, or ``None``."""
    matched = match_concepts(text, cfg)
    return matched[0] if matched else None
