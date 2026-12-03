# Instalace na stanici – postup

## 1. Hub (Raspberry Pi 4)
1. Nahrát **Raspberry Pi OS Lite 64-bit** přes Raspberry Pi Imager (nastavit Wi-Fi, SSH, uživatele).
2. Zkopírovat repozitář na Pi a spustit:
   ```bash
   sudo bash hub/deploy/install-hub.sh
   sudo nano /etc/shellqa.env      # PIN, token totemu
   sudo systemctl restart shellqa-hub
   ```
3. Z mobilu otevřít `http://hub.local:8000/admin` a uložit jako zástupce na plochu.
   Pokud `.local` adresy v síti nefungují, nastavte v routeru pevnou IP pro hub.

## 2. Monitory (Pi Zero 2 W)
Pro každý monitor:
```bash
sudo bash display-client/setup-kiosk.sh http://hub.local:8000/display
```
Po restartu Pi automaticky zobrazí ceny. V TV zapněte „automatické zapnutí po obnovení napájení“ (pokud ho TV umí) a vypněte úsporné režimy.

## 3. Totem (ESP32)
1. Nainstalovat **VS Code + PlatformIO**.
2. `totem-ir/include/config.example.h` → zkopírovat jako `config.h` a vyplnit Wi-Fi a `API_TOKEN` (stejný jako `SHELLQA_TOTEM_TOKEN`).
3. Připojit ESP32 přes USB:
   ```bash
   cd totem-ir
   pio run -t upload        # firmware
   pio run -t uploadfs      # data/macro.json
   ```
4. **Zjistit postup kláves:** jednou ručně změnit cenu ovladačem a zapsat přesný postup (např. `PROG` → `1` (produkt) → `3 8 9 0` → `OK`). Podle toho upravit makro.
5. **Naučit klávesy:** otevřít `http://totem-ir.local`, zadat token, namířit originální ovladač na TSOP a u každé klávesy kliknout *Naučit* a stisknout tlačítko na ovladači. Číslice 0–9 jsou potřeba vždy.
6. **Upravit makro** v téže stránce: názvy kláves musí odpovídat naučeným. `D0`–`D3` jsou číslice ceny v haléřích. Pokud totem chce cenu jen na 3 číslice nebo s desetinnou tečkou, upraví se `digits` a sekvence.
7. **Test mimo provozní dobu:** v sekci *Test ceny* odvysílat např. `{"n95":3890}` a zkontrolovat totem. Případně prodloužit `key_delay_ms`.
8. Zabudovat do krabičky u totemu (viz [wiring.md](wiring.md)) a otestovat z adminu tlačítkem *Znovu odeslat aktuální ceny na totem*.

## 4. OCR účtenky
1. Vytisknout z pokladny výpis cen paliv a vyfotit ho v adminu.
2. Pokud se nějaký produkt nenačte, rozbalte *Rozpoznaný text* a podle něj upravte `ocr_patterns` v `hub/products.py`. Ukázku účtenky přidejte do `hub/tests/test_hub.py`.
3. Do budoucna: pokud pokladna umí export cen (soubor, e-mail, API), načítat ho přímo a OCR úplně vynechat.

## Denní použití
1. Vytisknout ceny z pokladny.
2. Na mobilu otevřít admin a dát **Vyfotit účtenku**.
3. Zkontrolovat 4 ceny, pak **Pokračovat ke kontrole** a **Potvrdit a odeslat**.
4. Mrknout na totem, jestli ukazuje nové ceny.
