// ESP32 IR vysílač pro změnu cen na totemu.
//
// Napodobuje originální IR ovladač totemu:
//  1. LEARN  - kódy tlačítek se naučí z originálního ovladače (přijímač TSOP38238)
//  2. SEND   - hub pošle ceny, ESP32 odvysílá makro kláves pro každý produkt
//
// HTTP API (POST vyžadují hlavičku X-Token = API_TOKEN):
//   GET  /               webové rozhraní pro učení a testy
//   GET  /status         stav (JSON)
//   GET  /codes          naučené klávesy (bez raw dat)
//   POST /learn?key=OK   čeká až 15 s na stisk tlačítka originálního ovladače
//   POST /test?key=OK    odvysílá jednu klávesu
//   POST /forget?key=OK  smaže klávesu
//   GET  /macro          konfigurace makra (macro.json)
//   POST /macro          uloží novou konfiguraci makra
//   POST /prices         {"prices":{"n95":3890,...}}  ceny v haléřích

#include <Arduino.h>
#include <ArduinoJson.h>
#include <ArduinoOTA.h>
#include <ESPmDNS.h>
#include <IRrecv.h>
#include <IRsend.h>
#include <IRutils.h>
#include <LittleFS.h>
#include <WebServer.h>
#include <WiFi.h>

#include <vector>

#include "config.h"

static const char *CODES_FILE = "/codes.json";
static const char *MACRO_FILE = "/macro.json";

WebServer server(80);
IRsend irsend(IR_SEND_PIN);
IRrecv irrecv(IR_RECV_PIN, 1024, 50, true);

JsonDocument codes;   // {"OK": {"proto":"NEC","value":"0x..","bits":32,"raw":[...]}, ...}
JsonDocument macro;   // viz data/macro.json
bool rcToggle = false;
unsigned long lastSendMs = 0;
String lastSendResult = "zatím nic";

// ---------- soubory ----------

bool loadJson(const char *path, JsonDocument &doc) {
  File f = LittleFS.open(path, "r");
  if (!f) return false;
  DeserializationError err = deserializeJson(doc, f);
  f.close();
  return !err;
}

bool saveJson(const char *path, JsonDocument &doc) {
  File f = LittleFS.open(path, "w");
  if (!f) return false;
  serializeJson(doc, f);
  f.close();
  return true;
}

// ---------- pomocné ----------

bool authorized() {
  if (strlen(API_TOKEN) == 0) return true;
  if (server.header("X-Token") == API_TOKEN) return true;
  server.send(401, "application/json", "{\"error\":\"bad token\"}");
  return false;
}

bool validKeyName(const String &k) {
  if (k.length() == 0 || k.length() > 16) return false;
  for (char c : k) {
    if (!(isalnum(c) || c == '_' || c == '-')) return false;
  }
  return true;
}

void sendJson(int code, JsonDocument &doc) {
  String out;
  serializeJson(doc, out);
  server.send(code, "application/json", out);
}

void sendError(int code, const String &msg) {
  JsonDocument d;
  d["error"] = msg;
  sendJson(code, d);
}

// Odvysílá jednu naučenou klávesu. Známý protokol se posílá dekódovaně
// (spolehlivější, u RC5/RC6 se střídá toggle bit, aby šly dvě stejné číslice po sobě),
// jinak se přehraje raw záznam.
bool sendKey(const String &key) {
  JsonVariant c = codes[key];
  if (c.isNull()) return false;
  digitalWrite(STATUS_LED, HIGH);
  bool ok = false;
  decode_type_t proto = strToDecodeType(c["proto"] | "UNKNOWN");
  if (proto != decode_type_t::UNKNOWN && !hasACState(proto)) {
    uint64_t value = strtoull(c["value"] | "0", nullptr, 16);
    uint16_t bits = c["bits"] | 0;
    if (proto == decode_type_t::RC5 || proto == decode_type_t::RC5X) {
      if (rcToggle) value = irsend.toggleRC5(value);
      rcToggle = !rcToggle;
    } else if (proto == decode_type_t::RC6) {
      if (rcToggle) value = irsend.toggleRC6(value, bits);
      rcToggle = !rcToggle;
    }
    ok = irsend.send(proto, value, bits);
  }
  if (!ok) {
    JsonArray raw = c["raw"].as<JsonArray>();
    size_t len = raw.size();
    if (len > 0) {
      uint16_t *buf = new uint16_t[len];
      size_t i = 0;
      for (JsonVariant v : raw) buf[i++] = v.as<uint16_t>();
      irsend.sendRaw(buf, len, macro["khz"] | 38);
      delete[] buf;
      ok = true;
    }
  }
  digitalWrite(STATUS_LED, LOW);
  return ok;
}

// Rozvine makro produktu: "D0".."D3" = číslice ceny v haléřích (3890 -> 3,8,9,0)
bool expandMacro(const char *product, int cents, std::vector<String> &out, String &err) {
  JsonArray steps = macro["products"][product].as<JsonArray>();
  if (steps.isNull()) { err = String("makro pro ") + product + " neexistuje"; return false; }
  int digits = macro["digits"] | 4;
  char buf[12];
  snprintf(buf, sizeof(buf), "%0*d", digits, cents);
  if ((int)strlen(buf) != digits) { err = String("cena ") + cents + " nemá " + digits + " číslic"; return false; }
  for (JsonVariant s : steps) {
    String step = s.as<String>();
    if (step.length() == 2 && step[0] == 'D' && isdigit(step[1])) {
      int idx = step[1] - '0';
      if (idx >= digits) { err = String("makro používá ") + step + " ale digits=" + digits; return false; }
      step = String(buf[idx]);
    }
    if (codes[step].isNull()) { err = String("klávesa '") + step + "' není naučená"; return false; }
    out.push_back(step);
  }
  return true;
}

// ---------- handlery ----------

void handleStatus() {
  JsonDocument d;
  d["hostname"] = HOSTNAME;
  d["ip"] = WiFi.localIP().toString();
  d["rssi"] = WiFi.RSSI();
  d["uptime_s"] = millis() / 1000;
  d["keys"] = codes.as<JsonObject>().size();
  d["last_send_s_ago"] = lastSendMs ? (long)((millis() - lastSendMs) / 1000) : -1;
  d["last_send"] = lastSendResult;
  sendJson(200, d);
}

void handleCodes() {
  JsonDocument d;
  for (JsonPair kv : codes.as<JsonObject>()) {
    JsonObject o = d[kv.key()].to<JsonObject>();
    o["proto"] = kv.value()["proto"];
    o["bits"] = kv.value()["bits"];
    o["raw_len"] = kv.value()["raw"].as<JsonArray>().size();
  }
  sendJson(200, d);
}

void handleLearn() {
  if (!authorized()) return;
  String key = server.arg("key");
  if (!validKeyName(key)) return sendError(400, "neplatný název klávesy");

  decode_results results;
  irrecv.enableIRIn();
  unsigned long start = millis();
  bool got = false;
  while (millis() - start < 15000) {
    if (irrecv.decode(&results)) {
      // ignorovat opakovací rámce a šum
      if (!results.repeat && results.rawlen > 6) { got = true; break; }
      irrecv.resume();
    }
    digitalWrite(STATUS_LED, (millis() / 150) % 2);
    delay(5);
  }
  irrecv.disableIRIn();
  digitalWrite(STATUS_LED, LOW);
  if (!got) return sendError(408, "nic nepřijato - stiskněte tlačítko ovladače namířeného na přijímač");

  uint16_t len = getCorrectedRawLength(&results);
  uint16_t *raw = resultToRawArray(&results);
  JsonObject o = codes[key].to<JsonObject>();
  o["proto"] = typeToString(results.decode_type);
  o["bits"] = results.bits;
  o["value"] = uint64ToString(results.value, 16);
  JsonArray arr = o["raw"].to<JsonArray>();
  for (uint16_t i = 0; i < len; i++) arr.add(raw[i]);
  delete[] raw;
  irrecv.resume();
  saveJson(CODES_FILE, codes);

  JsonDocument d;
  d["key"] = key;
  d["proto"] = o["proto"];
  d["bits"] = results.bits;
  d["raw_len"] = len;
  sendJson(200, d);
}

void handleTest() {
  if (!authorized()) return;
  String key = server.arg("key");
  if (!sendKey(key)) return sendError(404, "klávesa není naučená");
  server.send(200, "application/json", "{\"ok\":true}");
}

void handleForget() {
  if (!authorized()) return;
  codes.remove(server.arg("key"));
  saveJson(CODES_FILE, codes);
  server.send(200, "application/json", "{\"ok\":true}");
}

void handleGetMacro() { sendJson(200, macro); }

void handlePostMacro() {
  if (!authorized()) return;
  JsonDocument d;
  if (deserializeJson(d, server.arg("plain")) || !d["products"].is<JsonObject>())
    return sendError(400, "neplatný JSON makra");
  macro = d;
  saveJson(MACRO_FILE, macro);
  server.send(200, "application/json", "{\"ok\":true}");
}

void handlePrices() {
  if (!authorized()) return;
  JsonDocument body;
  if (deserializeJson(body, server.arg("plain"))) return sendError(400, "neplatný JSON");
  JsonObject prices = body["prices"].as<JsonObject>();
  if (prices.isNull() || prices.size() == 0) return sendError(400, "chybí prices");

  // Nejdřív vše ověřit, ať se neodvysílá jen část
  std::vector<std::pair<String, std::vector<String>>> plan;
  for (JsonPair kv : prices) {
    std::vector<String> keys;
    String err;
    if (!expandMacro(kv.key().c_str(), kv.value().as<int>(), keys, err)) return sendError(409, err);
    plan.push_back({String(kv.key().c_str()), keys});
  }

  int keyDelay = macro["key_delay_ms"] | 400;
  int productDelay = macro["after_product_ms"] | 1500;
  JsonDocument d;
  JsonArray sent = d["sent"].to<JsonArray>();
  for (auto &p : plan) {
    for (auto &k : p.second) {
      sendKey(k);
      delay(keyDelay);
    }
    sent.add(p.first);
    delay(productDelay);
  }
  lastSendMs = millis();
  lastSendResult = String("odvysíláno ") + plan.size() + " produktů";
  d["ok"] = true;
  sendJson(200, d);
}

const char INDEX_HTML[] PROGMEM = R"HTML(<!doctype html><html lang="cs"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Totem IR</title>
<style>body{font-family:system-ui,Arial;margin:0;background:#f7f5ee}header{background:#FFD500;padding:12px 16px;font-weight:700}
main{max-width:640px;margin:auto;padding:16px}section{background:#fff;border:1px solid #e6e2d3;border-radius:10px;padding:14px;margin-bottom:14px}
button{padding:8px 12px;border-radius:6px;border:1px solid #aaa;background:#fff;font:inherit;cursor:pointer}
table{width:100%;border-collapse:collapse}td{padding:5px 4px;border-bottom:1px solid #eee}
input,textarea{font:inherit;padding:8px;border:1px solid #ccc;border-radius:6px;width:100%;box-sizing:border-box}
textarea{height:220px;font-family:monospace;font-size:13px}#msg{min-height:1.4em;color:#1f7a3a}.err{color:#DD1D21!important}</style></head>
<body><header>Totem IR vysílač</header><main>
<section><label>API token</label><input id="tok" type="password"><div id="st" style="font-size:13px;margin-top:8px"></div></section>
<section><b>Klávesy</b><p style="font-size:13px">Namiřte originální ovladač na přijímač, klikněte <i>Naučit</i> a do 15 s stiskněte tlačítko.</p>
<div id="msg"></div><table id="keys"></table>
<p><input id="newkey" placeholder="jiná klávesa (např. MENU)" style="width:60%"> <button onclick="learn(newkey.value.toUpperCase())">Naučit</button></p></section>
<section><b>Test ceny</b><p><input id="tp" placeholder='{"n95":3890}'></p><button onclick="testPrices()">Odvysílat</button></section>
<section><b>Makro (macro.json)</b><p style="font-size:13px">D0–D3 = číslice ceny v haléřích (38,90 → 3 8 9 0).</p>
<textarea id="mac"></textarea><p><button onclick="saveMacro()">Uložit makro</button></p></section>
</main><script>
const $=id=>document.getElementById(id);tok.value=localStorage.tok||'';tok.onchange=()=>localStorage.tok=tok.value;
const H=()=>({'X-Token':tok.value,'Content-Type':'application/json'});
function msg(t,e){$('msg').textContent=t;$('msg').className=e?'err':''}
async function post(u,b){const r=await fetch(u,{method:'POST',headers:H(),body:b||''});const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||r.status);return j}
async function load(){const m=await (await fetch('/macro')).json();mac.value=JSON.stringify(m,null,2);
const c=await (await fetch('/codes')).json();const s=await (await fetch('/status')).json();
st.textContent=`IP ${s.ip} · Wi-Fi ${s.rssi} dBm · naučeno ${s.keys} kláves · poslední: ${s.last_send}`;
const need=new Set(['0','1','2','3','4','5','6','7','8','9']);Object.values(m.products).flat().forEach(k=>{if(!/^D\d$/.test(k))need.add(k)});Object.keys(c).forEach(k=>need.add(k));
keys.innerHTML=[...need].map(k=>`<tr><td><b>${k}</b></td><td>${c[k]?c[k].proto+' ('+c[k].raw_len+')':'<span class=err>nenaučeno</span>'}</td>
<td><button onclick="learn('${k}')">Naučit</button> <button onclick="test('${k}')">Test</button> <button onclick="forget('${k}')">✕</button></td></tr>`).join('')}
async function learn(k){if(!k)return;msg('Čekám na tlačítko '+k+'…');try{const j=await post('/learn?key='+encodeURIComponent(k));msg(`Naučeno ${k}: ${j.proto}, ${j.raw_len} pulzů`);load()}catch(e){msg(e.message,1)}}
async function test(k){try{await post('/test?key='+encodeURIComponent(k));msg('Odvysíláno '+k)}catch(e){msg(e.message,1)}}
async function forget(k){try{await post('/forget?key='+encodeURIComponent(k));load()}catch(e){msg(e.message,1)}}
async function saveMacro(){try{JSON.parse(mac.value);await post('/macro',mac.value);msg('Makro uloženo');load()}catch(e){msg(e.message,1)}}
async function testPrices(){msg('Vysílám…');try{await post('/prices',JSON.stringify({prices:JSON.parse(tp.value)}));msg('Hotovo')}catch(e){msg(e.message,1)}}
load();</script></body></html>)HTML";

void handleIndex() { server.send_P(200, "text/html; charset=utf-8", INDEX_HTML); }

// ---------- setup / loop ----------

void setup() {
  Serial.begin(115200);
  pinMode(STATUS_LED, OUTPUT);
  irsend.begin();

  if (!LittleFS.begin(true)) Serial.println("LittleFS chyba");
  if (!loadJson(CODES_FILE, codes)) codes.to<JsonObject>();
  if (!loadJson(MACRO_FILE, macro)) {
    Serial.println("macro.json chybí - nahrajte: pio run -t uploadfs");
    macro["khz"] = 38;
    macro["key_delay_ms"] = 400;
    macro["after_product_ms"] = 1500;
    macro["digits"] = 4;
    macro["products"].to<JsonObject>();
  }

  WiFi.mode(WIFI_STA);
  WiFi.setHostname(HOSTNAME);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("Wi-Fi");
  for (int i = 0; i < 60 && WiFi.status() != WL_CONNECTED; i++) {
    delay(500);
    Serial.print(".");
  }
  Serial.printf("\nIP: %s\n", WiFi.localIP().toString().c_str());

  MDNS.begin(HOSTNAME);
  MDNS.addService("http", "tcp", 80);
  ArduinoOTA.setHostname(HOSTNAME);
  ArduinoOTA.setPassword(OTA_PASS);
  ArduinoOTA.begin();

  const char *hdrs[] = {"X-Token"};
  server.collectHeaders(hdrs, 1);
  server.on("/", HTTP_GET, handleIndex);
  server.on("/status", HTTP_GET, handleStatus);
  server.on("/codes", HTTP_GET, handleCodes);
  server.on("/learn", HTTP_POST, handleLearn);
  server.on("/test", HTTP_POST, handleTest);
  server.on("/forget", HTTP_POST, handleForget);
  server.on("/macro", HTTP_GET, handleGetMacro);
  server.on("/macro", HTTP_POST, handlePostMacro);
  server.on("/prices", HTTP_POST, handlePrices);
  server.begin();
}

void loop() {
  server.handleClient();
  ArduinoOTA.handle();
  // Výpadek Wi-Fi delší než 5 min -> restart
  static unsigned long offlineSince = 0;
  if (WiFi.status() != WL_CONNECTED) {
    if (!offlineSince) offlineSince = millis();
    if (millis() - offlineSince > 300000) ESP.restart();
  } else {
    offlineSince = 0;
  }
}
