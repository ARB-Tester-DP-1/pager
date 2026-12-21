// Tonmuster des Piepsers. Reine Funktion ohne Arduino-Abhängigkeit,
// damit sie nativ getestet und im Simulator nachgebildet werden kann.
#pragma once

// Frequenz in Hz, die zur Zeit t (ms seit Alarmbeginn) klingen soll, 0 = still.
// hoch:   Wechselton 4000/3200 Hz (je 150 ms) für 2 s, dann 1 s Pause – ähnlich einem Melder-Alarm
// normal: drei kurze Pieptöne (100 ms an, 100 ms aus) alle 5 s
inline unsigned tonZuZeit(bool hoch, unsigned long t) {
  if (hoch) {
    unsigned long p = t % 3000;
    if (p >= 2000) return 0;
    return ((p / 150) % 2 == 0) ? 4000 : 3200;
  }
  unsigned long p = t % 5000;
  if (p >= 600) return 0;
  return ((p / 100) % 2 == 0) ? 4000 : 0;
}
