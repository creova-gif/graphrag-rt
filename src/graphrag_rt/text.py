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
