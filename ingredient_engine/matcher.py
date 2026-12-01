"""Deterministic ingredient matching.

Matching order (first match wins for each record):
1. E/INS code with strict boundaries (``e250``, ``INS 250``, ``e150d``).
2. Specific alias, whole-word, longest first (``sodium nitrite``).
3. Generic alias, reported as uncertain (``caramel colour``).
4. Fuzzy OCR-tolerant match, always reported as uncertain.

Substring matching is never used, so ``e2501`` and ``bharat`` do not match.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from .database import EVIDENCE_LABELS, INGREDIENTS, NEGATION_PATTERNS, IngredientRecord

_CODE_RE = re.compile(r"(?<![a-z0-9])(?:e|ins)[\s\-]?(\d{3}[a-d]?)(?![a-z0-9])")
_TOKEN_RE = re.compile(r"[a-z0-9\-]+")
_NEGATION_RES = tuple(re.compile(p) for p in NEGATION_PATTERNS)
FUZZY_MIN_CHARS = 7
FUZZY_RATIO = 0.95          # near-identical spellings only; see _ocr_fold for OCR confusions
_OCR_FOLD = str.maketrans({"1": "l", "|": "l", "0": "o", "5": "s", "8": "b"})


def normalise(text: str | None) -> str:
    """Lower-case, strip accents and punctuation (keeping hyphens and digits)."""
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9\-]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def _ocr_fold(text: str) -> str:
    """Map characters OCR commonly confuses onto one canonical form."""
    return text.translate(_OCR_FOLD)


def _strip_negations(text: str) -> str:
    for pattern in _NEGATION_RES:
        text = pattern.sub(" ", text)
    return text


@dataclass(frozen=True)
class IngredientMatch:
    record: IngredientRecord
    matched_text: str
    method: str        # "code" | "alias" | "uncertain_alias" | "fuzzy"
    confidence: str    # "high" | "uncertain"

    def to_dict(self) -> dict:
        r = self.record
        return {
            "key": r.key,
            "name": r.name,
            "screen": r.screen,
            "category": r.category,
            "matched_text": self.matched_text,
            "method": self.method,
            "confidence": self.confidence,
            "evidence_level": r.evidence_level,
            "evidence_label": EVIDENCE_LABELS[r.evidence_level],
            "evidence_basis": r.evidence_basis,
            "hazard_classification": r.hazard_classification,
            "regulatory_status": r.regulatory_status,
            "concern": r.concern,
            "source_org": r.source_org,
            "reference_hint": r.reference_hint,
            "source_verified": r.source_verified,
        }


@lru_cache(maxsize=1)
def _indexes():
    code_index: dict[str, IngredientRecord] = {}
    alias_index: list[tuple[str, IngredientRecord, bool]] = []
    for record in INGREDIENTS:
        for code in record.codes:
            code_index[code.lower()] = record
        for alias in record.aliases:
            alias_index.append((normalise(alias), record, False))
        for alias in record.uncertain_aliases:
            alias_index.append((normalise(alias), record, True))
    # Specific names before generic ones, longest first.
    alias_index.sort(key=lambda item: (item[2], -len(item[0])))
    patterns = [(re.compile(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"), rec, unc, alias)
                for alias, rec, unc in alias_index]
    fuzzy_pool = [(alias, rec, len(alias.split())) for alias, rec, unc in alias_index
                  if not unc and len(alias) >= FUZZY_MIN_CHARS]
    return code_index, patterns, fuzzy_pool


def match_ingredients(text: str | None) -> list[IngredientMatch]:
    norm = _strip_negations(normalise(text))
    if not norm:
        return []
    code_index, patterns, fuzzy_pool = _indexes()

    covered: list[tuple[int, int]] = []
    found: dict[str, IngredientMatch] = {}

    def overlaps(start: int, end: int) -> bool:
        return any(start < ce and end > cs for cs, ce in covered)

    def add(record, span, method, confidence):
        covered.append(span)  # reserve the span even if the record is already found
        if record.key not in found:
            found[record.key] = IngredientMatch(record, norm[span[0]:span[1]], method, confidence)

    for m in _CODE_RE.finditer(norm):
        record = code_index.get(m.group(1).lower())
        if record and not overlaps(*m.span()):
            add(record, m.span(), "code", "high")

    for pattern, record, uncertain, _alias in patterns:
        for m in pattern.finditer(norm):
            if overlaps(*m.span()):
                continue
            if uncertain:
                add(record, m.span(), "uncertain_alias", "uncertain")
            else:
                add(record, m.span(), "alias", "high")

    # Fuzzy pass: same token count as the alias, and either identical after
    # OCR-confusable folding or nearly identical. Always reported as uncertain.
    tokens = list(_TOKEN_RE.finditer(norm))
    for alias, record, n_tokens in fuzzy_pool:
        if record.key in found:
            continue
        folded_alias = _ocr_fold(alias)
        for i in range(len(tokens) - n_tokens + 1):
            start, end = tokens[i].start(), tokens[i + n_tokens - 1].end()
            window = norm[start:end]
            if len(window) < FUZZY_MIN_CHARS or overlaps(start, end):
                continue
            if _ocr_fold(window) == folded_alias or difflib.SequenceMatcher(None, window, alias).ratio() >= FUZZY_RATIO:
                add(record, (start, end), "fuzzy", "uncertain")
                break

    return sorted(found.values(), key=lambda m: (m.record.screen, m.record.name))
