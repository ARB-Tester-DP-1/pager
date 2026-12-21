// Vorlage für Zugangsdaten.
// Kopieren nach secrets.h und ausfüllen. secrets.h steht in .gitignore.
#pragma once

// WLAN (Phase 1)
#define WIFI_SSID      "dein-wlan"
#define WIFI_PASSWORD  "dein-passwort"

// MQTT-Broker (Raspberry Pi 4)
#define MQTT_HOST      "pager.example.dyndns.org"
#define MQTT_PORT      8883
#define MQTT_USER      "p01"
#define MQTT_PASSWORD  "geheim"
#define PAGER_ID       "p01"

// Mobilfunk (Phase 3), 1NCE
#define APN            "iot.1nce.net"

// CA-Zertifikat des Brokers (bei eigener CA)
static const char MQTT_CA_CERT[] = R"(
-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
)";
