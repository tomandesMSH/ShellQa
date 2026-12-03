# Kusovník (orientační ceny v Kč, 2026)

| Položka | ks | Kč cca | Poznámka |
|---|---|---|---|
| Raspberry Pi 4 Model B 2 GB | 1 | 1 100 | hub; stačí i Pi 3B+ (OCR bude pomalejší) |
| Zdroj USB-C 5 V/3 A + microSD 32 GB + krabička | 1 | 450 | |
| Raspberry Pi Zero 2 W | N | 450 | 1 na monitor; Chromium kiosk zvládne |
| Mini-HDMI → HDMI kabel, zdroj micro-USB 5 V/2,5 A, microSD 16 GB | N | 300 | |
| TV / monitor s HDMI | N | — | lze použít stávající; levná 32" TV ~4 000 Kč |
| ESP32 DevKit V1 (ESP32-WROOM-32) | 1 | 150 | |
| IR LED 940 nm, 5 mm (např. TSAL6200) | 3 | 30 | víc LED = větší dosah |
| Tranzistor 2N2222 / BC337 (nebo MOSFET AO3400) | 1 | 5 | |
| Rezistory 1 kΩ (báze), 2× 22 Ω (LED) | 3 | 5 | |
| IR přijímač TSOP38238 (38 kHz) | 1 | 30 | jen pro učení kódů |
| Krabička IP65 s průhledným víkem nebo IR okénkem | 1 | 200 | |
| Zdroj 5 V/1 A (do krabičky nebo USB adaptér) | 1 | 150 | |
| **Celkem bez monitorů (hub + totem + 1 monitor)** | | **~3 000** | |

Volitelně:
- **Pi Camera Module 3** (~700 Kč) – pevná čtečka účtenek u pokladny místo mobilu
- **ESP32-CAM** (~250 Kč) – fotka totemu po změně pro vizuální kontrolu

## Proč takhle (levnější varianty)
- Monitor na **Pi Zero 2 W** stojí ~750 Kč a je nejlevnější spolehlivá varianta s plnohodnotným prohlížečem.
- Ještě levnější je Android TV / Smart TV s vestavěným prohlížečem nebo kiosk aplikací (Fully Kiosk) na `http://hub.local:8000/display`. Je to ale méně spolehlivé (aktualizace, spořiče, zapnutí po výpadku proudu).
- Hub může v nouzi běžet i na jednom z monitorových Pi 4, OCR pak ale zpomalí zobrazení.
