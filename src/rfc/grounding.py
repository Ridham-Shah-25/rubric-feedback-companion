"""Grounding check: is every quote the model cites really in the excerpt?

The model is told to back every claim with a verbatim quote. Models sometimes
paraphrase or invent quotes, so this module checks each one against the
student's text. A claim whose quote is not found is flagged as ungrounded.

Rules (tested in tests/test_grounding.py):
- Matching ignores case, extra whitespace, curly-vs-straight quotes and dash style.
- Ellipses and punctuation at the ends of a quote are ignored.
- An ellipsis in the middle means two parts were stitched together: rejected.
- Quotes under 3 words are rejected: too short to count as evidence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Typographic characters models often produce, mapped to plain ASCII.
_SWAPS = str.maketrans({
    "‘": "'", "’": "'",   # curly single quotes / apostrophe
    "“": '"', "”": '"',   # curly double quotes
    "–": "-", "—": "-",   # en dash, em dash
})

# Characters ignored at the start/end of a quote (dots cover "..." too).
_EDGE_CHARS = " .,;:\"'"


def normalise(text: str) -> str:
    """Lowercase, plain quotes/dashes, and one space for any run of whitespace."""
    text = text.translate(_SWAPS).lower()
    return re.sub(r"\s+", " ", text).strip()


def check_quote(quote: str, excerpt: str, min_words: int = 3) -> bool:
    """True if `quote` appears contiguously in `excerpt` (after normalising)."""
    q = normalise(quote).replace("…", "...")   # one ellipsis form to handle
    q = q.strip(_EDGE_CHARS)                         # drop edge ellipses/punctuation
    if "..." in q:                                   # still there => in the middle
        return False
    if len(q.split()) < min_words:                   # too short (or empty)
        return False
    return q in normalise(excerpt)


@dataclass
class GroundingResult:
    total: int
    grounded: int
    ungrounded: list[str]   # original quote text, for showing to the marker
    rate: float             # grounded / total; 0.0 when there are no quotes


def check_quotes(quotes: list[str], excerpt: str) -> GroundingResult:
    """Check every quote and summarise the result."""
    ungrounded = [q for q in quotes if not check_quote(q, excerpt)]
    total = len(quotes)
    grounded = total - len(ungrounded)
    rate = grounded / total if total else 0.0
    return GroundingResult(total, grounded, ungrounded, rate)
