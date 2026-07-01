from __future__ import annotations

import pathlib

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

load_dotenv()

from app.service import run, CATALOG  # noqa: E402 (after load_dotenv)

app = FastAPI(title="Card ID + Pricing — prototype")

_TEMPLATES_DIR = pathlib.Path(__file__).parent.parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))

# Messy, realistic inputs that show off normalization + resolution + pricing.
SAMPLES = [
    "luka doncic 2018 panini prizm silver #280 psa 10 rookie",
    "2018-19 Prizm Luka Doncic RC #280",
    "Lebron James 03-04 topps chrome refractor #111 BGS 9.5",
    "charizard base set holo 4/102 1st edition PSA 9",
    "Mike Trout 2011 Topps Update US175 rookie PSA 10",
    "shohei ohtani 2018 topps #150 gem mint 10",
    "panani przm luka doncic silver 280 psa10",
]


class ResolveIn(BaseModel):
    text: str


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "samples": SAMPLES, "catalog_size": len(CATALOG)},
    )


@app.post("/api/resolve")
def api_resolve(body: ResolveIn):
    return run(body.text)


@app.get("/health")
def health():
    return {"ok": True, "catalog_size": len(CATALOG)}
