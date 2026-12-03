"""Hub - centrální server pro ceny paliv.

Spuštění:  uvicorn hub.app:app --host 0.0.0.0 --port 8000

  /display   obrazovka pro monitory (kiosk)
  /admin     správa cen (mobil/PC): sken účtenky, kontrola, odeslání
"""

import asyncio
import os
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel

from . import db, ocr, totem
from .products import PRODUCT_IDS, PRODUCTS

STATIC = Path(__file__).parent / "static"
ADMIN_PIN = os.environ.get("SHELLQA_PIN", "")

app = FastAPI(title="Shell Šlapanice – ceny")
db.init_db()


class Hub:
    """Seznam připojených monitorů (WebSocket)."""

    def __init__(self):
        self.clients: set[WebSocket] = set()

    async def broadcast(self, message: dict):
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


hub = Hub()


def _check_pin(pin: str | None):
    if ADMIN_PIN and pin != ADMIN_PIN:
        raise HTTPException(401, "Špatný PIN")


def _state() -> dict:
    return {"type": "prices", "products": PRODUCTS_PUBLIC, **db.get_prices()}


PRODUCTS_PUBLIC = [{"id": p["id"], "name": p["name"], "vpower": p["vpower"]} for p in PRODUCTS]


# ---------- stránky ----------

@app.get("/")
def root():
    return RedirectResponse("/admin")


@app.get("/display")
def display():
    return FileResponse(STATIC / "display.html")


@app.get("/admin")
def admin():
    return FileResponse(STATIC / "admin.html")


# ---------- API ----------

@app.get("/api/prices")
def get_prices():
    return _state()


class PricesIn(BaseModel):
    prices: dict[str, float]  # Kč, např. {"n95": 39.90}
    user: str = ""
    source: str = "manual"  # manual | ocr
    send_to_totem: bool = True


@app.post("/api/prices")
async def post_prices(body: PricesIn, x_pin: str | None = Header(None)):
    _check_pin(x_pin)
    unknown = set(body.prices) - set(PRODUCT_IDS)
    if unknown:
        raise HTTPException(400, f"Neznámé produkty: {', '.join(sorted(unknown))}")
    new = {pid: round(v * 100) for pid, v in body.prices.items()}
    bad = ocr.plausibility_warnings(new, {})  # tvrdá kontrola rozsahu
    if bad:
        raise HTTPException(400, "; ".join(bad.values()))

    history_ids = db.set_prices(new, body.user.strip() or "?", body.source)
    state = _state()
    await hub.broadcast(state)

    totem_result = {"ok": None, "message": "Neodesíláno na totem"}
    if body.send_to_totem:
        totem_result = await totem.send_prices(state["prices"])
        db.set_totem_status(history_ids, "OK" if totem_result["ok"] else f"CHYBA: {totem_result['message']}")
    return {"state": state, "totem": totem_result, "changed": len(history_ids)}


@app.post("/api/totem/resend")
async def totem_resend(x_pin: str | None = Header(None)):
    _check_pin(x_pin)
    return await totem.send_prices(db.get_prices()["prices"])


@app.get("/api/totem/status")
async def totem_status():
    return await totem.status()


@app.post("/api/ocr")
async def post_ocr(file: UploadFile = File(...), x_pin: str | None = Header(None)):
    _check_pin(x_pin)
    data = await file.read()
    try:
        text = await asyncio.to_thread(ocr.image_to_text, data)
    except ImportError as e:
        raise HTTPException(500, f"OCR není nainstalováno: {e}")
    except Exception as e:  # pytesseract.TesseractNotFoundError, chybný obrázek…
        raise HTTPException(500, f"OCR selhalo: {e}")
    found = ocr.parse_prices(text)
    current = db.get_prices()["prices"]
    return {
        "prices": {pid: found[pid] / 100 for pid in found},
        "missing": [pid for pid in PRODUCT_IDS if pid not in found],
        "warnings": ocr.plausibility_warnings(found, current),
        "text": text,
    }


@app.post("/api/check")
def check(body: PricesIn):
    """Varování k ručně zadaným cenám (bez uložení)."""
    new = {pid: round(v * 100) for pid, v in body.prices.items()}
    return {"warnings": ocr.plausibility_warnings(new, db.get_prices()["prices"])}


@app.get("/api/history")
def history(limit: int = 100):
    return db.get_history(limit)


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    hub.clients.add(websocket)
    try:
        await websocket.send_json(_state())
        while True:
            await websocket.receive_text()  # ping od klienta, jinak nic
    except WebSocketDisconnect:
        pass
    finally:
        hub.clients.discard(websocket)
