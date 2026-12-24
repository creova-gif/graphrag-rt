"""Shared text normalization and tokenization."""
from __future__ import annotations

import re

_WS = re.compile(r"\s+")
_TOKEN = re.compile(r"[a-z0-9]+")


def normalize_text(text: str) -> str:
    """Collapse whitespace so superficial formatting never changes identity."""
    return _WS.sub(" ", text).strip()


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens, in order."""
    return _TOKEN.findall(text.lower())


EXPANSION_WEIGHT = 0.5

_STRIP_SUFFIXES = ("ingly", "edly", "ing", "ed", "ies", "es", "s", "ly", "er")
_GEN_SUFFIXES = ("", "s", "es", "ed", "ing", "ly")


def expand_terms(tokens: list[str]) -> dict[str, float]:
    """Term weights for query expansion over inflectional suffix families.

    Original tokens score 1.0; generated siblings (plural/tense/adverb
    variants sharing a stripped base) score ``EXPANSION_WEIGHT``. Covers
    surface morphology only — no derivational forms or synonyms, which
    need a real lexicon. Candidates that hit no postings cost nothing.
    """
    weights = {t: 1.0 for t in set(tokens)}
    for t in set(tokens):
        if len(t) < 4:
            continue
        bases = {t}
        for suf in _STRIP_SUFFIXES:
            if t.endswith(suf) and len(t) - len(suf) >= 3:
                base = t[: -len(suf)]
                if suf == "ies":
                    bases.add(base + "y")
                else:
                    bases.add(base)
        bases |= {
            b[:-1]
            for b in bases
            if len(b) >= 3 and b[-1] == b[-2] and b[-1] not in "aeiou"
        }
        for base in bases:
            for suf in _GEN_SUFFIXES:
                cand = base + suf
                if cand != t:
                    weights.setdefault(cand, EXPANSION_WEIGHT)
            if not base.endswith("e"):
                weights.setdefault(base + "e", EXPANSION_WEIGHT)
            # CVC doubling: grip->gripping, run->running, stop->stopped.
            if (
                len(base) >= 3
                and base[-1] not in "aeiouwxy"
                and base[-2] in "aeiou"
                and base[-3] not in "aeiou"
            ):
                for suf in ("ing", "ed"):
                    weights.setdefault(
                        base + base[-1] + suf, EXPANSION_WEIGHT
                    )
    return weights
