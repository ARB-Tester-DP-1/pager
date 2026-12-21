# Sicherheit

Wovor das System geschützt werden soll und wie.

## Bedrohungen

| Bedrohung | Folge | Schutz |
|---|---|---|
| Fremde senden Nachrichten | Fehlalarme | Login auf der Website, Passwörter für jeden MQTT-Benutzer, ACL |
| Mitlesen im Internet | Inhalte bekannt | TLS für MQTT und HTTPS |
| Gefälschter Broker | Pager nimmt falsche Nachrichten an | Pager prüft das Server-Zertifikat gegen die eigene CA |
| Gestohlener Pager | Zugang zum Broker | eigener Benutzer je Pager, sperrbar; Pager darf nur eigene Themen |
| Gefälschte Formulare (CSRF) | Nachrichten im Namen eines Angemeldeten | CSRF-Token |
| Zugangsdaten im Repository | Übernahme | `.gitignore` für `secrets.h`, `.env`, Schlüssel, `passwd` |
| Funk mitgehört oder nachgeahmt | Inhalte bekannt, Fehlalarme über Funk | **offen**: Funk ist unverschlüsselt und nicht authentifiziert |


| Maßnahme | Wo | Warum |
|---|---|---|
| TLS 1.2+ | Mosquitto, Port 8883 | verschlüsselt alle Nachrichten im Internet |
| Benutzername + Passwort | Mosquitto `password_file` | nur eigene Geräte dürfen verbinden |
| ACL | Mosquitto `acl_file` | jedes Gerät darf nur seine Themen lesen/schreiben |
| HTTPS + Login | Nginx + Backend | nur berechtigte Personen senden Nachrichten |
| Sperre nach Fehlversuchen, Rollen | Backend | Passwortraten bremsen (je Adresse und Name, Adresse über `X-Forwarded-For` nur von Nginx); nur Administratoren verwalten Benutzer |
| Passwort-Hashing | Backend | Klartextpasswörter liegen nirgends |
| WireGuard | Pi 4 ↔ Pi Zero (Variante B) | Sender hängt nicht offen im Internet |
| Firewall | Pi 4 (`ufw`) | nur 443, 8883 und ggf. 51820 offen |
| Updates | alle Pis | `sudo apt update && sudo apt full-upgrade` regelmäßig |
| Keine Geheimnisse im Repository | GitHub | `secrets.h`, `.env`, Schlüssel und `passwd` stehen in `.gitignore` |

**Hinweis Funk:** Die 433-MHz-Pakete sind unverschlüsselt. Wer in der Nähe ist und die Einstellungen kennt, kann mitlesen. Nichts Vertrauliches über Funk schicken, oder den Text später mit AES verschlüsseln (das SX1278 hat keine eingebaute Verschlüsselung, das muss die Software tun).

## Umgang mit Geheimnissen

| Geheimnis | Liegt in | Nie in |
|---|---|---|
| WLAN-, MQTT-Passwort des Pagers | `firmware/include/secrets.h` | Repository |
| Website-Einstellungen, `SECRET_KEY` | `server/web/.env` | Repository |
| `ca.key` | USB-Stick, offline | Server, Repository, Chat |
| `server.key` | `/etc/mosquitto/certs/` (nur `mosquitto` lesbar) | Repository |
| MQTT-Passwortdatei | `/etc/mosquitto/passwd` | Repository |

Versehentlich hochgeladen? Passwort **sofort ändern**. Aus dem Verlauf entfernen allein reicht nicht.
