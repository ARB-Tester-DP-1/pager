// Pager – Hauptprogramm Phase 1–2 (WLAN + MQTT, Statusmeldung)
// Läuft auf beiden Varianten; die Pins stehen in include/board.h.
// Siehe docs/ANLEITUNG_C3.md bzw. docs/ANLEITUNG_LILYGO.md
#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include "board.h"
#include "secrets.h"
#include "version.h"
#include "akku.h"

// Größe des MQTT-Puffers in Byte, geprüft in server/web/tests/test_review.py
#define MQTT_PUFFER 1536

#if defined(BOARD_LILYGO)
bool pmuInit();
float pmuAkkuSpannung();
int pmuAkkuProzent();
#endif

// Funktionen aus display.cpp und alarm.cpp
void displayInit(int sda, int scl);
void displayText(const char* text);
void displayMeldung(const char* text, const char* zeitIso, bool hoch);
int displayWeiterblaettern();
void displayOn();
void displayOff();
void alarmInit(int pinMotor, int pinLed, int pinPiepser);
void alarmStart(bool prioHoch, bool istEinsatz);
bool alarmLautlos();
bool alarmLautlosUmschalten();
void alarmPiep();
void displaySetLautlos(bool l);
void alarmStop();
void alarmLoop();
bool alarmActive();

// ---------- Taster mit Entprellung, kurzem und langem Druck ----------
enum class Druck { Keiner, Kurz, Lang };

struct Taster {
  int pin;
  bool roh = HIGH, stabil = HIGH, langGemeldet = false;
  unsigned long seit = 0, gedruecktSeit = 0;
  static constexpr unsigned long LANG_MS = 1000;
  explicit Taster(int p) : pin(p) {}
  void begin() { pinMode(pin, INPUT_PULLUP); }

  // true genau einmal pro Druck (beim Herunterdrücken), für Taster 1
  bool gedrueckt() { return abfragen(false) == Druck::Kurz; }

  // Kurz: beim Loslassen vor 1 s. Lang: sobald 1 s erreicht ist (einmal).
  Druck abfragen(bool mitLang = true) {
    bool r = digitalRead(pin);
    if (r != roh) { roh = r; seit = millis(); }
    if (millis() - seit > 30 && r != stabil) {
      stabil = r;
      if (stabil == LOW) {
        gedruecktSeit = millis();
        langGemeldet = false;
        if (!mitLang) return Druck::Kurz;
      } else if (mitLang && !langGemeldet) {
        return Druck::Kurz;
      }
    }
    if (mitLang && stabil == LOW && !langGemeldet && millis() - gedruecktSeit >= LANG_MS) {
      langGemeldet = true;
      return Druck::Lang;
    }
    return Druck::Keiner;
  }
};
Taster taster1(PIN_TASTER1), taster2(PIN_TASTER2);

// ---------- MQTT ----------
WiFiClient netz;
PubSubClient mqtt(netz);
const String themaAlarm = String("pager/") + PAGER_ID + "/alarm";
const String themaAck   = String("pager/") + PAGER_ID + "/ack";
const String themaStatus = String("pager/") + PAGER_ID + "/status";
const unsigned long STATUS_INTERVALL_MS = 30UL * 60UL * 1000UL;  // alle 30 min (Website: offline nach 65 min)

// Letzte 20 msg_ids zur Doppelerkennung
String bekannt[20];
int bekanntPos = 0;
bool schonBekannt(const String& id) {
  for (const auto& b : bekannt) if (b == id) return true;
  bekannt[bekanntPos] = id;
  bekanntPos = (bekanntPos + 1) % 20;
  return false;
}

String offeneId;  // Nachricht, die noch quittiert werden muss
bool displayAn = true;

void beiNachricht(char* thema, byte* daten, unsigned int laenge) {
  JsonDocument doc;
  if (deserializeJson(doc, daten, laenge) || !doc.is<JsonObject>()) {
    Serial.println("Ungültige Nachricht verworfen");
    return;
  }
  String id = doc["msg_id"] | "";
  const char* text = doc["text"] | "";
  if (id.isEmpty() || schonBekannt(id)) return;

  Serial.printf("Nachricht %s: %s\n", id.c_str(), text);
  offeneId = id;
  displayOn();
  displayAn = true;
  displayMeldung(text, doc["time"] | "", strcmp(doc["prio"] | "normal", "hoch") == 0);
  // Einsatzmeldungen (mit Feld „einsatz“) haben eine eigene Tonfolge
  alarmStart(strcmp(doc["prio"] | "normal", "hoch") == 0, doc["einsatz"].is<JsonObject>());
}

void sendeQuittung() {
  if (offeneId.isEmpty()) return;
  JsonDocument doc;
  doc["msg_id"] = offeneId;
  doc["via"] = "wlan";
  char puffer[128];
  serializeJson(doc, puffer);
  if (mqtt.publish(themaAck.c_str(), puffer)) {
    Serial.printf("Quittung gesendet: %s\n", puffer);
    offeneId = "";
  }
}

// ---------- Status (#17) ----------
// Akkuspannung in Volt, 0 wenn nicht messbar
float akkuSpannung() {
#if defined(BOARD_LILYGO)
  return pmuAkkuSpannung();
#else
  // Spannungsteiler 100k/100k → halbe Akkuspannung am ADC; 16 Messungen mitteln
  uint32_t summe = 0;
  for (int i = 0; i < 16; i++) summe += analogReadMilliVolts(PIN_AKKU);
  return summe / 16.0f * 2.0f / 1000.0f;
#endif
}

unsigned long letzterStatus = 0;
bool statusFaellig = true;  // nach jedem (Neu-)Verbinden sofort melden

void sendeStatus() {
  JsonDocument doc;
  float v = akkuSpannung();
  if (akkuPlausibel(v)) {
    doc["battery_v"] = serialized(String(v, 2));
#if defined(BOARD_LILYGO)
    int pct = pmuAkkuProzent();
    doc["battery_pct"] = pct >= 0 ? pct : akkuProzent(v);
#else
    doc["battery_pct"] = akkuProzent(v);
#endif
  }  // ohne Akku (Phase 1 am USB) fehlen die Felder, die Website zeigt dann „–“
  doc["rssi"] = WiFi.RSSI();
  doc["lte"] = false;
  doc["fw"] = FW_VERSION;
  char puffer[160];
  serializeJson(doc, puffer);
  // retain: Die Website sieht den letzten Stand auch nach einem eigenen Neustart
  if (mqtt.publish(themaStatus.c_str(), puffer, true)) {
    Serial.printf("Status gesendet: %s\n", puffer);
    letzterStatus = millis();
    statusFaellig = false;
  }
}

void statusPruefen() {
  if (!mqtt.connected()) return;
  if (statusFaellig || millis() - letzterStatus >= STATUS_INTERVALL_MS) sendeStatus();
}

unsigned long letzterVersuch = 0;
void verbindungHalten() {
  if (WiFi.status() != WL_CONNECTED) return;  // WiFi verbindet sich selbst neu
  if (mqtt.connected()) return;
  if (millis() - letzterVersuch < 5000) return;
  letzterVersuch = millis();
  Serial.print("MQTT verbinden ... ");
  // cleanSession = false: Broker hebt Nachrichten auf, solange der Pager offline ist
  if (mqtt.connect(PAGER_ID, MQTT_USER, MQTT_PASSWORD, nullptr, 0, false, nullptr, false)) {
    mqtt.subscribe(themaAlarm.c_str(), 1);
    statusFaellig = true;
    Serial.println("ok");
  } else {
    Serial.printf("Fehler %d\n", mqtt.state());
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.printf("Pager %s auf %s\n", FW_VERSION, BOARD_NAME);
#if defined(BOARD_LILYGO)
  if (pmuInit()) Serial.printf("Akku: %.2f V\n", pmuAkkuSpannung());
#endif
  taster1.begin();
  taster2.begin();
  displayInit(PIN_SDA, PIN_SCL);
  alarmInit(PIN_MOTOR, PIN_LED, PIN_PIEPSER);
  displaySetLautlos(alarmLautlos());
  displayText("Pager startet ...");

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(beiNachricht);
  // Ganze MQTT-Pakete müssen in den Puffer passen, sonst verwirft PubSubClient sie OHNE
  // Fehlermeldung. Größte Meldung (160 Zeichen, Einsatzfelder, Umlaute) ≈ 850 Byte.
  if (!mqtt.setBufferSize(MQTT_PUFFER)) Serial.println("FEHLER: MQTT-Puffer nicht reserviert");
}

void loop() {
  verbindungHalten();
  mqtt.loop();
  statusPruefen();
  alarmLoop();

  // Taster 1: kurz = Alarm stoppen und quittieren, lang = Display ein/aus
  switch (taster1.abfragen()) {
    case Druck::Kurz:
      alarmStop();
      sendeQuittung();
      if (!displayAn) { displayOn(); displayAn = true; }
      break;
    case Druck::Lang:
      displayAn = !displayAn;
      displayAn ? displayOn() : displayOff();
      break;
    default: break;
  }
  // Taster 2: kurz = weiterblättern, lang = lautlos ein/aus
  switch (taster2.abfragen()) {
    case Druck::Kurz:
      if (!displayAn) { displayOn(); displayAn = true; }
      else displayWeiterblaettern();
      break;
    case Druck::Lang: {
      bool l = alarmLautlosUmschalten();
      displaySetLautlos(l);
      if (!l) alarmPiep();
      Serial.println(l ? "Lautlos an" : "Lautlos aus");
      break;
    }
    default: break;
  }
}
