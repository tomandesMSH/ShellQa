# Ceny paliv – Shell Šlapanice

Denní změna cen jedním krokem: **vyfotit účtenku z pokladny → zkontrolovat → Potvrdit a odeslat**.
Ceny se okamžitě objeví na všech monitorech a ESP32 je přes IR „naťuká“ do totemu, stejně jako originální ovladač.

```
[Účtenka] → mobil/kamera → HUB (Raspberry Pi 4) ──WebSocket──> monitory (Pi Zero 2 W + TV) ×N
                                   └──Wi-Fi──> ESP32 + IR LED u totemu → totem
```

| Složka | Co to je |
|---|---|
| `hub/` | Server (Python/FastAPI): API, OCR účtenky, historie změn, stránky `/display` a `/admin` |
| `display-client/` | Skript, který z Raspberry Pi udělá kiosk monitor |
| `totem-ir/` | Firmware ESP32 (PlatformIO): učení IR kódů z ovladače + vysílání cen |
| `docs/` | Kusovník, zapojení, instalace na stanici |

## Rychlé vyzkoušení na PC

```bash
python -m venv .venv
.venv/Scripts/pip install -r hub/requirements.txt     # Linux: .venv/bin/pip
.venv/Scripts/uvicorn hub.app:app --port 8000
```

- http://localhost:8000/admin – zadání cen (z mobilu ve stejné síti: `http://<IP-PC>:8000/admin`)
- http://localhost:8000/display – obrazovka monitoru (F11 pro celou obrazovku)

OCR z fotky navíc potřebuje Tesseract (`apt install tesseract-ocr tesseract-ocr-ces`, na Windows instalátor UB Mannheim). Bez něj funguje ruční zadání.

Testy: `.venv/Scripts/python -m pytest hub/tests`

## Nastavení (proměnné prostředí hubu)

| Proměnná | Význam |
|---|---|
| `SHELLQA_PIN` | PIN pro změnu cen v adminu (prázdné = bez PINu) |
| `SHELLQA_TOTEM_URL` | adresa ESP32, např. `http://totem-ir.local` (prázdné = totem se neovládá) |
| `SHELLQA_TOTEM_TOKEN` | sdílený token s ESP32 (`API_TOKEN` v `config.h`) |
| `SHELLQA_DB` | cesta k SQLite databázi |

## Bezpečnost změn cen

- OCR nic neodesílá samo – ceny se jen předvyplní a obsluha je musí potvrdit v souhrnu „nyní → nově“.
- Ceny mimo 25–60 Kč server odmítne. Změna o více než 3 Kč proti aktuální ceně zobrazí varování (meze jsou v `hub/products.py`).
- Každá změna se loguje: kdy, kdo, stará → nová cena a výsledek odeslání na totem. Hodí se při kontrolách zastropování.
- ESP32 nejdřív ověří, že má naučené všechny potřebné klávesy, a až potom začne vysílat. Nikdy tak neodvysílá jen část cen.

Další kroky: [docs/install.md](docs/install.md).
