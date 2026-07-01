"""Orchestrates the 4-stage pipeline: extract → normalize → resolve → price."""

from __future__ import annotations

from app.catalog import load_catalog, load_comps
from app.pipeline.extract import extract
from app.pipeline.normalize import normalize
from app.pipeline.resolve import resolve
from app.pipeline.price import price
from app.schemas import ResolveResponse

# Loaded once at import. Small seeded datasets, safe to hold in memory.
CATALOG = load_catalog()
COMPS = load_comps()


def run(text: str) -> ResolveResponse:
    extracted = extract(text)
    normalized, notes = normalize(extracted, text)
    status, confidence, match, candidates = resolve(normalized, CATALOG)

    price_est = None
    if match is not None:
        price_est = price(match.id, normalized.grader, normalized.grade, COMPS)

    return ResolveResponse(
        raw_input=text,
        extracted=extracted,
        normalized=normalized,
        normalization_notes=notes,
        status=status,
        confidence=round(confidence, 3),
        match=match,
        candidates=candidates,
        price=price_est,
    )
