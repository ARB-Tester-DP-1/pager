// Alarm: Vibrationsmotor (über BC337) und LED, nicht blockierend
#include <Arduino.h>

static int motorPin, ledPin;
static bool aktiv = false;
static unsigned long start = 0;

void alarmInit(int pinMotor, int pinLed) {
  motorPin = pinMotor;
  ledPin = pinLed;
  pinMode(motorPin, OUTPUT);
  pinMode(ledPin, OUTPUT);
  digitalWrite(motorPin, LOW);
  digitalWrite(ledPin, LOW);
}

void alarmStart() { aktiv = true; start = millis(); }

void alarmStop() {
  aktiv = false;
  digitalWrite(motorPin, LOW);
  digitalWrite(ledPin, LOW);
}

bool alarmActive() { return aktiv; }

// Muster: 500 ms an, 500 ms aus, nach 60 s automatisch aus
void alarmLoop() {
  if (!aktiv) return;
  unsigned long t = millis() - start;
  if (t > 60000) { alarmStop(); return; }
  bool an = (t / 500) % 2 == 0;
  digitalWrite(motorPin, an);
  digitalWrite(ledPin, an);
}
