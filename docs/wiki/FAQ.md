# FAQ

**Kann ich das ohne Hardware ausprobieren?**
Ja. Website, Broker und ein simulierter Pager laufen auf dem PC: [Schnellstart A](Schnellstart.md#a--ohne-hardware-ausprobieren-ca-30-min).

**Brauche ich einen Raspberry Pi?**
Zum Ausprobieren nein. Im Betrieb muss der Broker dauerhaft laufen und aus dem Internet erreichbar sein: Pi, alter PC oder gemieteter Server.

**C3 oder LilyGO?**
LilyGO, wenn du schnell zu funktionierender Software willst und ein längliches Gerät okay ist. C3, wenn du Laden, Spannungsregelung und Modemanschluss selbst bauen und verstehen willst. Vergleich: [Hardware-Varianten](Hardware-Varianten.md).

**Kann der Pager echte Feuerwehr-Alarme empfangen?**
Nein, und das soll er auch nicht. Fremden Funkverkehr abzuhören ist verboten, und auf BOS-Frequenzen wird nicht gesendet. Siehe [Rechtliches](Rechtliches.md).

**Wie schnell kommt eine Nachricht an?**
Über LTE-M mit eDRX bis etwa 20–25 s, über Funk bis etwa 2–3 s zusätzlich zur Verarbeitung. Die echten Werte werden in Phase 3 und 4 gemessen.

**Wie lange hält der Akku?**
Geschätzt etwa 17 Tage (C3, 1000 mAh) bzw. 46 Tage (LilyGO, 18650). Gemessen wird in Phase 2: [Stromverbrauch](Stromverbrauch.md).

**Was kostet der Betrieb?**
Die IoT-SIM: bei 1NCE einmalig 13 € für 10 Jahre (nur für Firmen), bei Simbase geschätzt ca. 4 € pro Jahr ([Konzept Mobilfunk](Konzept-Mobilfunk.md#3-sim-karte-und-tarif)). Strom für den Server, ggf. ein gemieteter Server, falls der Anschluss keine öffentliche IPv4 hat.

**Was passiert, wenn der Pager kein Netz hat?**
Der Broker hebt Nachrichten auf und liefert sie nach (persistente Sitzung). Quittungen speichert der Pager und sendet sie später. In Funkreichweite kommt die Nachricht zusätzlich per 433 MHz.

**Warum kommt eine Nachricht manchmal doppelt?**
Das ist gewollt möglich (QoS 1, zwei Wege). Der Pager erkennt Kopien an der `msg_id` und alarmiert nur einmal.

**Ist das verschlüsselt?**
MQTT und Website ja (TLS/HTTPS). Der 433-MHz-Funk nicht. Siehe [Sicherheit](Sicherheit.md).

**Warum Deutsch?**
Das Projekt entsteht auf Deutsch. Technische Bezeichner bleiben teilweise englisch.
