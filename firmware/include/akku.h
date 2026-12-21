// Akkustand: Spannung → Prozent für einen 1-Zellen-LiPo/Li-Ion (3,0–4,2 V).
// Reine Funktion ohne Arduino-Abhängigkeit, damit sie nativ getestet werden kann (#34).
#pragma once

// Kennlinie unter leichter Last (Richtwerte, nach Messung im Phase-2-Test anpassen).
inline int akkuProzent(float volt) {
  static const float V[] = {3.00f, 3.45f, 3.60f, 3.70f, 3.75f, 3.80f, 3.85f, 3.92f, 4.00f, 4.10f, 4.20f};
  static const int   P[] = {0,     5,     10,    20,    30,    40,    50,    60,    70,    85,    100};
  const int n = sizeof(V) / sizeof(V[0]);
  if (volt <= V[0]) return 0;
  if (volt >= V[n - 1]) return 100;
  for (int i = 1; i < n; i++) {
    if (volt <= V[i]) {
      float anteil = (volt - V[i - 1]) / (V[i] - V[i - 1]);
      return (int)(P[i - 1] + anteil * (P[i] - P[i - 1]) + 0.5f);
    }
  }
  return 100;
}

// Plausibel nur zwischen 2,5 V und 4,5 V. Außerhalb: kein Akku/Teiler angeschlossen.
inline bool akkuPlausibel(float volt) { return volt > 2.5f && volt < 4.5f; }
