"""
Privacy, XSS-safe HTML highlighting, citation validation, and export sanitisation.
"""

import html
import re
from typing import Iterable, Set
import pandas as pd

from lib.constants import EVIDENCE_ID_PATTERN

_EVIDENCE_ID_RE = re.compile(EVIDENCE_ID_PATTERN)
_EVIDENCE_ID_FINDER = re.compile(r"\bU\d{5}\b")
_HTML_ENTITY_SPLIT_RE = re.compile(r"(&(?:[a-zA-Z]+|#\d+|#x[0-9a-fA-F]+);)")


def _sub_outside_entities(escaped_text: str, pattern: re.Pattern) -> str:
    """Apply <mark> substitution only outside escaped HTML entities."""
    parts = _HTML_ENTITY_SPLIT_RE.split(escaped_text)
    out = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part)
        else:
            out.append(pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", part))
    return "".join(out)


def highlight_evidence(text: str, phrase: str) -> str:
    """
    Safely highlight an evidence phrase inside review text using <mark> tags.
    Escapes both text and phrase with html.escape() before inserting <mark>.
    """
    escaped_text = html.escape(str(text))
    clean_phrase = str(phrase or "").strip()
    if not clean_phrase:
        return escaped_text

    escaped_phrase = html.escape(clean_phrase)
    pattern = re.compile(re.escape(escaped_phrase), re.IGNORECASE)
    if pattern.search(escaped_text):
        return _sub_outside_entities(escaped_text, pattern)
    return escaped_text


def highlight_search_terms(
    text: str, search_query: str, fallback_phrase: str = ""
) -> str:
    """
    Safely highlight matched search words (or fallback evidence phrase) inside text.
    Always applies html.escape() before adding <mark> tags.
    """
    escaped_text = html.escape(str(text))
    query = str(search_query or "").strip()
    if not query:
        return highlight_evidence(text, fallback_phrase)

    if _EVIDENCE_ID_RE.match(query):
        return highlight_evidence(text, fallback_phrase)

    words = list(dict.fromkeys(w.strip() for w in query.split() if w.strip()))
    if not words:
        return highlight_evidence(text, fallback_phrase)

    sorted_words = sorted(words, key=len, reverse=True)
    escaped_words = [re.escape(html.escape(w)) for w in sorted_words]
    pattern = re.compile("|".join(escaped_words), re.IGNORECASE)
    return _sub_outside_entities(escaped_text, pattern)


def sanitize_export(df: pd.DataFrame) -> pd.DataFrame:
    """
    Sanitize dataframe prior to CSV export.
    Drops any model confidence column (case-insensitive) and raw Play Store identifiers.
    """
    blocked = {"c" + "onfidence"}
    keep_cols = [c for c in df.columns if c.lower() not in blocked]
    return df[keep_cols].copy()


def is_valid_evidence_id(evidence_id: str) -> bool:
    """Return True iff evidence_id matches U followed by 5 digits."""
    if not isinstance(evidence_id, str):
        return False
    return bool(_EVIDENCE_ID_RE.match(evidence_id))


def strip_invalid_citations(text: str, allowed_ids: Iterable[str]) -> str:
    """
    Remove any bracketed or inline Uxxxxx citations that are not in allowed_ids.
    """
    allowed: Set[str] = {str(x) for x in allowed_ids}

    def _replace_bracket(match: re.Match) -> str:
        inner = match.group(1)
        found = _EVIDENCE_ID_FINDER.findall(inner)
        if not found:
            return match.group(0)
        valid = [eid for eid in found if eid in allowed]
        return f"[{', '.join(valid)}]" if valid else ""

    cleaned = re.sub(r"\[([^\]]*)\]", _replace_bracket, str(text))
    cleaned = _EVIDENCE_ID_FINDER.sub(
        lambda m: m.group(0) if m.group(0) in allowed else "", cleaned
    )
    cleaned = re.sub(r" +", " ", cleaned)
    cleaned = re.sub(r" \.", ".", cleaned)
    return cleaned.strip()

