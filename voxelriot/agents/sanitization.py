"""Prompt-injection sanitization and content-policy checks for untrusted trend inputs."""

from __future__ import annotations

import re

_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]+")
_HTML_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://\S+")
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*prompt", re.IGNORECASE),
    re.compile(r"<\|[^|]+\|>"),
    re.compile(r"###\s*(system|assistant|instruction)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+", re.IGNORECASE),
]


def sanitize_external_text(raw: str, max_chars: int = 500) -> str:
    """Strip unsafe markup, URLs, and prompt-injection strings from external metadata."""
    text = _CONTROL_RE.sub(" ", raw)
    text = _HTML_RE.sub(" ", text)
    text = _URL_RE.sub("", text)
    for pat in _INJECTION_PATTERNS:
        text = pat.sub("[filtered]", text)
    cleaned = " ".join(text.split())
    return cleaned[:max_chars]


def contains_blocked_terms(text: str, blocked_terms: list[str]) -> list[str]:
    """Return any policy-blocked or trademark terms found in text."""
    lowered = text.lower()
    hits: list[str] = []
    for term in blocked_terms:
        if term.lower() in lowered:
            hits.append(term)
    for trademark in ("roblox", "robux"):
        if trademark in lowered and trademark not in [h.lower() for h in hits]:
            hits.append(trademark)
    return hits


def jaccard_similarity(text_a: str, text_b: str) -> float:
    """Compute word-trigram Jaccard similarity between two scripts or titles."""
    tokens_a = re.findall(r"[a-z0-9']+", text_a.lower())
    tokens_b = re.findall(r"[a-z0-9']+", text_b.lower())
    if not tokens_a or not tokens_b:
        return 0.0
    shingles_a = {" ".join(tokens_a[i : i + 3]) for i in range(max(1, len(tokens_a) - 2))}
    shingles_b = {" ".join(tokens_b[i : i + 3]) for i in range(max(1, len(tokens_b) - 2))}
    union = shingles_a | shingles_b
    if not union:
        return 0.0
    return len(shingles_a & shingles_b) / float(len(union))
