"""Grounding check: is every quote the model cites really in the excerpt?

YOU write this file. The spec and target tests are in tests/test_grounding.py
(they are skipped until `check_quote` exists).

What to write (about 30-40 lines):

    def normalise(text: str) -> str
        lowercase, curly quotes -> straight, en/em dash -> hyphen,
        collapse every run of whitespace to one space

    def check_quote(quote: str, excerpt: str, min_words: int = 3) -> bool
        strip ellipses/punctuation from the ends, reject middle ellipses and
        quotes under min_words, then: normalise(quote) in normalise(excerpt)

    @dataclass
    class GroundingResult:
        total: int
        grounded: int
        ungrounded: list[str]
        rate: float

    def check_quotes(quotes: list[str], excerpt: str) -> GroundingResult

Hints: `re.sub(r"\\s+", " ", text)`, `str.translate` / `str.maketrans`,
`str.strip(chars)`. Run: .venv/bin/python -m pytest tests/test_grounding.py -v
"""
