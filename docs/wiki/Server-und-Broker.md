# Server und MQTT-Broker

Mosquitto, Zertifikate, Benutzer, Zugriffsrechte, Erreichbarkeit aus dem Internet. Die Website hat eine eigene Seite: [Website](Website.md).

## Dienste


| Dienst | Aufgabe | Port |
|---|---|---|
| Mosquitto | MQTT-Broker, Nachrichtenzentrale | 8883/TCP (TLS) |
| Nginx | HTTPS für die Website, leitet an das Backend weiter | 443/TCP |
| Backend (Python, Flask) | Login, Nachrichten, Verlauf, Quittungen | intern 5000 |
| SQLite | Benutzer, Nachrichten, Quittungen | – |
| WireGuard | VPN, nur bei Variante B | 51820/UDP |

1 GB RAM reicht für diese Dienste.

## Konfigurationen im Repository

| Datei | Zweck |
|---|---|
| [`server/mosquitto/lokal.conf`](https://github.com/ARB-Tester-DP-1/pager/blob/main/server/mosquitto/lokal.conf) | lokaler Test: Port 1883, nur `127.0.0.1`, ohne Passwort |
| [`server/mosquitto/mosquitto.conf`](https://github.com/ARB-Tester-DP-1/pager/blob/main/server/mosquitto/mosquitto.conf) | Betrieb: Port 8883, TLS, Passwortdatei, ACL, Persistenz |
| [`server/mosquitto/acl.example`](https://github.com/ARB-Tester-DP-1/pager/blob/main/server/mosquitto/acl.example) | Zugriffsrechte je Benutzer |
| [`server/wireguard/wg0.example.conf`](https://github.com/ARB-Tester-DP-1/pager/blob/main/server/wireguard/wg0.example.conf) | VPN für eine entfernte Funksendeeinheit |

## Zugriffsrechte (ACL)

| Benutzer | darf schreiben | darf lesen |
|---|---|---|
| `web` | `pager/+/alarm` | `pager/+/ack`, `pager/+/status` |
| `p01` | `pager/p01/ack`, `pager/p01/status` | `pager/p01/alarm` |
| `sender` | `sender/status` | `pager/+/alarm` |

Jeder Pager bekommt einen eigenen Benutzer. Geht ein Gerät verloren, wird nur dessen Zugang gesperrt.

## Eigene Zertifizierungsstelle (CA)


```bash
# CA (10 Jahre gültig)
openssl genrsa -out ca.key 4096
openssl req -x509 -new -key ca.key -days 3650 -out ca.crt -subj "/CN=Pager-CA"

# Server-Zertifikat für den DynDNS-Namen
openssl genrsa -out server.key 2048
openssl req -new -key server.key -out server.csr -subj "/CN=pager.example.dyndns.org"
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out server.crt -days 825 \
  -extfile <(printf "subjectAltName=DNS:pager.example.dyndns.org")

sudo cp ca.crt server.crt server.key /etc/mosquitto/certs/
sudo chown mosquitto: /etc/mosquitto/certs/server.key
```

`ca.crt` kommt in `secrets.h` (Pager) und auf die Funksendeeinheit. `ca.key` sicher aufbewahren, **nie** ins Repository.

## Benutzer und Zugriffsrechte


```bash
sudo mosquitto_passwd -c /etc/mosquitto/passwd web   # -c nur beim ersten Mal
sudo mosquitto_passwd /etc/mosquitto/passwd p01
sudo mosquitto_passwd /etc/mosquitto/passwd sender
sudo cp server/mosquitto/acl.example /etc/mosquitto/acl
sudo systemctl restart mosquitto
```

## Erreichbarkeit aus dem Internet

- **Portweiterleitung** am Router: 8883/TCP (MQTT) und 443/TCP (Website), bei Variante B zusätzlich 51820/UDP.
- **DynDNS-Name**, weil sich die öffentliche IP des Heimanschlusses ändern kann.
- Manche Anschlüsse (DS-Lite, Glasfaser mit CGNAT) haben keine eigene öffentliche IPv4-Adresse. Dann funktioniert die Portweiterleitung nicht, und Variante C (VPS) wird nötig. **Vorher beim eigenen Anschluss prüfen.**

So prüfst du deinen Anschluss: [ANLEITUNG_C3, Entscheidung vor Phase 3](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#entscheidung-vor-phase-3).

Schritt für Schritt: [ANLEITUNG_C3, 3A – Server absichern](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#3a--server-absichern).
