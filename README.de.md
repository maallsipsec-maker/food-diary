# Ernährungs- und Symptomtagebuch

[English](README.md) · [Magyar](README.hu.md) · **Deutsch** · [Español](README.es.md) · [Français](README.fr.md) · [Polski](README.pl.md) · [Português](README.pt.md) · [中文](README.zh.md)

Eine kleine selbst gehostete Web-App, mit der Familien Mahlzeiten, Symptome und Stuhlgang eines Kindes erfassen und dem Arzt eine übersichtliche Auswertung mitgeben können. Oberfläche auf Deutsch, Englisch, Ungarisch, Spanisch, Französisch, Polnisch, Portugiesisch und Chinesisch.

- Mahlzeiten mit Zutaten, den 14 EU-Allergenen, Verdauungsauslösern (FODMAP, Histamin, Fett…) und Herkunft des Essens
- Symptome mit Stärke, Dauer und der Mahlzeit, nach der sie auftraten; Stuhlgang nach der Bristol-Skala
- Häufigkeitstabellen im Vergleich zum Gesamtdurchschnitt, mit statistischer Markierung „beobachtenswert“
- Phasen für Elimination / Wiedereinführung / Behandlung, verglichen mit dem Zeitraum davor
- Druckbarer Bericht (A4 / PDF) und ein ablaufender, schreibgeschützter Freigabelink mit QR-Code für den Arzt
- Mehrere Kinderprofile, Anmeldung mit Sitzungen, helles/dunkles Design, vollständige JSON-Sicherung

Python-Standardbibliothek + SQLite: keine externen Abhängigkeiten, der Browser lädt nichts von fremden Servern.

> **Wichtig:** Das Tagebuch liefert eine Häufigkeitsauswertung, keine Diagnose, und ersetzt keinen Arzt. Lebensmittel nur nach Rücksprache mit Allergologen oder Gastroenterologen weglassen: Ein vorzeitiger Verzicht kann Testergebnisse verfälschen. Bei akuten Symptomen (Atemnot, Schwellung von Gesicht oder Zunge, wiederholtes Erbrechen, ungewöhnliche Benommenheit) sofort den Notruf 112 wählen.

## Schnellstart (Docker)

Fertiges Image auf GitHub Packages (`ghcr.io/maallsipsec-maker/food-diary`, amd64 und arm64, bei jedem Release neu gebaut):

```
docker run -d --name food-diary --restart unless-stopped -p 127.0.0.1:8080:8080 -v naplo-data:/data \
  -e AUTH_USERS="anna:passwort1,ben:passwort2" ghcr.io/maallsipsec-maker/food-diary:latest
```

Oder mit der beiliegenden `docker-compose.yml`: `docker compose pull && docker compose up -d` (fertiges Image) bzw. `docker compose up -d --build` (aus dem Quellcode bauen). Vorher die Passwörter darin ändern. Die Datenbank liegt im Volume `naplo-data` und bleibt bei Image-Updates erhalten.

Der Container lauscht auf `127.0.0.1:8080`; davor gehört ein Reverse Proxy mit HTTPS, z. B. Caddy:

```
tagebuch.example.de {
    reverse_proxy 127.0.0.1:8080
}
```

Nicht ohne HTTPS veröffentlichen: Passwort und Sitzungscookie würden unverschlüsselt übertragen.

Hinter einem Reverse Proxy erscheint der Proxy für den Container als Gateway des Docker-Netzwerks. Diese Adresse in `TRUSTED_PROXIES` eintragen (siehe `docker network inspect`), sonst behandelt die Anmeldesperre alle Clients als eine IP.

Das Image wird von `.github/workflows/docker.yml` gebaut und veröffentlicht, sobald ein neues GitHub-Release (z. B. Tag `v1.2.0`) erscheint; manuell startbar im Tab „Actions“.

## Proxmox LXC (ohne Docker)

In einem Debian/Ubuntu-Container (Nesting nicht nötig), als root, im entpackten Ordner:

```
sh install.sh
nano /etc/naplo.env        # Passwörter setzen
systemctl enable --now naplo
```

Update auf eine neue Version im entpackten Ordner: `sh deploy.sh` (Datenbank und Passwörter bleiben erhalten).

Update mit einer einzigen Datei: `sh tools/build-deploy.sh` erzeugt `naplo-deploy.sh`, eine einzelne Datei mit dem ganzen Programm (mit Sicherung, Prüfsumme und automatischem Rollback). In den Container kopieren und `sh naplo-deploy.sh` ausführen. Sie ist ca. 170 KB groß: als Datei übertragen, Einfügen ins Terminal kann die Konsole einfrieren. Jedem GitHub-Release ist sie ebenfalls angehängt.

Der Dienst läuft als Benutzer `naplo`, die Daten liegen in `/var/lib/naplo/naplo.db`. Den Reverse Proxy auf Port 8080 des Containers zeigen lassen und den Port per Firewall nur für den Proxy öffnen. Proxmox-Container-Backups (`vzdump`) enthalten die Datenbank.

## Konfiguration

Umgebungsvariablen (`/etc/naplo.env` im LXC, `environment:` in Docker):

| Variable | Bedeutung |
|---|---|
| `AUTH_USERS` | `anna:passwort1,ben:passwort2` – Anmeldeseite mit Sitzungscookie. Kein Komma im Passwort, kein Doppelpunkt im Benutzernamen. |
| `TRUSTED_PROXIES` | IP-Adressen des Reverse Proxys (Standard `127.0.0.1,::1`). Nur von diesen wird das letzte `X-Forwarded-For`-Element für Log und Anmeldesperre übernommen. |
| `TRUST_PROXY_USER_HEADER` | z. B. `Remote-User`: Der Reverse Proxy (Authelia, Authentik…) übernimmt die Anmeldung und übergibt den Benutzernamen in diesem Header. Der Server darf dann nur über den Proxy erreichbar sein. |
| `DB_PATH` | SQLite-Datei (Standard `./data/naplo.db`; Docker: `/data/naplo.db`) |
| `HOST`, `PORT` | Standard `0.0.0.0`, `8080` |

Ohne Anmelde-Variable kann jeder auf das Tagebuch zugreifen – nur zum Testen.

## Anmeldung

- Anmeldeseite unter `/login`, Sitzungscookie (HttpOnly, SameSite=Lax, hinter HTTPS-Proxy Secure). „Angemeldet bleiben“ gilt 30 Tage, sonst 1 Tag. Bei Einträgen steht, wer sie erfasst hat. Das Abmelde-Menü bietet Abmelden auf diesem Gerät oder auf allen Geräten.
- HTTP-Basic-Auth funktioniert für Skripte (curl, Home Assistant…), aber nicht im Browser: Ein Browser würde zwischengespeicherte Basic-Daten nach dem Abmelden unbemerkt erneut senden.
- Anmeldesperre: Innerhalb von 5 Minuten führen 10 Fehlversuche pro IP und 50 insgesamt zu HTTP 429. Die Gesamtgrenze schützt gegen wechselnde IPs, kann bei einem Angriff aber auch berechtigte Anmeldungen für 5 Minuten blockieren.
- Hinter einem Proxy zeigt das Dienst-Log (`journalctl -u naplo`) die echte Client-IP, die Proxy-Adresse in Klammern; beim Start werden die vertrauenswürdigen Proxys ausgegeben.
- Übernimmt der Proxy die Anmeldung, `/r/*` und `/api/shared/*` vom Schutz ausnehmen, sonst verlangt auch der Freigabelink des Arztes eine Anmeldung.

## Bedienung

**Eintragstypen**
- Mahlzeit: Essen, Produkt/Zutaten, Menge, Zubereitung, Herkunft (hausgemacht / Großküche, Restaurant / Fertiggericht), Allergene („enthält“ und „kann Spuren enthalten“), weitere Auslöser.
- Symptom: Symptom-Schlagwörter, Stärke, nach welcher Mahlzeit, Dauer, Maßnahme.
- Stuhlgang: Bristol-Skala 1–7. Nur auffällige Konsistenz (1–2, 5–7) zählt in der Übersicht als Symptom; der Bericht zeigt die Verteilung gesondert.

**Tagebuch-Ansicht.** Standardmäßig ist nur heute ausgeklappt (bzw. der letzte Tag, falls heute nichts erfasst wurde); andere Tage zeigen eine Zusammenfassung und öffnen sich per Klick. Die Wahl „Alle Tage ausklappen“ merkt sich der Browser.

**Übersicht.** Die Tabellen zeigen „danach Symptom / insgesamt“ (z. B. `4 / 6`) neben dem Durchschnitt aller Mahlzeiten. „Beobachtenswert“ erscheint nur bei mindestens 5 Fällen, deren 95-%-Untergrenze nach Wilson noch über dem Durchschnitt liegt; seltenere Einträge sind blass. Das sind Hinweise, keine Beweise: Es werden viele Elemente verglichen, Zutaten treten gemeinsam auf, und das Zeitfenster misst auch die Tageszeit. Ein Symptom, das mit einer späteren Mahlzeit verknüpft wurde, wird dieser nicht zugerechnet, sondern nach dem Zeitfenster gezählt. Tage in einer Behandlungsphase sind standardmäßig aus den Tabellen ausgeklammert (Schalter in Übersicht und Bericht).

**Phasen.** Im Übersichts-Tab lassen sich Elimination, Wiedereinführung oder Behandlung (z. B. Antibiotikum) erfassen: was, ab wann, bis wann (leer: laufend). Das Tagebuch zeigt die laufende Phase und ihren Tag. Übersicht und Bericht vergleichen die Symptomtage jeder Phase mit einem gleich langen Zeitraum davor; bei Eliminationen wird gewarnt, wenn trotzdem ein Essen mit dem weggelassenen Bestandteil (oder Spuren davon) gegessen wurde.

**Profile.** Das Kind wird in der Kopfzeile gewählt; jede Ansicht und jeder Freigabelink zeigt nur dieses Profil. Ein Profil lässt sich nur löschen, wenn es leer und nicht das letzte ist.

**Bericht und Freigabe.** Der Tab „Übersicht für den Arzt“ öffnet den Bericht: Symptom-Ereignisse, Allergen- und Lebensmitteltabellen, Phasen, Stuhlverteilung und das vollständige Tagebuch nach Tagen. „Drucken / Als PDF speichern“ druckt auf A4. „Per Link teilen“ erzeugt einen nicht erratbaren, schreibgeschützten Link (`/r/<token>`, gültig 1, 7 oder 30 Tage), der ohne Anmeldung öffnet; gespeichert wird nur ein Hash, jeder Link kann widerrufen werden. Der Bericht zeigt das ganze Tagebuch (ohne die Namen der Erfassenden) – nur dem Arzt geben und nach dem Termin widerrufen. Freigegebene Seiten senden `X-Robots-Tag: noindex`.

**Sicherung.** Unten in der Übersicht: „Vollständige Sicherung herunterladen (JSON)“ exportiert alle Profile, Einträge und Phasen (`GET /api/export`). „Aus Datei wiederherstellen“ ergänzt nur fehlende Datensätze – nichts wird überschrieben oder gelöscht, dieselbe Datei kann also mehrfach importiert werden. Freigabelinks sind nicht enthalten. Maximale Importgröße 20 MB; ggf. das Limit des Proxys erhöhen (nginx standardmäßig 1 MB: `client_max_body_size`).

Sicherung der laufenden Datenbank in Docker:

```
docker compose exec naplo python -c "import sqlite3;s=sqlite3.connect('/data/naplo.db');d=sqlite3.connect('/data/backup.db');s.backup(d)"
```

## Sprachen

Deutsch, Englisch, Ungarisch, Spanisch, Französisch, Polnisch, Portugiesisch und Chinesisch. Die Oberfläche folgt der Browsersprache (Ungarisch, falls es dafür kein Wörterbuch gibt) und lässt sich in der Kopfzeile, auf der Anmeldeseite und im Bericht umstellen; die Wahl wird pro Browser gespeichert.

Gespeicherte Werte (Allergene, Symptome, Auslöser, Herkunft, Zubereitung, Dauer) bleiben in der Datenbank ungarisch, ein Sprachwechsel betrifft vorhandene Einträge also nie; nur ihre Anzeige wird übersetzt.

Neue Sprache hinzufügen:

1. `static/js/lang/hu.js` z. B. nach `it.js` kopieren und die Texte übersetzen. Schlüssel und Parameter wie `{n}` bleiben; `_locale` bestimmt das Datumsformat (z. B. `it-IT`).
2. Pluralformen als Objekt in einer Zeile: `"log.count.meals": {"one": "{n} pasto", "other": "{n} pasti"}`.
3. Gespeicherte Werte werden mit Schlüsseln wie `"v.alg.Tej": "Latte"` übersetzt; `python3 tools/i18n_check.py hu` gibt die vollständige Liste aus.
4. In `static/js/i18n.js`: `import it from './lang/it.js';` und in `DICTS` und `LANGS` ergänzen.
5. `python3 tools/i18n_check.py it` zeigt, was noch fehlt. Fehlende Schlüssel erscheinen auf Ungarisch.

Vom Server erzeugte Texte (Seite für abgelaufene Freigabelinks, API-Fehler) sind ungarisch; die Anmeldeseite übersetzt Fehler anhand des Statuscodes.

## Projektaufbau

Siehe [englische README](README.md#project-layout).

Die Listen für Allergene, Auslöser und Herkunft stehen an zwei Stellen: `static/js/model.js` und `server.py`. Immer beide ändern.

## Tests

`sh tests/run.sh` – jeder Test läuft mit eigener temporärer Datenbank und eigenem Port. Benötigt `pip install playwright opencv-python` und `playwright install chromium`.

## Lizenz

MIT, siehe [LICENSE](LICENSE). Die enthaltene QR-Code-Bibliothek (`static/js/vendor/qrcode.js`, qrcode-generator, © Kazuhiko Arase) steht ebenfalls unter MIT; ihr Lizenzkopf bleibt in der Datei erhalten.
