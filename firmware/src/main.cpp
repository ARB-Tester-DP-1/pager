// Pager – Hauptprogramm Phase 1 (WLAN + MQTT)
// Läuft auf beiden Varianten; die Pins stehen in include/board.h.
// Siehe docs/ANLEITUNG_C3.md bzw. docs/ANLEITUNG_LILYGO.md
#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include "board.h"
#include "secrets.h"

#if defined(BOARD_LILYGO)
bool pmuInit();
float pmuAkkuSpannung();
#endif

// Funktionen aus display.cpp und alarm.cpp
void displayInit(int sda, int scl);
void displayText(const char* text);
void displayOn();
void displayOff();
void alarmInit(int pinMotor, int pinLed);
void alarmStart();
void alarmStop();
void alarmLoop();
bool alarmActive();

// ---------- Taster mit Entprellung und Flankenerkennung ----------
struct Taster {
  int pin;
  bool roh = HIGH, stabil = HIGH;
  unsigned long seit = 0;
  explicit Taster(int p) : pin(p) {}
  void begin() { pinMode(pin, INPUT_PULLUP); }
  // true genau einmal pro Druck
  bool gedrueckt() {
    bool r = digitalRead(pin);
    if (r != roh) { roh = r; seit = millis(); }
    if (millis() - seit > 30 && r != stabil) {
      stabil = r;
      return stabil == LOW;
    }
    return false;
  }
};
Taster taster1(PIN_TASTER1), taster2(PIN_TASTER2);

// ---------- MQTT ----------
WiFiClient netz;
PubSubClient mqtt(netz);
const String themaAlarm = String("pager/") + PAGER_ID + "/alarm";
const String themaAck   = String("pager/") + PAGER_ID + "/ack";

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
  displayText(text);
  alarmStart();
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
    Serial.println("ok");
  } else {
    Serial.printf("Fehler %d\n", mqtt.state());
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.printf("Pager auf %s\n", BOARD_NAME);
#if defined(BOARD_LILYGO)
  if (pmuInit()) Serial.printf("Akku: %.2f V\n", pmuAkkuSpannung());
#endif
  taster1.begin();
  taster2.begin();
  displayInit(PIN_SDA, PIN_SCL);
  alarmInit(PIN_MOTOR, PIN_LED);
  displayText("Pager startet ...");

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(beiNachricht);
  mqtt.setBufferSize(512);
}

void loop() {
  verbindungHalten();
  mqtt.loop();
  alarmLoop();

  if (taster1.gedrueckt()) {
    alarmStop();
    sendeQuittung();
  }
  if (taster2.gedrueckt()) {
    displayAn = !displayAn;
    displayAn ? displayOn() : displayOff();
  }
}
