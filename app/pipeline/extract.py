"""Stage 1 — pull structured attributes from a messy listing title / scan text.

Primary path: an LLM (GPT-6 Luna) does the fuzzy parsing it's good at.
Fallback path: a deterministic regex parser so the app still works with no API
key (and as a safety net if the LLM call fails)."""

from __future__ import annotations

import os
import re
import json
from typing import Optional

from app.schemas import RawAttributes

_client = None


def _openai():
    global _client
    if _client is None:
        from openai import OpenAI

        _client = OpenAI()
    return _client


_LLM_INSTRUCTIONS = """Extract trading-card attributes from the text below.
Return ONLY a JSON object with these keys (use null when unknown):
- player: the athlete or character name (e.g. "Luka Doncic", "Charizard")
- year: integer YEAR PRINTED ON THE CARD. For a season like "2018-19" use 2018.
- brand: manufacturer (e.g. "Panini", "Topps", "Pokemon")
- set_name: the set/product (e.g. "Prizm", "Chrome", "Base Set")
- card_number: keep letters/slashes (e.g. "280", "US175", "4/102")
- parallel: the variant/parallel (e.g. "Base", "Silver", "Refractor", "1st Edition Holo")
- grader: one of PSA, BGS, SGC, CGC, or null if raw/ungraded
- grade: numeric grade as a string (e.g. "10", "9.5") or null
- is_rookie: true/false
- sport: one of basketball, baseball, football, pokemon, other

Text: """


def _current(name, new):
    """OpenAI shuts the GPT-4o and GPT-4.1 families down on 14 January 2027; never call one, even if an old env var names it."""
    return new if not name or name.startswith(("gpt-4o", "gpt-4.1", "gpt-4-", "tts-1")) else name


# These models reason by default. Off keeps the demo fast and is what allows a temperature and tools.
NO_REASONING = {"reasoning_effort": "none"}


def _extract_llm(text: str) -> RawAttributes:
    resp = _openai().chat.completions.create(
        model=_current(os.getenv("OPENAI_CHAT_MODEL"), "gpt-6-luna"),
        temperature=0,
        extra_body=NO_REASONING,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "You output only valid JSON."},
            {"role": "user", "content": _LLM_INSTRUCTIONS + text},
        ],
    )
    data = json.loads(resp.choices[0].message.content)
    return _coerce(data)


def _coerce(data: dict) -> RawAttributes:
    year = data.get("year")
    if isinstance(year, str):
        m = re.search(r"\d{4}", year)
        year = int(m.group(0)) if m else None
    return RawAttributes(
        player=_clean(data.get("player")),
        year=year,
        brand=_clean(data.get("brand")),
        set_name=_clean(data.get("set_name")),
        card_number=_clean(data.get("card_number")),
        parallel=_clean(data.get("parallel")),
        grader=_clean(data.get("grader")),
        grade=_clean(data.get("grade")),
        is_rookie=data.get("is_rookie"),
        sport=_clean(data.get("sport")),
    )


def _clean(v) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


# --- deterministic fallback --------------------------------------------------
_BRANDS = ["panini", "topps", "upper deck", "bowman", "fleer", "pokemon", "pokémon"]
_SETS = ["prizm", "chrome", "update", "select", "optic", "base set", "evolutions", "mosaic"]
_PARALLELS = ["1st edition", "first edition", "refractor", "silver", "red", "blue", "holo", "reverse holo", "unlimited"]


def _extract_heuristic(text: str) -> RawAttributes:
    low = text.lower()

    season = re.search(r"(\d{4})-\d{2}", text)
    year4 = re.search(r"\b(19|20)\d{2}\b", text)
    year = int(season.group(1)) if season else (int(year4.group(0)) if year4 else None)

    grade_m = re.search(r"\b(psa|bgs|sgc|cgc|beckett)\s*(10|[1-9](?:\.5)?)\b", low)
    grader = grade_m.group(1).upper().replace("BECKETT", "BGS") if grade_m else None
    grade = grade_m.group(2) if grade_m else None

    num_m = re.search(r"#\s*([A-Za-z]{0,3}\d[\w/]*)", text)
    card_number = num_m.group(1) if num_m else None

    brand = next((b for b in _BRANDS if b in low), None)
    set_name = next((s for s in _SETS if s in low), None)
    parallel = next((p for p in _PARALLELS if p in low), None)

    return RawAttributes(
        player=None,
        year=year,
        brand=brand.title() if brand else None,
        set_name=set_name.title() if set_name else None,
        card_number=card_number,
        parallel=parallel.title() if parallel else None,
        grader=grader,
        grade=grade,
        is_rookie=bool(re.search(r"\b(rc|rookie)\b", low)) or None,
        sport=None,
    )


def extract(text: str) -> RawAttributes:
    if os.getenv("OPENAI_API_KEY"):
        try:
            return _extract_llm(text)
        except Exception as e:  # noqa: BLE001 — fall back, never crash the request
            print(f"[extract] LLM failed, using heuristic: {e}")
    return _extract_heuristic(text)
