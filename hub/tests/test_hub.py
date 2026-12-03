import os
import tempfile

import pytest

os.environ["SHELLQA_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ.pop("SHELLQA_TOTEM_URL", None)

from fastapi.testclient import TestClient  # noqa: E402

from hub import db, ocr  # noqa: E402
from hub.app import app  # noqa: E402

# Ukázková účtenka - nahradit skutečnými výtisky z pokladny
RECEIPT = """
SHELL SLAPANICE
Cenik paliv 02.12.2026
Natural 95            38,90 Kc/l
V-Power Natural 95    42.90 Kc/l
Diesel                36,40 Kc/l
V-Power Diesel        40,4O Kc/l
"""


def test_parse_prices():
    assert ocr.parse_prices(RECEIPT) == {"n95": 3890, "n95vp": 4290, "diesel": 3640, "dieselvp": 4040}


def test_parse_price_on_next_line_and_diacritics():
    text = "NATURAL 95\n1 l   39,10\nNAFTA MOTOROVÁ\n37,00 Kč\nSHELL V-POWER DIESEL 41,20"
    assert ocr.parse_prices(text) == {"n95": 3910, "diesel": 3700, "dieselvp": 4120}


def test_parse_ignores_totals_out_of_range():
    # litry × cena = celkem: bere se cena v rozsahu
    assert ocr.parse_prices("DIESEL 40,00 l x 36,40 = 1456,00") == {"diesel": 3640}


def test_plausibility():
    w = ocr.plausibility_warnings({"n95": 3890, "diesel": 9000, "dieselvp": 4500}, {"n95": 3850, "dieselvp": 4000})
    assert "n95" not in w
    assert "rozsah" in w["diesel"]
    assert "Změna" in w["dieselvp"]


@pytest.fixture
def client():
    db.init_db()
    with TestClient(app) as c:
        yield c


def test_api_set_and_broadcast(client):
    with client.websocket_connect("/ws") as ws:
        first = ws.receive_json()
        assert first["type"] == "prices" and len(first["products"]) == 4
        r = client.post("/api/prices", json={"prices": {"n95": 38.9, "diesel": 36.4}, "user": "Test"})
        assert r.status_code == 200
        body = r.json()
        assert body["totem"]["ok"] is False  # totem není nastaven
        msg = ws.receive_json()
        assert msg["prices"]["n95"] == 3890 and msg["prices"]["diesel"] == 3640

    hist = client.get("/api/history").json()
    assert {h["product"] for h in hist[:2]} == {"n95", "diesel"}
    assert hist[0]["user"] == "Test"

    # Stejná cena znovu -> žádný nový záznam historie
    r = client.post("/api/prices", json={"prices": {"n95": 38.9}, "user": "Test", "send_to_totem": False})
    assert r.json()["changed"] == 0


def test_api_rejects_bad_input(client):
    assert client.post("/api/prices", json={"prices": {"xyz": 38.9}}).status_code == 400
    assert client.post("/api/prices", json={"prices": {"n95": 389.0}}).status_code == 400


def test_pages(client):
    assert "Kč/l" in client.get("/display").text
    assert "Správa cen" in client.get("/admin").text
