"""Data access for the canonical catalog and the comps (pricing) source.

These two functions are the seams a production system swaps out:
  - load_catalog()  → a real card reference DB / catalog API
  - load_comps()    → eBay sold comps + other pricing feeds
The rest of the pipeline depends only on their shapes, not their origin."""

from __future__ import annotations

import json
import pathlib
from typing import Dict, List

from app.schemas import CanonicalCard

_DATA = pathlib.Path(__file__).parent / "data"


def load_catalog() -> List[CanonicalCard]:
    raw = json.loads((_DATA / "catalog.json").read_text())
    return [CanonicalCard(**c) for c in raw]


def load_comps() -> Dict[str, List[dict]]:
    return json.loads((_DATA / "comps.json").read_text())
