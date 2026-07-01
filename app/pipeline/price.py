"""Stage 4 — value the resolved card from sold comps.

Comp selection mirrors how pricing should work: key off the EXACT canonical card
(so a parallel/grade can't be priced as the base), prefer SOLD comps, and only
fall back to active listings when there are no solds. The comp source is a plain
dict here (seeded data) but is the single seam where eBay/other feeds plug in."""

from __future__ import annotations

from statistics import median
from typing import Dict, List

from app.schemas import PriceEstimate, Comp


def grade_key(grader: str | None, grade: str | None) -> str:
    if grader and grade:
        return f"{grader} {grade}"
    return "Raw"


def price(
    card_id: str,
    grader: str | None,
    grade: str | None,
    comps_by_id: Dict[str, List[dict]],
) -> PriceEstimate:
    key = grade_key(grader, grade)
    comps = comps_by_id.get(card_id, [])

    sold = [c for c in comps if c["grade"] == key and c["type"] == "sold"]
    active = [c for c in comps if c["grade"] == key and c["type"] == "active"]

    if sold:
        recent = sorted(sold, key=lambda c: c["date"], reverse=True)
        value = round(median(c["price"] for c in sold), 2)
        return PriceEstimate(
            value=value,
            grade=key,
            method=f"median of {len(sold)} sold comp(s)",
            basis="sold",
            comp_count=len(sold),
            comps_used=[Comp(**c) for c in recent[:6]],
        )

    if active:
        recent = sorted(active, key=lambda c: c["date"], reverse=True)
        value = round(median(c["price"] for c in active), 2)
        return PriceEstimate(
            value=value,
            grade=key,
            method=f"median of {len(active)} active listing(s)",
            basis="active",
            comp_count=len(active),
            comps_used=[Comp(**c) for c in recent[:6]],
            note="No sold comps at this grade — using active listings as a fallback.",
        )

    available = sorted({c["grade"] for c in comps})
    note = f"No comps found for grade '{key}'."
    if available:
        note += f" Comps exist at: {', '.join(available)}."
    return PriceEstimate(
        value=None, grade=key, method="no comps", basis="none", comp_count=0, note=note
    )
