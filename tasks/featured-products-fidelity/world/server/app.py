"""mosaic server: screens (+ETag caching), tokens, data API, actions.

Contract: docs/SPEC.md. All screen documents are schema-validated at startup;
an invalid screen fails the boot.
"""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema" / "screen.schema.json").read_text())
TOKENS = json.loads((ROOT / "tokens" / "tokens.json").read_text())
DATA = json.loads((ROOT / "data" / "data.json").read_text())

_VALIDATOR = jsonschema.Draft7Validator(SCHEMA)


def load_screens() -> dict[str, dict]:
    screens = {}
    for path in sorted((ROOT / "examples" / "screens").glob("*.json")):
        doc = json.loads(path.read_text())
        errors = sorted(_VALIDATOR.iter_errors(doc), key=lambda e: list(e.absolute_path))
        if errors:
            details = "; ".join(f"{list(e.absolute_path)}: {e.message}" for e in errors[:3])
            raise RuntimeError(f"invalid screen {path.name}: {details}")
        screens[doc["screen"]] = doc
    return screens


SCREENS = load_screens()
ACTION_LOG: list[dict] = []

app = FastAPI(title="mosaic")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _etag(doc: dict) -> str:
    return f'W/"{doc["screen"]}-v{doc["version"]}"'


@app.get("/screens")
def list_screens() -> list[dict]:
    return [{"name": s["screen"], "version": s["version"]} for s in SCREENS.values()]


@app.get("/screens/{name}", response_model=None)
def get_screen(name: str, request: Request, response: Response):
    if name not in SCREENS:
        raise HTTPException(status_code=404, detail="screen not found")
    doc = SCREENS[name]
    etag = _etag(doc)
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    response.headers["ETag"] = etag
    return doc


class CandidateScreen(BaseModel):
    model_config = {"extra": "allow"}


@app.post("/screens/{name}/validate")
async def validate_screen(name: str, request: Request) -> dict:
    doc = await request.json()
    errors = [
        {"path": list(e.absolute_path), "message": e.message}
        for e in sorted(_VALIDATOR.iter_errors(doc), key=lambda e: list(e.absolute_path))
    ]
    return {"valid": not errors, "errors": errors}


@app.get("/tokens")
def get_tokens() -> dict:
    return TOKENS


@app.get("/api/storefront")
def storefront() -> dict:
    return {"storefront": DATA["storefront"]}


@app.get("/api/products")
def products() -> dict:
    return {"products": DATA["products"]}


@app.get("/api/products/{product_id}")
def product(product_id: str) -> dict:
    for p in DATA["products"]:
        if p["id"] == product_id:
            return {"product": p}
    raise HTTPException(status_code=404, detail="product not found")


@app.get("/api/orders/{order_id}")
def order(order_id: str) -> dict:
    for o in DATA["orders"]:
        if o["id"] == order_id:
            return {"order": o}
    raise HTTPException(status_code=404, detail="order not found")


class Action(BaseModel):
    screen: str
    action: str
    payload: dict = {}


@app.post("/actions")
def post_action(action: Action) -> dict:
    ACTION_LOG.append(action.model_dump())
    return {"status": "ok", "logged": len(ACTION_LOG)}


@app.get("/actions/log")
def action_log() -> list[dict]:
    return ACTION_LOG
