"""Klient pro ESP32 IR vysílač u totemu (viz totem-ir/)."""

import os

import httpx

TOTEM_URL = os.environ.get("SHELLQA_TOTEM_URL", "")  # např. http://totem-ir.local
TOTEM_TOKEN = os.environ.get("SHELLQA_TOTEM_TOKEN", "")
# Vysílání makra trvá (počet kláves × pauza) - dát dostatečný timeout
TIMEOUT_S = float(os.environ.get("SHELLQA_TOTEM_TIMEOUT", "90"))


async def send_prices(prices: dict) -> dict:
    """Pošle ceny (v haléřích) na ESP32. Vrací {"ok": bool, "message": str}."""
    if not TOTEM_URL:
        return {"ok": False, "message": "Totem není nastaven (SHELLQA_TOTEM_URL)"}
    payload = {"prices": {k: v for k, v in prices.items() if v is not None}}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
            r = await client.post(
                f"{TOTEM_URL.rstrip('/')}/prices", json=payload, headers={"X-Token": TOTEM_TOKEN}
            )
        if r.status_code == 200:
            return {"ok": True, "message": "Odvysíláno na totem"}
        return {"ok": False, "message": f"Totem odpověděl {r.status_code}: {r.text[:200]}"}
    except httpx.HTTPError as e:
        return {"ok": False, "message": f"Totem nedostupný: {e.__class__.__name__}"}


async def status() -> dict:
    if not TOTEM_URL:
        return {"ok": False, "message": "Totem není nastaven"}
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{TOTEM_URL.rstrip('/')}/status")
        return {"ok": r.status_code == 200, "message": r.text[:200]}
    except httpx.HTTPError as e:
        return {"ok": False, "message": f"Totem nedostupný: {e.__class__.__name__}"}
