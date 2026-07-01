from __future__ import annotations

from typing import Optional, List
from pydantic import BaseModel, Field


class RawAttributes(BaseModel):
    """Messy attributes pulled from a listing title / scan, before normalization."""

    player: Optional[str] = None
    year: Optional[int] = None
    brand: Optional[str] = None
    set_name: Optional[str] = None
    card_number: Optional[str] = None
    parallel: Optional[str] = None
    grader: Optional[str] = None
    grade: Optional[str] = None
    is_rookie: Optional[bool] = None
    sport: Optional[str] = None


class CanonicalCard(BaseModel):
    """A clean, canonical catalog entry."""

    id: str
    sport: str
    year: int
    season: Optional[str] = None
    brand: str
    set_name: str
    player: str
    card_number: str
    parallel: str
    is_rookie: bool = False
    print_run: Optional[int] = None

    def label(self) -> str:
        season = self.season or str(self.year)
        rc = " RC" if self.is_rookie else ""
        return (
            f"{season} {self.brand} {self.set_name} {self.player}"
            f"{rc} #{self.card_number} · {self.parallel}"
        )


class Candidate(BaseModel):
    card: CanonicalCard
    score: float
    reasons: List[str] = Field(default_factory=list)


class Comp(BaseModel):
    date: str
    grade: str
    price: float
    type: str  # "sold" | "active"


class PriceEstimate(BaseModel):
    value: Optional[float] = None
    currency: str = "USD"
    grade: str = "Raw"
    method: str
    basis: str  # "sold" | "active" | "none"
    comp_count: int = 0
    comps_used: List[Comp] = Field(default_factory=list)
    note: Optional[str] = None


class ResolveResponse(BaseModel):
    raw_input: str
    extracted: RawAttributes
    normalized: RawAttributes
    normalization_notes: List[str] = Field(default_factory=list)
    status: str  # "matched" | "needs_review" | "no_match"
    confidence: float = 0.0
    match: Optional[CanonicalCard] = None
    candidates: List[Candidate] = Field(default_factory=list)
    price: Optional[PriceEstimate] = None
