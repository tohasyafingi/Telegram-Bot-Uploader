"""
Pure utility functions — filename sanitisation & formatting helpers.
"""

from __future__ import annotations

import os
import re
import unicodedata


def sanitize_filename(name: str) -> str:
    """
    Produce a Linux-safe filename from arbitrary user input.

    Rules
    -----
    * Unicode → ASCII (best-effort transliteration).
    * Lowercase.
    * Spaces → hyphens.
    * Keep only ``[a-z0-9_-]``.
    * Collapse multiple hyphens / underscores.
    * Strip leading / trailing hyphens / underscores.
    * Fall back to ``"video"`` if nothing survives.
    """
    # Normalise unicode then drop non-ascii
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")

    name = name.lower().strip()
    name = name.replace(" ", "-")

    # Remove anything not alphanumeric, hyphen, or underscore
    name = re.sub(r"[^a-z0-9_\-]", "", name)

    # Collapse repeated hyphens / underscores
    name = re.sub(r"-{2,}", "-", name)
    name = re.sub(r"_{2,}", "_", name)

    name = name.strip("-_")

    return name or "video"


def unique_filepath(directory: str, stem: str, ext: str) -> str:
    """
    Return a path in *directory* that does not already exist.

    Pattern: ``stem.ext``, ``stem_1.ext``, ``stem_2.ext``, …
    """
    candidate = os.path.join(directory, f"{stem}{ext}")
    if not os.path.exists(candidate):
        return candidate

    counter = 1
    while True:
        candidate = os.path.join(directory, f"{stem}_{counter}{ext}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1


def format_size(size_bytes: int) -> str:
    """Human-readable file size."""
    for unit in ("B", "KB", "MB", "GB"):
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024  # type: ignore[assignment]
    return f"{size_bytes:.1f} TB"
