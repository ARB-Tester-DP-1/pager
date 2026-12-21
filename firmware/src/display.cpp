// OLED 0,96" SSD1306 über I2C (Adresse 0x3C)
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

static Adafruit_SSD1306 oled(128, 64, &Wire, -1);

void displayInit(int sda, int scl) {
  Wire.begin(sda, scl);
  if (!oled.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("OLED nicht gefunden");
    return;
  }
  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(1);
  oled.display();
}

void displayText(const char* text) {
  oled.clearDisplay();
  oled.setCursor(0, 0);
  oled.println(text);
  oled.display();
}
