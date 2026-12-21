// OLED 0,96" SSD1306 über I2C (Adresse 0x3C)
// Wandelt UTF-8-Umlaute in den eingebauten CP437-Zeichensatz um und bricht Text um.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

static Adafruit_SSD1306 oled(128, 64, &Wire, -1);
static constexpr int ZEICHEN_PRO_ZEILE = 21;  // Textgröße 1: 6 px pro Zeichen
static constexpr int ZEILEN = 8;              // 8 px pro Zeile

// UTF-8 → CP437 für ä ö ü Ä Ö Ü ß, unbekannte Zeichen werden zu '?'
static String toCp437(const char* in) {
  String out;
  for (const uint8_t* p = (const uint8_t*)in; *p; ++p) {
    if (*p < 0x80) { out += (char)*p; continue; }
    if (*p == 0xC3 && p[1]) {
      switch (p[1]) {
        case 0xA4: out += (char)0x84; break;  // ä
        case 0xB6: out += (char)0x94; break;  // ö
        case 0xBC: out += (char)0x81; break;  // ü
        case 0x84: out += (char)0x8E; break;  // Ä
        case 0x96: out += (char)0x99; break;  // Ö
        case 0x9C: out += (char)0x9A; break;  // Ü
        case 0x9F: out += (char)0xE1; break;  // ß
        default:   out += '?';
      }
      ++p;
      continue;
    }
    // andere Mehrbyte-Zeichen überspringen
    out += '?';
    while ((p[1] & 0xC0) == 0x80) ++p;
  }
  return out;
}

void displayInit(int sda, int scl) {
  Wire.begin(sda, scl);
  if (!oled.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("OLED nicht gefunden");
    return;
  }
  oled.cp437(true);
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(1);
  oled.setTextWrap(false);
  oled.clearDisplay();
  oled.display();
}

// Gibt Text mit Wortumbruch aus, maximal 8 Zeilen.
// Zeilenumbrüche (\n) im Text beginnen eine neue Zeile, \r wird ignoriert.
// Passt der Text nicht, endet die letzte Zeile mit » (gleiche Regeln wie die
// Vorschau auf der Website und im Simulator).
void displayText(const char* text) {
  String rest = toCp437(text);
  rest.replace("\r", "");
  String zeilen[ZEILEN];
  int n = 0;
  bool abgeschnitten = false;
  while (rest.length()) {
    int nl = rest.indexOf('\n');
    String absatz = nl >= 0 ? rest.substring(0, nl) : rest;
    rest = nl >= 0 ? rest.substring(nl + 1) : String();
    absatz.trim();
    while (absatz.length()) {
      if (n == ZEILEN) { abgeschnitten = true; break; }
      int len = min((int)absatz.length(), ZEICHEN_PRO_ZEILE);
      if (len < (int)absatz.length()) {
        int leer = absatz.lastIndexOf(' ', len);
        if (leer > 0) len = leer;
      }
      zeilen[n++] = absatz.substring(0, len);
      absatz = absatz.substring(len);
      absatz.trim();
    }
    if (abgeschnitten) break;
  }
  if (abgeschnitten) {
    String& letzte = zeilen[ZEILEN - 1];
    while ((int)letzte.length() < ZEICHEN_PRO_ZEILE - 1) letzte += ' ';
    letzte = letzte.substring(0, ZEICHEN_PRO_ZEILE - 1) + (char)0xAF;  // » in CP437
  }
  oled.clearDisplay();
  for (int i = 0; i < n; i++) {
    oled.setCursor(0, i * 8);
    oled.print(zeilen[i]);
  }
  oled.display();
}

void displayOff() { oled.ssd1306_command(SSD1306_DISPLAYOFF); }
void displayOn()  { oled.ssd1306_command(SSD1306_DISPLAYON); }
