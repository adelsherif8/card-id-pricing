# Card ID & Pricing — scan → canonical card → value

![cover](docs/thumbnail.png)

A prototype for the **last-mile data-quality problem** in card-scanning apps:
turning a (often messy) visual match into **clean, canonical card data** and then
pricing off the **right** card.

**▶️ Live demo:** https://card-id-pricing.vercel.app — paste a messy card title and watch it resolve + price.

> Scope note: this prototype assumes the visual match already works (as in the
> brief). It focuses on what breaks pricing — **entity resolution** to a canonical
> catalog and **comp selection** — and uses a **seeded comps dataset instead of
> eBay**, behind a one-line-swappable interface.

![demo](docs/card-demo.gif)

### Variant-aware — the #1 thing that breaks pricing
The **same card #280** prices completely differently by parallel — Base **$41**, Silver **$1,775**, Red **$5,200**. The resolver keeps the variant distinct, so pricing never keys off the wrong card.

![variant-aware](docs/variant-aware.gif)

### In action (the card is themed by its parallel)
| Silver parallel | 1st Edition Holo | Refractor |
|---|---|---|
| ![](docs/shot-1-silver.png) | ![](docs/shot-2-charizard.png) | ![](docs/shot-3-refractor.png) |

## The pipeline

![workflow](docs/workflow.png)

```
messy title / scan text
        │
   1. EXTRACT     LLM (GPT-4o-mini) → structured attributes   [+ regex fallback]
        │
   2. NORMALIZE   brand aliases · year-on-card vs season · grader (PSA/BGS/SGC)
        │         · parallel/variant synonyms   (deterministic, audited)
        │
   3. RESOLVE     entity resolution vs canonical catalog:
        │         blocking → weighted scoring → confidence threshold
        │         (card # and parallel are first-class signals → variants kept)
        │
   4. PRICE       comp selection: SOLD comps first, active as fallback;
                  keyed to the exact canonical card + grade
        ▼
   canonical card  +  estimated value  +  evidence (reasons, comps, cleanup)
```

### Why this matters (maps to the brief)
- **Names/years stop getting mangled** — fuzzy match + year-on-card vs season handling (`2018` ↔ `2018-19`).
- **Variants aren't dropped** — `parallel` and `card #` are weighted match signals, so *Base / Silver / Red / 1st Edition* resolve to **distinct** canonical cards.
- **Pricing keys off the right card** — comps are looked up by `canonical_card_id + grade`, sold-first; if there are no solds at that grade it says so instead of mispricing.
- **Auditable** — every match shows its reasons and every normalization is logged (not an opaque LLM guess).

## Resolves correctly across messy inputs
| Input | Result |
|---|---|
| `luka doncic 2018 panini prizm silver #280 psa 10 rookie` | Luka · **Silver** · PSA 10 → **$1,775** |
| `2018-19 Prizm Luka Doncic RC #280` (no variant/grade) | Luka · **Base** · Raw → **$41** |
| `panani przm luka doncic silver 280 psa10` (typos) | still → Luka · **Silver** · PSA 10 |
| `charizard base set holo 4/102 1st edition PSA 9` | **1st Edition Holo** (≠ Unlimited) → **$12,500** |
| `Lebron James 03-04 topps chrome refractor #111 BGS 9.5` | Refractor → *no comps at BGS 9.5* (honest) |
| `michael jordan 1986 fleer #57 psa 9` (not in catalog) | **No confident match** |

## Run it

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add OPENAI_API_KEY (optional — regex fallback works without it)
uvicorn app.main:app --reload --port 8000
```
Open <http://localhost:8000>.

## Where production plugs in (the seams)
- [`app/catalog.py`](app/catalog.py) — `load_catalog()` → a real card reference DB / catalog API.
- [`app/catalog.py`](app/catalog.py) — `load_comps()` → **eBay sold comps** + other pricing feeds (the only place eBay is mocked).
- [`app/pipeline/resolve.py`](app/pipeline/resolve.py) — the ER scorer; tune weights or add embedding similarity for set/parallel.

## Structure
```
app/
  main.py            FastAPI routes + UI
  service.py         orchestrates extract → normalize → resolve → price
  schemas.py         pydantic models
  catalog.py         catalog + comps loaders (the swap-in seams)
  pipeline/
    extract.py       LLM + regex-fallback attribute extraction
    normalize.py     canonicalization rules
    resolve.py       blocking → scoring → threshold entity resolution
    price.py         comp selection + estimate
  data/
    catalog.json     seeded canonical cards (sports + TCG, with parallels)
    comps.json       seeded sold/active comps (stands in for eBay)
templates/index.html clean Tailwind UI
```
