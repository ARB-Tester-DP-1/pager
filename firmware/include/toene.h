// Tonmuster des Piepsers. Reine Funktion ohne Arduino-Abhängigkeit,
// damit sie nativ getestet und im Simulator nachgebildet werden kann
// (tools/simulator/pager_sim.py, ton_zu_zeit; ein Test vergleicht beide).
#pragma once

// Zwei Tonfolgen aus je 7 Tönen à 300 ms (2,1 s), danach Pause bis zum Ende der Periode.
//   Einsatz:  aufsteigend 2100 → 2400 → 2700 Hz, zweimal, der letzte hohe Ton bleibt stehen
//   Freitext: auf und ab 2100 → 2400 → 2700 → 2400 → 2100 → 2400 → 2700 Hz
// Priorität „hoch“ wiederholt alle 3 s, „normal“ alle 10 s (bis zur Quittung, max. 60 s).
// Der Piezo ist bei ca. 4 kHz am lautesten; 2,1–2,7 kHz klingen angenehmer, sind aber leiser.
static const unsigned TOENE_EINSATZ[7]  = {2100, 2400, 2700, 2100, 2400, 2700, 2700};
static const unsigned TOENE_FREITEXT[7] = {2100, 2400, 2700, 2400, 2100, 2400, 2700};
static const unsigned long TON_SCHRITT_MS = 300;
static const unsigned long PERIODE_HOCH_MS = 3000;
static const unsigned long PERIODE_NORMAL_MS = 10000;

// Frequenz in Hz, die zur Zeit t (ms seit Alarmbeginn) klingen soll, 0 = still.
inline unsigned tonZuZeit(bool einsatz, bool hoch, unsigned long t) {
  unsigned long p = t % (hoch ? PERIODE_HOCH_MS : PERIODE_NORMAL_MS);
  unsigned long i = p / TON_SCHRITT_MS;
  if (i >= 7) return 0;
  return einsatz ? TOENE_EINSATZ[i] : TOENE_FREITEXT[i];
}
