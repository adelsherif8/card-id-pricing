"""Stage 3 — entity resolution against the canonical catalog.

Classic ER architecture (not 'ask the LLM to guess the card'):
  1. Blocking   — cheaply narrow the catalog to plausible candidates
  2. Scoring    — weighted field similarity over the block
  3. Threshold  — accept / send-to-review / reject, with confidence

This is what keeps names/years from getting mangled and stops variants from
being dropped: the parallel and card number are first-class match signals."""

from __future__ import annotations

from typing import List, Tuple

from rapidfuzz import fuzz

from app.schemas import RawAttributes, CanonicalCard, Candidate

# Field weights (only fields present in the input are scored; weights are
# renormalized over what's available).
W_PLAYER = 0.30
W_SET = 0.20
W_NUMBER = 0.20
W_PARALLEL = 0.15
W_YEAR = 0.15

MATCH_THRESHOLD = 0.72
REVIEW_THRESHOLD = 0.50
AMBIGUOUS_GAP = 0.05


def _norm_num(n: str | None) -> str:
    return (n or "").upper().replace(" ", "").lstrip("#")


def _year_score(input_year: int | None, card: CanonicalCard) -> float:
    if input_year is None:
        return -1.0  # not present → skip
    if input_year == card.year:
        return 1.0
    # year-on-card vs season: 2018 vs a 2018-19 card, or off-by-one scans
    if abs(input_year - card.year) == 1:
        return 0.8
    return 0.0


def _score_card(attrs: RawAttributes, card: CanonicalCard) -> Tuple[float, List[str]]:
    weighted = 0.0
    total = 0.0
    reasons: List[str] = []

    if attrs.player:
        s = fuzz.token_set_ratio(attrs.player.lower(), card.player.lower()) / 100.0
        weighted += W_PLAYER * s
        total += W_PLAYER
        if s >= 0.9:
            reasons.append(f"player ✓ {card.player}")

    if attrs.set_name:
        s = fuzz.token_set_ratio(attrs.set_name.lower(), card.set_name.lower()) / 100.0
        weighted += W_SET * s
        total += W_SET
        if s >= 0.85:
            reasons.append(f"set ✓ {card.set_name}")

    if attrs.card_number:
        exact = _norm_num(attrs.card_number) == _norm_num(card.card_number)
        weighted += W_NUMBER * (1.0 if exact else 0.0)
        total += W_NUMBER
        if exact:
            reasons.append(f"card # ✓ {card.card_number}")

    yr = _year_score(attrs.year, card)
    if yr >= 0:
        weighted += W_YEAR * yr
        total += W_YEAR
        if yr == 1.0:
            reasons.append(f"year ✓ {card.year}")
        elif yr > 0:
            reasons.append(f"year ≈ {card.year} (season/off-by-one)")

    # Parallel: strong de-duplication signal. If the input doesn't specify one,
    # bias toward the Base card so an unspecified scan resolves to base, not a parallel.
    if attrs.parallel:
        s = fuzz.token_set_ratio(attrs.parallel.lower(), card.parallel.lower()) / 100.0
        weighted += W_PARALLEL * s
        total += W_PARALLEL
        if s >= 0.85:
            reasons.append(f"variant ✓ {card.parallel}")
    else:
        weighted += W_PARALLEL * (1.0 if card.parallel == "Base" else 0.5)
        total += W_PARALLEL

    score = (weighted / total) if total else 0.0
    return score, reasons


def _block(attrs: RawAttributes, catalog: List[CanonicalCard]) -> List[CanonicalCard]:
    """Narrow to plausible candidates before scoring."""
    if attrs.player:
        blocked = [
            c
            for c in catalog
            if fuzz.token_set_ratio(attrs.player.lower(), c.player.lower()) >= 70
        ]
        if blocked:
            return blocked
    # Fallback: block by set + year when there's no usable player.
    if attrs.set_name or attrs.year:
        return [
            c
            for c in catalog
            if (not attrs.year or abs(c.year - attrs.year) <= 1)
            and (
                not attrs.set_name
                or fuzz.token_set_ratio(attrs.set_name.lower(), c.set_name.lower()) >= 70
            )
        ]
    return catalog


def resolve(attrs: RawAttributes, catalog: List[CanonicalCard]):
    block = _block(attrs, catalog)
    scored: List[Candidate] = []
    for card in block:
        score, reasons = _score_card(attrs, card)
        scored.append(Candidate(card=card, score=round(score, 3), reasons=reasons))
    scored.sort(key=lambda c: c.score, reverse=True)

    if not scored:
        return "no_match", 0.0, None, []

    top = scored[0]
    second = scored[1] if len(scored) > 1 else None
    ambiguous = second is not None and (top.score - second.score) < AMBIGUOUS_GAP and second.score >= 0.6

    if top.score >= MATCH_THRESHOLD and not ambiguous:
        return "matched", top.score, top.card, scored[:3]
    if top.score >= REVIEW_THRESHOLD:
        return "needs_review", top.score, None, scored[:3]
    return "no_match", top.score, None, scored[:3]
