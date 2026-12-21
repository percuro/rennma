# rennma auf der Uhr

Zwei Programme für die Garmin Fenix 6 Sapphire (47 mm, 260 × 260 Pixel, Connect IQ; Gerät `fenix6pro`):

- **`app/` – rennma:** holt beim Öffnen die Workouts der nächsten sieben Tage und listet sie auf. Auswählen startet die Einheit im Workout-Player der Uhr. Geschlossen schaut sie alle drei Stunden nach Änderungen und fragt dann, ob sie laden soll; Dateien selbst kann sie nur geöffnet holen.
- **`face/` – rennma Zeit:** das Watchface nach Entwurf I in Schrift 3 und Farbe C (`entwurf/`, gewählt am 21.12.2026). Große Stunde, Minuten und Datum rechts oben, Einheit des Tages, Puls, Schritte, Temperatur, nächster Sonnenauf- oder -untergang, Tage bis zum Wettkampf. Der Kranz ist die Trainingswoche ab Montag, er beginnt und endet am Datum: erledigt dick türkis, heute dick eisblau, geplant dünn, Ruhetag ein Punkt. Holt den Plan alle 30 Minuten und zeigt ihn auch ohne Handy.
- **`face/schriften.py`** macht aus Saira Condensed (SIL Open Font License) die Bitmap-Schriften in `face/resources/fonts/`; nur nötig, wenn sich Schrift oder Größe ändert.
- **`shared/`:** der Abruf, den beide benutzen. Was rennma liefert, steht in `backend/app/services/planning/watch.py`.

**Stand 21.12.2026: übersetzt und im Simulator geprüft, noch nie auf einer Uhr gelaufen.** Im Simulator gehen Abruf, Anzeige, Laden der Dateien, der letzte Stand ohne Server und das Starten einer Einheit. Speicher: Watchface 26 von 108 KB, App 16 von 1275 KB. Bild: `entwurf/simulator.png`.

## Einmal einrichten

1. Java: `sudo pacman -S jre-openjdk`
2. SDK Manager von <https://developer.garmin.com/connect-iq/sdk/> laden, starten, mit dem Garmin-Konto anmelden, die Lizenz lesen und annehmen.
3. Darin das neueste SDK laden und als aktuelles setzen, unter *Devices* die **fēnix 6 Pro / 6 Sapphire** laden.

## Bauen und ansehen

```sh
./build.sh                                             # für den Simulator
(cd ../backend && python3 scripts/watch_dev_server.py) # Beispielwoche auf 127.0.0.1
```

Der Simulator (`connectiq`) lädt `~/.cache/rennma/watch/sim/*.prg` mit `monkeydo <Datei> fenix6pro`. Dort *Settings → Use Device HTTPS Requirements* ausschalten (steht als `UseHttpsRequirements=0` in `~/.Garmin/ConnectIQ/simulator.ini`), sonst kommt -1001. `monkeydo` laufen lassen: Wird es beendet, bleibt der Simulator stehen.

Für die Uhr: `RENNMA_URL` und `RENNMA_WATCH_KEY` in `~/.config/rennma/watch.env` eintragen (chmod 600), `./build.sh watch`, dann die beiden `.prg` aus `~/.cache/rennma/watch/watch/` per USB nach `GARMIN/Apps` kopieren. Adresse und Schlüssel stecken in den fertigen Dateien; sie gehören in kein Repository.

`build.sh` legt beim ersten Mal den Schlüssel zum Signieren an: `~/.config/rennma/connectiq_key.der`.

## Was noch fehlt

- Die Adresse in rennma: `GET /api/watch/feed` und `GET /api/watch/workout/<id>.fit`, mit Schlüssel (`Authorization: Bearer …`), über HTTPS. Kommt mit R2; bis dahin zeigt die Uhr nichts Echtes.
- Erledigte Tage im Kranz brauchen die importierten Einheiten (R1, `done_days` in `watch_feed`). Bis dahin bleiben vergangene Tage dünn.
- **Schwimmen:** Der Simulator verwirft jede Workout-Datei mit der Sportart Schwimmen (Antwort 200, aber kein Workout), auch ohne Becken und Ziele; dieselbe Einheit als Laufen nimmt er. Ob die echte Uhr das auch tut, zeigt `5-schwimmen.fit` aus `backend/scripts/sample_workouts.py`.
- `Workout.getName()` liefert im Simulator nur 15 Zeichen; der Name beginnt mit dem Datum, die Art der Einheit fällt dabei weg.
- Auf der Uhr zu klären: `application/fit` als `Content-Type` (im Simulator richtig), ob Langlauf als „Custom“ startet, Lesbarkeit draußen.
