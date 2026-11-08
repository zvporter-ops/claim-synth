"""Ordered, deduplicated record of which transcripts have been processed."""
from __future__ import annotations

from pathlib import Path


def load_stems(path: str | Path) -> list[str]:
    path = Path(path)
    if not path.exists():
        return []
    out: list[str] = []
    seen: set[str] = set()
    for line in path.read_text(errors="ignore").splitlines():
        stem = line.strip()
        if stem and stem not in seen:
            seen.add(stem)
            out.append(stem)
    return out


def save_stems(path: str | Path, stems) -> None:
    ordered: list[str] = []
    seen: set[str] = set()
    for stem in stems:
        clean = (stem or "").strip()
        if clean and clean not in seen:
            seen.add(clean)
            ordered.append(clean)
    Path(path).write_text(("\n".join(ordered) + "\n") if ordered else "")
