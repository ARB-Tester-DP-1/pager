// Pinbelegung je Hardware-Variante.
// Die Variante wird in platformio.ini über build_flags gewählt:
//   [env:esp32-c3]               → Variante „Einzelbauteile“ (Phase 1–2)
//   [env:lilygo-t-sim7080g-s3]   → Variante „LilyGO“ (-DBOARD_LILYGO)
#pragma once

#if defined(BOARD_LILYGO)
// ---------------------------------------------------------------------------
// LilyGO T-SIM7080G-S3 (Version mit AXP2101-PMU, H606)
// Fest verdrahtet laut LilyGO-Repository „LilyGo-T-SIM7080G“:
//   Modem: PWR 41, RXD 4, TXD 5, RI 3, DTR 42
//   PMU:   SDA 15, SCL 7, IRQ 6
//   SD:    CMD 39, CLK 38, DATA 40
//   GPIO 35–37: Octal-PSRAM, NICHT verwenden
// Eigene Bauteile liegen auf den Kamera-Pins (frei, wenn keine Kamera steckt).
// VOR DEM VERDRAHTEN mit der Pinout-Grafik des Boards abgleichen, ob der Pin
// auf der Stiftleiste herausgeführt ist.
// ---------------------------------------------------------------------------
#define BOARD_NAME        "LilyGO T-SIM7080G-S3"
#define PIN_SDA           13   // OLED (+ INA219), eigener I2C-Bus „Wire“
#define PIN_SCL           21
#define PIN_MOTOR         1
#define PIN_LED           2
#define PIN_TASTER1       16   // Quittieren
#define PIN_TASTER2       17   // Blättern / lautlos
#define PIN_PIEPSER       18   // Piezo über 100 Ω; laut LilyGO-Repository Kamera-RESET, ohne Kamera frei
#define PIN_AKKU          -1   // Akkuspannung liefert die PMU

#define PIN_PMU_SDA       15   // PMU auf zweitem I2C-Bus „Wire1“
#define PIN_PMU_SCL       7
#define PIN_PMU_IRQ       6

#define PIN_MODEM_PWR     41
#define PIN_MODEM_RX      4    // ESP32 empfängt
#define PIN_MODEM_TX      5    // ESP32 sendet
#define PIN_MODEM_RI      3    // Modem meldet Daten → Weckquelle
#define PIN_MODEM_DTR     42   // HIGH erlaubt dem Modem zu schlafen (nach AT+CSCLK=1)

#define PIN_LORA_SCK      12
#define PIN_LORA_MOSI     11
#define PIN_LORA_MISO     10
#define PIN_LORA_NSS      9
#define PIN_LORA_RST      14
#define PIN_LORA_DIO0     47
#define PIN_LORA_DIO1     48

#else
// ---------------------------------------------------------------------------
// ESP32-C3-DevKitM-1 (Variante „Einzelbauteile“, Phase 1–2)
// Ab Phase 3 Wechsel auf ESP32-S3 + Waveshare-SIM7080G, siehe docs/wiki/Hardware-C3.md
// ---------------------------------------------------------------------------
#define BOARD_NAME        "ESP32-C3-DevKitM-1"
#define PIN_SDA           4
#define PIN_SCL           5
#define PIN_MOTOR         6
#define PIN_LED           7
#define PIN_TASTER1       1
#define PIN_TASTER2       3
#define PIN_PIEPSER       10   // Piezo über 100 Ω, einziger freier unkritischer Pin des C3
#define PIN_AKKU          0    // Spannungsteiler 100k/100k (ab Phase 2)
#endif
