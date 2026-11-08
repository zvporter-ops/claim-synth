"""Append bullets to a markdown page without duplicating them.

The dedup order matters and was wrong in the original: bullets were compared
*before* the leading ``- `` was stripped, so a batch containing the same line twice
slipped through (``- x`` did not match the ``x`` already recorded). Normalising first,
then comparing, is the only order that holds.

Idempotency is the property that makes re-runs safe: appending the same bullets twice
leaves exactly one copy.
"""
from __future__ import annotations

from pathlib import Path


def read_text(path: str | Path) -> str:
    try:
        return Path(path).read_text(errors="ignore")
    except OSError:
        return ""


def normalise_bullet(text: str) -> str:
    """Strip the bullet marker and surrounding whitespace."""
    stripped = text.strip()
    if stripped.startswith("- "):
        return stripped[2:].strip()
    if stripped.startswith("-"):
        return stripped[1:].strip()
    return stripped


def existing_bullets(text: str) -> set[str]:
    return {normalise_bullet(line) for line in text.splitlines() if line.strip()}


def append_bullets(path: str | Path, header: str, bullets) -> list[str]:
    """Append *bullets* under ``## header``. Returns the bullets actually written."""
    path = Path(path)
    text = read_text(path)
    if not text:
        return []

    known = existing_bullets(text)
    clean: list[str] = []
    seen: set[str] = set()
    for bullet in bullets:
        normalised = normalise_bullet(bullet)
        if not normalised or normalised in known or normalised in seen:
            continue
        seen.add(normalised)
        clean.append(f"- {normalised}")
    if not clean:
        return []

    marker = f"## {header}"
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if line.strip() == marker), None)

    if start is None:
        new_text = text.rstrip() + f"\n\n{marker}\n\n" + "\n".join(clean) + "\n"
    else:
        end = len(lines)
        for index in range(start + 1, len(lines)):
            if lines[index].startswith("## "):
                end = index
                break
        insert_at = end
        while insert_at > start + 1 and not lines[insert_at - 1].strip():
            insert_at -= 1
        new_lines = lines[:insert_at] + clean + [""] + lines[insert_at:]
        new_text = "\n".join(new_lines)

    path.write_text(new_text.rstrip() + "\n")
    return [normalise_bullet(b) for b in clean]


def scan_contradictions(path: str | Path, theme: str, claim: str,
                        marker: str = "contradictions:") -> list[str]:
    """Flag a claim that lands on a page which already carries a contradictions section.

    This is a prompt for a human, not a verdict: the page declares that it tracks
    contradictions, the theme is already present, and this claim's words are not.
    """
    text = read_text(path)
    if not text or marker not in text.lower():
        return []
    if theme.lower() in text.lower() and len(claim) > 40 and claim.lower() not in text.lower():
        return [f"potential contradiction in [[{Path(path).stem}]]: "
                f"new claim does not align with existing {theme} content"]
    return []
