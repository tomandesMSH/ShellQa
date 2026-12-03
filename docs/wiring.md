# Zapojení ESP32 IR vysílače

```
                 +5V (VIN)
                    │
             ┌──────┴──────┐
            22Ω           22Ω
             │             │
          IR LED 1      IR LED 2 (+ LED 3 přes další 22Ω)
          (anoda→)      (anoda→)
             │             │
             └──────┬──────┘
                    │ kolektor
GPIO4 ──[1 kΩ]──── báze   2N2222 / BC337
                    │ emitor
                   GND

TSOP38238 (pohled zepředu, vývody dolů):  OUT  GND  VCC
   OUT → GPIO14     GND → GND     VCC → 3V3
```

- LED se napájí z **5 V** přes tranzistor. GPIO samotné by dalo jen pár mA, s tranzistorem jde přes LED ~100 mA v pulzech, takže dosah je několik metrů.
- Větve LED jsou paralelně, každá s vlastním rezistorem 22 Ω.
- Pro hodně velkou vzdálenost: 3 LED s úzkým vyzařovacím úhlem (±10°) namířené přímo na IR okénko totemu.
- TSOP stačí jen při učení kódů a pak se dá vyjmout (nebo nechat zapojený, nevadí).

## Umístění u totemu
1. Najděte IR okénko přijímače na totemu: místo, kam se míří ovladačem (bývá u spodního okraje panelu nebo u servisních dvířek).
2. Krabičku IP65 připevněte tak, aby LED „viděly“ na okénko, ideálně 1–5 m, přímo a bez skla navíc. Průhledné víko z polykarbonátu IR propouští, matné ne.
3. Napájení: 5 V adaptér z nejbližší zásuvky (stříška, osvětlení totemu). Do elektroniky totemu nezasahujte.
4. Ověřte signál Wi-Fi v místě (`/status` → `rssi` lepší než −75 dBm). Pokud nestačí, pomůže venkovní AP nebo opakovač u okna shopu.

## Pozor
- Některé totemy přijímají IR jen po odemčení (např. klávesa PROG + PIN). To se řeší v makru (`macro.json`) přidáním kláves PINu na začátek sekvence.
- Na přímém slunci IR přijímač totemu hůř přijímá. Krabičku proto dejte co nejblíž a pokud jde, do stínu.
