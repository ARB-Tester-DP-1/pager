// Pager – Hauptprogramm
// Pinbelegung Phase 1 (ESP32-C3-DevKitM-1), siehe README Abschnitt 4.2
#include <Arduino.h>

constexpr int PIN_SDA    = 4;
constexpr int PIN_SCL    = 5;
constexpr int PIN_MOTOR  = 6;
constexpr int PIN_LED    = 7;
constexpr int PIN_TASTER1 = 1;  // Quittieren
constexpr int PIN_TASTER2 = 3;  // Blättern

// Funktionen aus den anderen Dateien
void displayInit(int sda, int scl);
void displayText(const char* text);
void alarmInit(int pinMotor, int pinLed);
void alarmStart();
void alarmStop();
void alarmLoop();
bool lteInit();
void lteLoop();
bool radioInit();
void radioLoop();

void setup() {
  Serial.begin(115200);
  pinMode(PIN_TASTER1, INPUT_PULLUP);
  pinMode(PIN_TASTER2, INPUT_PULLUP);

  displayInit(PIN_SDA, PIN_SCL);
  alarmInit(PIN_MOTOR, PIN_LED);
  displayText("Pager startet...");

  // Phase 3 und 4:
  // lteInit();
  // radioInit();
}

void loop() {
  alarmLoop();

  if (digitalRead(PIN_TASTER1) == LOW) {
    alarmStop();
    // TODO: Quittung per MQTT senden
  }

  // lteLoop();
  // radioLoop();
}
