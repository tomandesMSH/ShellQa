// Zkopírujte jako config.h a vyplňte. config.h se necommituje.
#pragma once

#define WIFI_SSID   "nazev-wifi"
#define WIFI_PASS   "heslo"
#define HOSTNAME    "totem-ir"          // dostupné jako http://totem-ir.local
#define API_TOKEN   "zmente-me"         // stejná hodnota jako SHELLQA_TOTEM_TOKEN na hubu
#define OTA_PASS    "zmente-me-taky"

#define IR_SEND_PIN 4    // přes tranzistor na IR LED
#define IR_RECV_PIN 14   // výstup TSOP38238 (jen pro učení kódů)
#define STATUS_LED  2    // vestavěná LED na DevKitu
