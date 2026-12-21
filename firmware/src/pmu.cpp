// Energieverwaltung AXP2101 – nur LilyGO T-SIM7080G-S3
// Aufrufe nach den Beispielen im LilyGO-Repository „LilyGo-T-SIM7080G“.
// WARNUNG laut LilyGO: DC1 (ESP32) nicht verstellen, BLDO1 (Pegelwandler zum
// Modem) nie abschalten, Spannungen anderer Bausteine nicht ändern.
#if defined(BOARD_LILYGO)
#include <Arduino.h>
#include <Wire.h>
#define XPOWERS_CHIP_AXP2101
#include <XPowersLib.h>
#include "board.h"

static XPowersPMU pmu;
static bool pmuOk = false;

bool pmuInit() {
  pmuOk = pmu.begin(Wire1, AXP2101_SLAVE_ADDRESS, PIN_PMU_SDA, PIN_PMU_SCL);
  if (!pmuOk) {
    Serial.println("PMU nicht gefunden");
    return false;
  }
  // Kein NTC auf dem Board: ohne diese Zeile blinkt die Lade-LED und es wird nicht geladen
  pmu.disableTSPinMeasure();

  // Laden: 4,2 V Ladeschluss, 500 mA (schonend für 18650 ab 2500 mAh)
  pmu.setChargeTargetVoltage(XPOWERS_AXP2101_CHG_VOL_4V2);
  pmu.setChargerConstantCurr(XPOWERS_AXP2101_CHG_CUR_500MA);

  // Messungen einschalten
  pmu.enableBattDetection();
  pmu.enableBattVoltageMeasure();
  pmu.enableVbusVoltageMeasure();
  pmu.enableSystemVoltageMeasure();
  return true;
}

// Modem-Versorgung: DC3 = SIM7080G. Wird erst in Phase 3 gebraucht.
void pmuModemPower(bool an) {
  if (!pmuOk) return;
  if (an) {
    pmu.setDC3Voltage(3000);
    pmu.enableDC3();
  } else {
    pmu.disableDC3();
  }
}

float pmuAkkuSpannung() { return pmuOk ? pmu.getBattVoltage() / 1000.0f : 0; }
int   pmuAkkuProzent()  { return pmuOk ? pmu.getBatteryPercent() : -1; }
bool  pmuLaedt()        { return pmuOk && pmu.isCharging(); }
bool  pmuUsbDa()        { return pmuOk && pmu.isVbusIn(); }
#endif
