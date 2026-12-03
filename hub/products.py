"""Definice produktů zobrazovaných na monitorech a totemu.

`id` je interní klíč (API, DB, makra v ESP32). Pořadí určuje pořadí na obrazovce.
`ocr_patterns` jsou regexy, které najdou produkt v textu z účtenky (bez diakritiky,
velkými písmeny). Doladit podle skutečné účtenky z pokladny.
"""

PRODUCTS = [
    {
        "id": "n95",
        "name": "Natural 95",
        "vpower": False,
        "ocr_patterns": [r"NAT\w*\s*95(?!.*V.?POWER)", r"BA\s*95(?!.*V.?POWER)", r"FUEL\s*SAVE\s*95"],
    },
    {
        "id": "n95vp",
        "name": "Natural 95 V-Power",
        "vpower": True,
        "ocr_patterns": [r"V.?POWER\s*(NAT\w*|95|BENZ\w*)", r"NAT\w*\s*95.*V.?POWER", r"V.?POWER\s*100"],
    },
    {
        "id": "diesel",
        "name": "Diesel",
        "vpower": False,
        "ocr_patterns": [r"^(?!.*V.?POWER).*(DIESEL|NAFTA)"],
    },
    {
        "id": "dieselvp",
        "name": "Diesel V-Power",
        "vpower": True,
        "ocr_patterns": [r"V.?POWER\s*(DIESEL|NAFTA)", r"(DIESEL|NAFTA).*V.?POWER"],
    },
]

PRODUCT_IDS = [p["id"] for p in PRODUCTS]

# Kontrola věrohodnosti (Kč/l)
MIN_PRICE = 25.0
MAX_PRICE = 60.0
MAX_DAILY_CHANGE = 3.0
