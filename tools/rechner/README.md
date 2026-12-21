# Rechner

Kleine Python-Skripte ohne Abhängigkeiten für die Planung. Erklärungen stehen im Wiki: [Konzept Funk](../../docs/wiki/Konzept-Funk.md) und [Konzept Mobilfunk](../../docs/wiki/Konzept-Mobilfunk.md).

| Skript | Rechnet |
|---|---|
| `funk.py` | LoRa-Sendezeit, Präambel, Duty Cycle, CAD-Strom, Link-Budget, Reichweite |
| `mobilfunk.py` | Datenverbrauch über LTE-M, mittlerer Modemstrom je Keep-Alive |

```bash
python funk.py                    # Projektwerte
python funk.py --sf 10 --g-pager -10
python mobilfunk.py --keepalive 1200
python -m pytest -q               # Tests
```

Alle Ergebnisse sind Schätzungen. Nach den Messungen die Standardwerte anpassen.
