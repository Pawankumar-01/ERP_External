"""Deterministic post-ASR correction of clinic-specific vocabulary.

Whisper cannot be forced to spell SGP product and therapy names, so a closed
vocabulary (``lexicon.json``) is applied to the transcript afterwards.

* ``auto`` rules rewrite the text (only variants that are unambiguous, or that
  are gated by surrounding context such as a dose following the name).
* ``suggest`` rules never change the text; they are returned so the doctor can
  confirm them in the transcript-review step.

The raw ASR transcript is never modified in storage -- callers keep it and use
the returned corrections as an audit trail.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

_LEXICON_PATH = Path(__file__).with_name("lexicon.json")
_WINDOW = 80
_SNIPPET = 40


@dataclass
class _Rule:
    canonical: str
    tier: str
    pattern: re.Pattern
    after: Optional[re.Pattern] = None
    before: Optional[re.Pattern] = None
    near: Optional[re.Pattern] = None
    preserve_case: bool = False
    note: str = ""


@dataclass
class CorrectionResult:
    text: str
    corrections: list[dict[str, Any]] = field(default_factory=list)
    suggestions: list[dict[str, Any]] = field(default_factory=list)


def _variant_regex(variants: list[str]) -> re.Pattern:
    parts = []
    for variant in sorted(variants, key=len, reverse=True):
        parts.append(r"\s+".join(re.escape(piece) for piece in variant.split()))
    return re.compile(r"(?<![\w-])(?:" + "|".join(parts) + r")(?![\w-])", re.IGNORECASE)


@lru_cache(maxsize=1)
def _load() -> tuple[list[_Rule], dict[str, list[str]], float]:
    data = json.loads(_LEXICON_PATH.read_text(encoding="utf-8"))
    macros = {"@dose_after": data.get("dose_after", "")}

    def ctx(value: Optional[str]) -> Optional[re.Pattern]:
        if not value:
            return None
        return re.compile(macros.get(value, value), re.IGNORECASE)

    rules = []
    for item in data["rules"]:
        after = ctx(item.get("after"))
        before = ctx(item.get("before"))
        variants = list(item["variants"])
        # Normalise correctly-spelled product names to canonical casing too,
        # unless the rule is context-gated or opted out.
        if (
            item.get("tier", "auto") == "auto"
            and not any(item.get(k) for k in ("after", "before", "near"))
            and not item.get("preserve_case")
            and item.get("match_canonical", True)
        ):
            variants.append(item["canonical"])
        rules.append(_Rule(
            canonical=item["canonical"],
            tier=item.get("tier", "auto"),
            pattern=_variant_regex(variants),
            after=re.compile(after.pattern, re.IGNORECASE) if after else None,
            before=re.compile(before.pattern + r"$", re.IGNORECASE) if before else None,
            near=ctx(item.get("near")),
            preserve_case=bool(item.get("preserve_case")),
            note=item.get("note", ""),
        ))
    return rules, dict(data.get("fuzzy_names", {})), float(data.get("fuzzy_threshold", 0.85))


def _context_ok(rule: _Rule, text: str, start: int, end: int) -> bool:
    if rule.after and not rule.after.match(text, end):
        return False
    if rule.before and not rule.before.search(text[max(0, start - 20):start]):
        return False
    if rule.near:
        window = text[max(0, start - _WINDOW):start] + " " + text[end:end + _WINDOW]
        if not rule.near.search(window):
            return False
    return True


def _cased(replacement: str, original: str) -> str:
    if original[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement[:1].lower() + replacement[1:]


def _snippet(text: str, start: int, end: int) -> str:
    return text[max(0, start - _SNIPPET):end + _SNIPPET].replace("\n", " ").strip()


def correct_transcript(text: str) -> CorrectionResult:
    """Apply the lexicon; returns corrected text plus audit lists."""
    if not text:
        return CorrectionResult(text=text)
    rules, fuzzy_names, threshold = _load()
    result = CorrectionResult(text=text)

    for rule in (r for r in rules if r.tier == "auto"):
        current = result.text

        def _sub(match: re.Match) -> str:
            original = match.group(0)
            if not _context_ok(rule, current, match.start(), match.end()):
                return original
            replacement = (
                _cased(rule.canonical, original) if rule.preserve_case else rule.canonical
            )
            if replacement == original:
                return original
            result.corrections.append({
                "from": original,
                "to": replacement,
                "method": "lexicon",
                "context": _snippet(current, match.start(), match.end()),
            })
            return replacement

        result.text = rule.pattern.sub(_sub, current)

    # Fuzzy match long, distinctive product names only (short words would
    # collide with ordinary English).
    known_spellings = {s for spellings in fuzzy_names.values() for s in spellings}
    known_spellings |= {name.lower() for name in fuzzy_names}

    def _fuzzy(match: re.Match) -> str:
        word = match.group(0)
        if len(word) < 9 or word.lower() in known_spellings:
            return word
        best, score = None, 0.0
        for name, spellings in fuzzy_names.items():
            for spelling in spellings:
                ratio = SequenceMatcher(None, word.lower(), spelling).ratio()
                if ratio > score:
                    best, score = name, ratio
        if best and score >= threshold:
            result.corrections.append({
                "from": word, "to": best, "method": "fuzzy",
                "score": round(score, 2),
                "context": _snippet(result.text, match.start(), match.end()),
            })
            return best
        return word

    result.text = re.sub(r"[A-Za-z]{9,}", _fuzzy, result.text)

    for rule in (r for r in rules if r.tier == "suggest"):
        for match in rule.pattern.finditer(result.text):
            if _context_ok(rule, result.text, match.start(), match.end()):
                result.suggestions.append({
                    "text": match.group(0),
                    "suggestion": rule.canonical,
                    "start": match.start(),
                    "end": match.end(),
                    "note": rule.note,
                })
    return result
