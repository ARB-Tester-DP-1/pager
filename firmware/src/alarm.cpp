// Alarm: Vibrationsmotor (über BC337), LED und Piepser, nicht blockierend.
// Der Piepser ist ein passiver Piezo-Schallwandler (Resonanz ca. 4 kHz) über 100 Ω
// direkt am GPIO; die Töne erzeugt die LEDC-PWM des ESP32.
#include <Arduino.h>
#include <Preferences.h>
#include "toene.h"

static int motorPin, ledPin, piepserPin = -1;
static bool aktiv = false, hoch = false, einsatz = false, lautlos = false;
static unsigned long start = 0;
static unsigned letzterTon = 0;
static constexpr int LEDC_KANAL = 0;
static Preferences einstellungen;

static void ton(unsigned hz) {
  if (piepserPin < 0 || hz == letzterTon) return;
  letzterTon = hz;
  ledcWriteTone(LEDC_KANAL, hz);  // 0 = aus
}

void alarmInit(int pinMotor, int pinLed, int pinPiepser) {
  motorPin = pinMotor;
  ledPin = pinLed;
  piepserPin = pinPiepser;
  pinMode(motorPin, OUTPUT);
  pinMode(ledPin, OUTPUT);
  digitalWrite(motorPin, LOW);
  digitalWrite(ledPin, LOW);
  if (piepserPin >= 0) {
    ledcSetup(LEDC_KANAL, 4000, 8);
    ledcAttachPin(piepserPin, LEDC_KANAL);
    ledcWriteTone(LEDC_KANAL, 0);
  }
  einstellungen.begin("pager", false);
  lautlos = einstellungen.getBool("lautlos", false);
}

// prioHoch: Wiederholung alle 3 s statt 10 s; istEinsatz: Tonfolge Einsatz statt Freitext
void alarmStart(bool prioHoch, bool istEinsatz) {
  aktiv = true;
  hoch = prioHoch;
  einsatz = istEinsatz;
  start = millis();
}

void alarmStop() {
  aktiv = false;
  digitalWrite(motorPin, LOW);
  digitalWrite(ledPin, LOW);
  ton(0);
}

bool alarmActive() { return aktiv; }
bool alarmLautlos() { return lautlos; }

// Lautlos umschalten, bleibt nach einem Neustart erhalten. Vibration und LED bleiben an.
bool alarmLautlosUmschalten() {
  lautlos = !lautlos;
  einstellungen.putBool("lautlos", lautlos);
  if (lautlos) ton(0);
  return lautlos;
}

// Kurzer Bestätigungston (z. B. beim Umschalten), blockiert 80 ms
void alarmPiep() {
  if (lautlos || aktiv) return;
  ton(2700);                       // gleicher Klang wie der höchste Alarmton
  delay(80);
  ton(0);
}

// Vibration/LED: 500 ms an, 500 ms aus; Tonfolge nach Art (Einsatz/Freitext) und Priorität; nach 60 s aus
void alarmLoop() {
  if (!aktiv) return;
  unsigned long t = millis() - start;
  if (t > 60000) { alarmStop(); return; }
  bool an = (t / 500) % 2 == 0;
  digitalWrite(motorPin, an);
  digitalWrite(ledPin, an);
  ton(lautlos ? 0 : tonZuZeit(einsatz, hoch, t));
}
