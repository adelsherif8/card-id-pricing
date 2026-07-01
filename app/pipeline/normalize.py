"""Canonicalization rules — the 'last mile' that turns messy attributes into
clean, comparable fields. This is deterministic and auditable (every change is
recorded as a note) rather than left to an LLM's guess."""

from __future__ import annotations

import re
from typing import List, Tuple

from app.schemas import RawAttributes

# --- Brand aliases -----------------------------------------------------------
BRAND_ALIASES = {
    "panini": "Panini",
    "topps": "Topps",
    "upper deck": "Upper Deck",
    "ud": "Upper Deck",
    "fleer": "Fleer",
    "bowman": "Bowman",
    "pokemon": "Pokemon",
    "pokémon": "Pokemon",
    "wizards of the coast": "Wizards of the Coast",
    "wotc": "Wizards of the Coast",
}

# --- Grader aliases ----------------------------------------------------------
GRADER_ALIASES = {
    "psa": "PSA",
    "bgs": "BGS",
    "beckett": "BGS",
    "sgc": "SGC",
    "cgc": "CGC",
    "ace": "ACE",
}

# --- Parallel / variant synonyms --------------------------------------------
# Maps a lowercased token found in the text to a canonical parallel label.
PARALLEL_SYNONYMS = [
    (["1st edition", "first edition"], "1st Edition"),
    (["unlimited"], "Unlimited"),
    (["holo", "holographic", "holofoil"], "Holo"),
    (["reverse holo"], "Reverse Holo"),
    (["silver prizm", "silver"], "Silver"),
    (["red prizm", "red"], "Red"),
    (["blue prizm", "blue"], "Blue"),
    (["green prizm", "green"], "Green"),
    (["refractor"], "Refractor"),
    (["base"], "Base"),
]

GRADE_WORDS = {
    "gem mt": "10",
    "gem mint": "10",
    "pristine": "10",
    "mint": "9",
}


def _canon_brand(value: str) -> Tuple[str, bool]:
    low = value.lower().strip()
    for alias, canon in BRAND_ALIASES.items():
        if alias in low:
            return canon, canon.lower() != low
    return value.strip(), False


def _canon_grader(value: str) -> str | None:
    low = value.lower()
    for alias, canon in GRADER_ALIASES.items():
        if alias in low:
            return canon
    return None


def _parse_grade(grade_raw: str | None, blob: str) -> str | None:
    """Pull a numeric grade (e.g. '10', '9.5') from the grade field or the
    whole input string."""
    for src in (grade_raw or "", blob):
        low = src.lower()
        for word, num in GRADE_WORDS.items():
            if word in low:
                return num
        m = re.search(r"\b(10|[1-9](?:\.5)?)\b", low)
        if m:
            return m.group(1)
    return None


def _canon_parallel(value: str) -> str | None:
    low = value.lower()
    # Build a combined label from any matched synonyms (handles "1st Edition Holo").
    parts: List[str] = []
    for tokens, canon in PARALLEL_SYNONYMS:
        if any(t in low for t in tokens) and canon not in parts:
            parts.append(canon)
    if not parts:
        return value.strip().title() if value.strip() else None
    # Prefer edition + holo combos for TCG; otherwise the strongest single token.
    if "1st Edition" in parts and "Holo" in parts:
        return "1st Edition Holo"
    if "Unlimited" in parts and "Holo" in parts:
        return "Unlimited Holo"
    # Drop generic "Base" if a more specific parallel is present.
    specific = [p for p in parts if p != "Base"]
    return (specific or parts)[0]


def normalize(attrs: RawAttributes, raw_input: str) -> Tuple[RawAttributes, List[str]]:
    out = attrs.model_copy(deep=True)
    notes: List[str] = []
    blob = raw_input.lower()

    if out.brand:
        canon, changed = _canon_brand(out.brand)
        if changed:
            notes.append(f"Brand '{out.brand}' → '{canon}'")
        out.brand = canon

    # Grader can arrive in either field, or only inside the raw text.
    grader_source = " ".join(filter(None, [out.grader or "", out.grade or "", raw_input]))
    g = _canon_grader(grader_source)
    if g:
        if out.grader and out.grader.upper() != g:
            notes.append(f"Grader '{out.grader}' → '{g}'")
        out.grader = g

    grade_num = _parse_grade(out.grade, raw_input)
    if grade_num and out.grade != grade_num:
        if out.grade:
            notes.append(f"Grade '{out.grade}' → '{grade_num}'")
        out.grade = grade_num

    if out.parallel:
        cp = _canon_parallel(out.parallel)
        if cp and cp != out.parallel:
            notes.append(f"Variant '{out.parallel}' → '{cp}'")
        out.parallel = cp
    elif any(k in blob for k in ("1st edition", "refractor", "silver", "holo")):
        cp = _canon_parallel(raw_input)
        if cp and cp != "Base":
            out.parallel = cp
            notes.append(f"Variant inferred from text → '{cp}'")

    # Rookie flag from common markers.
    if out.is_rookie is None and re.search(r"\b(rc|rookie)\b", blob):
        out.is_rookie = True
        notes.append("Rookie flag inferred from 'RC'/'rookie'")

    if out.player:
        out.player = re.sub(r"\s+", " ", out.player).strip().title()

    return out, notes
