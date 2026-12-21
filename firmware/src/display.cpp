// OLED 0,96" SSD1306 über I2C (Adresse 0x3C)
// Wandelt UTF-8-Umlaute in den eingebauten CP437-Zeichensatz um und bricht Text um.
//
// Aufbau einer Meldung (wie beim s.QUAD-Pager der Feuerwehr):
//   Zeile 0:    Kopfzeile, invertiert: "21:05 21.12.   x !  ▲▼" (x = lautlos)
//   Zeile 1–7:  Text, 21 Zeichen je Zeile, Umbruch an Leerzeichen, \n = neue Zeile
//   Längere Texte werden seitenweise geblättert (7 Zeilen pro Seite).
// Website-Vorschau (templates/senden.html) und Simulator (pager_sim.py) nutzen dieselben Regeln.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

static Adafruit_SSD1306 oled(128, 64, &Wire, -1);
static constexpr int ZEICHEN_PRO_ZEILE = 21;  // Textgröße 1: 6 px pro Zeichen
static constexpr int ZEILEN = 8;              // 8 px pro Zeile
static constexpr int TEXTZEILEN = ZEILEN - 1;  // eine Zeile für die Kopfzeile
static constexpr int MAX_ZEILEN = 32;          // 160 Zeichen brauchen höchstens ca. 16

// aktuelle Meldung
static String meldZeilen[MAX_ZEILEN];
static int meldAnzahl = 0;
static int meldSeite = 0;
static String meldKopf;   // "21:05 21.12."
static bool meldHoch = false;
static bool lautlos = false;  // zeigt ein durchgestrichenes Notensymbol in der Kopfzeile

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

// Bricht Text in Zeilen zu je 21 Zeichen um. \n beginnt eine neue Zeile, \r wird ignoriert.
static int umbrechen(String rest, String* aus, int max) {
  rest.replace("\r", "");
  int n = 0;
  while (rest.length() && n < max) {
    int nl = rest.indexOf('\n');
    String absatz = nl >= 0 ? rest.substring(0, nl) : rest;
    rest = nl >= 0 ? rest.substring(nl + 1) : String();
    absatz.trim();
    while (absatz.length() && n < max) {
      int len = min((int)absatz.length(), ZEICHEN_PRO_ZEILE);
      if (len < (int)absatz.length()) {
        int leer = absatz.lastIndexOf(' ', len);
        if (leer > 0) len = leer;
      }
      aus[n++] = absatz.substring(0, len);
      absatz = absatz.substring(len);
      absatz.trim();
    }
  }
  return n;
}

// Einfacher Text ohne Kopfzeile (Startmeldungen, Fehler), höchstens 8 Zeilen
void displayText(const char* text) {
  String zeilen[ZEILEN];
  int n = umbrechen(toCp437(text), zeilen, ZEILEN);
  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  for (int i = 0; i < n; i++) {
    oled.setCursor(0, i * 8);
    oled.print(zeilen[i]);
  }
  oled.display();
}

int displaySeiten() { return meldAnzahl ? (meldAnzahl + TEXTZEILEN - 1) / TEXTZEILEN : 1; }

static void meldungZeichnen() {
  oled.clearDisplay();
  // Kopfzeile invertiert
  oled.fillRect(0, 0, 128, 8, SSD1306_WHITE);
  oled.setTextColor(SSD1306_BLACK);
  oled.setCursor(0, 0);
  oled.print(meldKopf);
  if (lautlos) { oled.setCursor(15 * 6, 0); oled.print('x'); }
  if (meldHoch) { oled.setCursor(17 * 6, 0); oled.print('!'); }
  if (meldSeite > 0) { oled.setCursor(19 * 6, 0); oled.print((char)0x1E); }                 // ▲
  if (meldSeite < displaySeiten() - 1) { oled.setCursor(20 * 6, 0); oled.print((char)0x1F); }  // ▼
  // Text der aktuellen Seite
  oled.setTextColor(SSD1306_WHITE);
  for (int i = 0; i < TEXTZEILEN; i++) {
    int z = meldSeite * TEXTZEILEN + i;
    if (z >= meldAnzahl) break;
    oled.setCursor(0, (i + 1) * 8);
    oled.print(meldZeilen[z]);
  }
  oled.display();
}

// Kopfzeile aus ISO-Zeit "2026-12-21T21:05:00+01:00" → "21:05 21.12."
static String kopfAus(const char* iso) {
  String t = iso ? iso : "";
  if (t.length() < 16 || t[10] != 'T') return "--:--";
  return t.substring(11, 16) + " " + t.substring(8, 10) + "." + t.substring(5, 7) + ".";
}

// Lautlos-Anzeige setzen; zeichnet die Meldung neu, falls eine angezeigt wird
void displaySetLautlos(bool l) {
  lautlos = l;
  if (meldAnzahl) meldungZeichnen();
}

// Neue Meldung anzeigen, beginnt auf Seite 1
void displayMeldung(const char* text, const char* zeitIso, bool hoch) {
  meldAnzahl = umbrechen(toCp437(text), meldZeilen, MAX_ZEILEN);
  meldKopf = kopfAus(zeitIso);
  meldHoch = hoch;
  meldSeite = 0;
  meldungZeichnen();
}

// Nächste Seite, nach der letzten wieder die erste. Gibt die neue Seite (0-basiert) zurück.
int displayWeiterblaettern() {
  if (!meldAnzahl) return 0;
  meldSeite = (meldSeite + 1) % displaySeiten();
  meldungZeichnen();
  return meldSeite;
}

void displayOff() { oled.ssd1306_command(SSD1306_DISPLAYOFF); }
void displayOn()  { oled.ssd1306_command(SSD1306_DISPLAYON); }
