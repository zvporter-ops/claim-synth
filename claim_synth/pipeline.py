"""Route claims and themes from a transcript into concept pages.

Layout assumed (all configurable through the ``vault`` argument):

    vault/raw/call-01.md            transcript, speaker-labelled
    vault/raw/brief - call-01.md    brief, with a ``## Key themes`` list
    vault/wiki/concepts/*.md        concept pages, one per file
    vault/wiki/.synthesized.txt     processed stems, in order
    vault/wiki/synthesis-log.md     append-only run log
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from . import claims as claims_mod
from . import routing, state, wiki


def transcript_paths(vault: Path, stem: str) -> list[Path]:
    """Candidate transcript paths for a stem.

    Stems come from real call titles and carry ``:`` and spaces, so the underscore
    variants are tried as well as the literal name.
    """
    raw = vault / "raw"
    return [raw / f"{stem}.md", raw / f"{stem.replace(':', '_')}.md",
            raw / f"{stem.replace(' ', '_')}.md", raw / f"{stem}.txt",
            raw / f"{stem.replace(':', '_')}.txt", raw / f"{stem.replace(' ', '_')}.txt"]


def find_transcript(vault: Path, stem: str) -> Path | None:
    return next((p for p in transcript_paths(vault, stem) if p.exists()), None)


def find_brief(vault: Path, stem: str) -> Path | None:
    raw = vault / "raw"
    for candidate in (raw / f"brief - {stem}.md",
                      raw / f"brief - {stem.replace(':', '_')}.md",
                      raw / f"brief - {stem.replace(' ', '_')}.md"):
        if candidate.exists():
            return candidate
    return None


def _page_matches(title: str, matched) -> bool:
    """Concept titles come capitalised from the config; page stems are filenames, so
    the comparison has to be case-insensitive or nothing ever routes."""
    lowered = title.lower()
    return any(m.lower() == lowered for m in matched)


def synthesise_one(vault: Path, stem: str, cfg) -> dict:
    """Process one transcript. Returns a summary dict; never raises on missing input."""
    brief = find_brief(vault, stem)
    transcript = find_transcript(vault, stem)
    if brief is None or transcript is None:
        return {"status": "skip", "transcript": stem,
                "reason": "missing source or brief"}

    themes = claims_mod.extract_themes(wiki.read_text(brief))
    extracted = claims_mod.extract_claims(wiki.read_text(transcript), cfg)
    if not themes and not extracted:
        return {"status": "skip", "transcript": stem, "reason": "empty claims/themes"}

    concepts_dir = vault / "wiki" / "concepts"
    concept_pages = sorted(concepts_dir.glob("*.md")) if concepts_dir.is_dir() else []
    label = transcript.stem
    updated: dict[str, list[str]] = {}
    contradictions: list[str] = []

    for theme in themes:
        if len(theme) < 3:
            continue
        for page in concept_pages:
            title = page.stem.replace("-", " ").replace("_", " ")
            if not _page_matches(title, routing.match_concepts(theme, cfg)):
                continue
            bullets = [f"({label}) {theme}"]
            if wiki.append_bullets(page, cfg.section_header, bullets):
                updated.setdefault(page.name, []).append(f"theme: {theme}")
            matching = [c for c in extracted
                        if _page_matches(title, routing.match_concepts(c.text, cfg))]
            room = max(0, cfg.max_claims_per_concept - len(bullets))
            for claim in matching[:room]:
                formatted = f"({label}) [{claim.speaker}]: {claim.text}"
                # Scan BEFORE writing: once the claim is on the page it is present
                # by definition, so a scan afterwards can never find it new.
                contradictions.extend(
                    wiki.scan_contradictions(page, theme, claim.text,
                                             cfg.contradiction_marker))
                if wiki.append_bullets(page, cfg.section_header, [formatted]):
                    updated.setdefault(page.name, []).append(f"claim: {claim.text[:50]}...")

    for claim in extracted[:10]:
        if len(claim.text) < cfg.min_words:
            continue
        title = routing.best_concept(claim.text, cfg)
        if title is None:
            continue
        for page in concept_pages:
            page_title = page.stem.replace("-", " ").replace("_", " ")
            if page_title.lower() != title.lower():
                continue
            formatted = f"({label}) [{claim.speaker}]: {claim.text}"
            if wiki.append_bullets(page, cfg.section_header, [formatted]):
                updated.setdefault(page.name, []).append(f"claim: {claim.text[:50]}...")
            break

    return {"status": "ok", "transcript": stem, "themes": themes,
            "claims_extracted": len(extracted),
            "updated_concepts": sorted(updated), "contradictions": contradictions[:10]}


def log_entry(vault: Path, entry: dict) -> None:
    log_path = vault / "wiki" / "synthesis-log.md"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    date = datetime.now().strftime("%Y-%m-%d")
    block = (f"## [{date}] synthesise | {entry.get('transcript', '?')}\n"
             f"Status: {entry.get('status')}\n"
             f"Concepts updated: {', '.join(entry.get('updated_concepts', [])) or 'none'}\n"
             f"Claims extracted: {entry.get('claims_extracted', 0)}\n"
             f"Reason: {entry.get('reason', '')}\n---\n")
    existing = wiki.read_text(log_path)
    log_path.write_text(existing + ("\n" if existing else "") + block)


def run(vault: str | Path, cfg, target: str | None = None, limit: int = 5,
        force: bool = False) -> dict:
    """Process up to *limit* unprocessed transcripts, or exactly *target*."""
    vault = Path(vault)
    state_path = vault / "wiki" / ".synthesized.txt"
    processed = state.load_stems(state_path)
    processed_set = set(processed)

    raw = vault / "raw"
    stems: list[str] = []
    for brief in sorted(raw.glob("brief - *.md")):
        stem = brief.name[len("brief - "):-len(".md")]
        if target and stem != target:
            continue
        if find_transcript(vault, stem) is None:
            continue
        if stem not in stems:
            stems.append(stem)

    if target:
        work = stems[:1]
    elif force:
        work = stems[:limit]
    else:
        work = [s for s in stems if s not in processed_set][:max(0, limit)]

    results = []
    for stem in work:
        result = synthesise_one(vault, stem, cfg)
        log_entry(vault, result)
        results.append(result)
        if stem not in processed_set or force:
            processed.append(stem)
            processed_set.add(stem)
    if results:
        state.save_stems(state_path, processed)

    return {"status": "ok", "processed": len(results),
            "remaining": len([s for s in stems if s not in processed_set]) if not target else 0,
            "results": results}
