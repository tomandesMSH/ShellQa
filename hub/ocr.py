"""Čtení cen z fotky účtenky z pokladny.

Dvě oddělené části:
- `image_to_text`  - předzpracování fotky (OpenCV) + Tesseract
- `parse_prices`   - z textu vytáhne ceny 4 produktů (testovatelné bez Tesseractu)

OCR nikdy nic neodesílá - výsledek se jen předvyplní do formuláře k ruční kontrole.
"""

import re
import unicodedata

from .products import MAX_DAILY_CHANGE, MAX_PRICE, MIN_PRICE, PRODUCTS

PRICE_RE = re.compile(r"(\d{2})\s?[,.]\s?(\d{2})(?!\d)")


def _normalize(line: str) -> str:
    """Velká písmena, bez diakritiky, typické OCR záměny."""
    s = unicodedata.normalize("NFKD", line).encode("ascii", "ignore").decode()
    s = s.upper()
    s = s.replace("V POWER", "V-POWER").replace("VPOWER", "V-POWER")
    return s


def _fix_digits(s: str) -> str:
    """Opraví časté záměny znaků v číslech (O->0, l->1, S->5, B->8)."""
    table = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "S": "5", "B": "8"})
    return re.sub(r"[\dOolISB]{2}\s?[,.]\s?[\dOolISB]{2}", lambda m: m.group(0).translate(table), s)


def parse_prices(text: str) -> dict:
    """Vrátí {product_id: cena_v_halerich} pro nalezené produkty.

    Hledá řádek s názvem produktu a cenu na stejném nebo následujícím řádku.
    Když je na řádku více částek (např. litry × cena = celkem), bere první
    částku v rozsahu MIN_PRICE..MAX_PRICE.
    """
    lines = [_normalize(l) for l in text.splitlines() if l.strip()]
    found: dict[str, int] = {}

    def price_in(line: str):
        line = _fix_digits(line)
        candidates = []
        for m in PRICE_RE.finditer(line):
            value = float(f"{m.group(1)}.{m.group(2)}")
            if not (MIN_PRICE <= value <= MAX_PRICE):
                continue
            # Jednotková cena: "x 36,40", "@ 36,40" nebo "36,40 Kč/l" má přednost (před litry)
            unit = bool(re.search(r"[X@*]\s*$", line[: m.start()])) or bool(
                re.match(r"\s*KC\s*/\s*L", line[m.end():])
            )
            candidates.append((unit, round(value * 100)))
        for unit, cents in candidates:
            if unit:
                return cents
        return candidates[0][1] if candidates else None

    # Specifičtější produkty (V-Power) nejdřív, aby "Diesel" nechytil "V-Power Diesel".
    ordered = sorted(PRODUCTS, key=lambda p: not p["vpower"])
    used_lines: set[int] = set()
    for p in ordered:
        for i, line in enumerate(lines):
            if i in used_lines:
                continue
            if any(re.search(pat, line) for pat in p["ocr_patterns"]):
                cents = price_in(line)
                if cents is None and i + 1 < len(lines):
                    cents = price_in(lines[i + 1])
                if cents is not None:
                    found[p["id"]] = cents
                    used_lines.add(i)
                    break
    return found


def plausibility_warnings(new: dict, old: dict) -> dict:
    """{product_id: "varování"} pro podezřelé ceny. Ceny v haléřích."""
    warnings = {}
    for pid, cents in new.items():
        if cents is None:
            continue
        kc = cents / 100
        if not (MIN_PRICE <= kc <= MAX_PRICE):
            warnings[pid] = f"Cena {kc:.2f} Kč je mimo rozsah {MIN_PRICE:.0f}–{MAX_PRICE:.0f} Kč"
            continue
        prev = old.get(pid)
        if prev is not None and abs(cents - prev) / 100 > MAX_DAILY_CHANGE:
            warnings[pid] = f"Změna o {(cents - prev) / 100:+.2f} Kč oproti aktuální ceně – zkontrolujte"
    return warnings


def image_to_text(data: bytes) -> str:
    """Fotka účtenky -> text. Vyžaduje nainstalovaný Tesseract (apt install tesseract-ocr tesseract-ocr-ces)."""
    import cv2
    import numpy as np
    import pytesseract

    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Soubor není obrázek")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Účtenky bývají malé písmo - zvětšit, pokud je fotka malá
    h, w = gray.shape
    if max(h, w) < 2000:
        scale = 2000 / max(h, w)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = _deskew(gray)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    bw = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)
    try:
        return pytesseract.image_to_string(bw, lang="ces+eng", config="--psm 6")
    except pytesseract.TesseractError:
        return pytesseract.image_to_string(bw, lang="eng", config="--psm 6")


def _deskew(gray):
    import cv2
    import numpy as np

    inv = cv2.bitwise_not(gray)
    thresh = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    coords = np.column_stack(np.where(thresh > 0))
    if len(coords) < 100:
        return gray
    angle = cv2.minAreaRect(coords)[-1]
    if angle > 45:
        angle -= 90
    if abs(angle) < 0.5 or abs(angle) > 20:
        return gray
    h, w = gray.shape
    m = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
    return cv2.warpAffine(gray, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
