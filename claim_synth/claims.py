"""Pull methodology claims out of a speaker-labelled transcript.

A transcript is lines like ``0:04 - Speaker Name: what they said``. Two things make
this more than a filter:

  * a buffer is flushed at **every** speaker change, including speaker-to-speaker
    repeats, because a change of turn is a change of topic far more reliably than a
    pause is;
  * an over-long block is split at topic keywords, so one rambling turn becomes
    several claims rather than being discarded as an essay.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

#: ``h:mm`` or ``h:mm:ss`` followed by a dash and the speaker's turn.
_SPEAKER_LINE = re.compile(r"^(\d+:\d{2}(?::\d{2})?)\s+-\s+(.+)$")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Claim:
    speaker: str
    text: str
    word_count: int
    topic: str

    def as_dict(self) -> dict:
        return {"speaker": self.speaker, "text": self.text,
                "word_count": self.word_count, "topic": self.topic}


def parse_speaker_line(line: str):
    """Return ``(speaker, text)`` for a speaker-labelled line, else ``None``.

    The speaker/text split is the *first* colon in the remainder, which means a
    line whose speaker name itself contains a colon splits early. That is a
    documented limitation, not a silent one: the caller sees the speaker it got.
    """
    match = _SPEAKER_LINE.match(line.strip())
    if not match:
        return None
    rest = match.group(2).strip()
    colon = rest.find(":")
    if 0 < colon < len(rest) - 1:
        return rest[:colon].strip(), rest[colon + 1:].strip()
    return rest, ""


def words(text: str) -> int:
    return len(text.split())


def is_teaching(speaker: str | None, text: str, cfg) -> bool:
    """A passage is teaching when a configured speaker says something matching a
    teaching pattern. Both conditions are required: a pattern in chatter is not
    teaching, and a configured speaker talking about lunch is not teaching either."""
    if speaker not in cfg.speakers:
        return False
    return any(regex.search(text) for regex in cfg.pattern_regexes())


def split_long_block(text: str, topic_keywords, min_sentence_words: int = 10):
    """Split an over-long block at topic boundaries.

    Returns ``[(segment_text, topic)]``. Sentences shorter than
    *min_sentence_words* are dropped, since fragments carry no claim.
    """
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(text)
                 if words(s.strip()) >= min_sentence_words]
    if not sentences:
        return []
    segments = []
    current: list[str] = []
    topic: str | None = None
    for sentence in sentences:
        lowered = sentence.lower()
        new_topic = next((kw for kw in topic_keywords if kw in lowered), None)
        if new_topic and new_topic != topic and current:
            segments.append((" ".join(current), topic or "general"))
            current = [sentence]
            topic = new_topic
        else:
            current.append(sentence)
            if topic is None:
                topic = "general"
    if current:
        segments.append((" ".join(current), topic or "general"))
    return segments


def extract_claims(transcript: str, cfg) -> list[Claim]:
    """Extract teaching claims, longest first."""
    claims: list[Claim] = []
    speaker: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if not buffer or speaker is None:
            return
        combined = " ".join(buffer).strip()
        count = words(combined)
        if count < cfg.min_words:
            return
        if count <= cfg.max_words:
            if is_teaching(speaker, combined, cfg):
                claims.append(Claim(speaker, combined, count, "teaching"))
            return
        for segment, topic in split_long_block(combined, cfg.topic_keywords):
            segment_words = words(segment)
            if segment_words >= cfg.min_words and is_teaching(speaker, segment, cfg):
                claims.append(Claim(speaker, segment, segment_words, topic))

    for line in transcript.splitlines():
        parsed = parse_speaker_line(line)
        if parsed is not None:
            flush()
            buffer = []
            speaker, text = parsed
            if text:
                buffer.append(text)
            continue
        stripped = line.strip()
        if stripped:
            buffer.append(stripped)
    flush()

    claims.sort(key=lambda c: c.word_count, reverse=True)
    return claims


def extract_themes(brief_text: str) -> list[str]:
    """Pull the bullet list under ``## Key themes`` from a brief."""
    themes: list[str] = []
    in_section = False
    for line in brief_text.splitlines():
        low = line.strip().lower()
        if low.startswith("## key themes"):
            in_section = True
            continue
        if in_section:
            if line.strip().startswith("##"):
                break
            if line.strip().startswith("- "):
                themes.append(line.strip()[2:].strip())
    return themes
