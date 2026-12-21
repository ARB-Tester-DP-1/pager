// Mobilfunk: SIM7080G über UART, MQTT über TLS (Phase 3)
// TODO: TinyGSM + PubSubClient, eDRX einstellen, siehe README Abschnitt 6.1
#include <Arduino.h>

bool lteInit() {
  // TODO: Modem einschalten (PWRKEY), SIM prüfen, ins Netz, MQTT verbinden
  return false;
}

void lteLoop() {
  // TODO: MQTT-Nachrichten verarbeiten, Verbindung halten
}
