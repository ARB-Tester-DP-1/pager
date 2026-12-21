# Schnellstart

Drei Wege, je nachdem, was du vorhast.

## A – Ohne Hardware ausprobieren (ca. 30 min)

Website, Broker und ein **simulierter Pager** laufen auf deinem PC. Du schickst eine Nachricht über die Website, der Simulator zeigt sie an und quittiert, die Website zeigt „✔ quittiert“.

**Voraussetzungen:** Python 3.10+, Mosquitto, Git.

```bash
git clone https://github.com/ARB-Tester-DP-1/pager.git
cd pager

# 1. Broker (eigenes Terminal; unter Windows läuft er meist schon als Dienst)
mosquitto -v -c server/mosquitto/lokal.conf

# 2. Website (eigenes Terminal)
cd server/web
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env
python app.py create-user anna
python app.py                     # → http://127.0.0.1:5000

# 3. Simulator (eigenes Terminal, gleiche venv)
cd tools/simulator
python pager_sim.py --manuell
```

Alles über den Simulator (Optionen, 9 Testszenarien, mehrere Pager, TLS): [Simulator](Simulator.md).

Ausführlich mit Windows-Hinweisen und Fehlertabelle: [LOKAL_TESTEN.md](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/LOKAL_TESTEN.md).

## B – Den Pager bauen

1. [Hardware-Varianten](Hardware-Varianten.md) lesen und **C3** oder **LilyGO** wählen.
2. Teile für Phase 1 bestellen ([Einkaufsliste](Einkaufsliste.md)).
3. Der Bauanleitung folgen: [C3](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md) oder [LilyGO](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_LILYGO.md).

| Phase | Ergebnis |
|---|---|
| 1 | Pager auf dem Steckbrett, Nachrichten über WLAN |
| 2 | Akkubetrieb, Stromverbrauch gemessen |
| 3 | Mobilfunk, abgesicherter Server, Website |
| 4 | zusätzlicher 433-MHz-Funkweg |
| 5 | Gehäuse, Langzeittest |

## C – Server betreiben

1. Prüfen, ob der Internetanschluss eine öffentliche IPv4-Adresse hat ([Server und Broker](Server-und-Broker.md#erreichbarkeit-aus-dem-internet)).
2. Mosquitto mit TLS, Benutzern und ACL einrichten ([Server und Broker](Server-und-Broker.md)).
3. Website hinter Nginx mit HTTPS als systemd-Dienst ([Website](Website.md#betrieb-auf-dem-server)).
