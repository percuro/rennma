# Vorarbeit: Garmin-Versuch und Trainingsplanung (20./21.12.2026)

Notizen und Entscheidungen von vor der App, auf Deutsch. Was die App heute von Garmin liest und speichert, steht in [garmin.md](garmin.md).

## R0: Was liefert Garmin?

`spike/garmin_probe.py` fragt Garmins persönlichen Zugang (Personal API) einmal je Endpunkt ab und schreibt auf, wie die Antworten aufgebaut sind: Feldnamen und Typen, keine Werte.

```sh
python3 spike/garmin_probe.py --selftest   # ohne Netz
python3 spike/garmin_probe.py              # etwa 20 Abfragen, eine je Sekunde
```

- Schlüssel: `~/.config/rennma/garmin.env`, Zeile `GARMIN_API_KEY=…`, Rechte 600. Nicht in diesem Ordner und in keinem Repository.
- Bericht: `~/.cache/rennma/probe/report.md` (nur Aufbau). Die echten Antworten liegen daneben in `raw/` und können nach dem Lesen gelöscht werden.

## Was über den Zugang feststeht (Garmins Seiten und Garmins eigener Client, Stand 20.12.2026)

- Der Schlüssel wird gegen ein Token getauscht (`POST https://personal.connectapi.garmin.com/personalapitoken-service/personal-api/personal-api-key/token`, Kopfzeile `Authorization: ApiKey <Schlüssel>`); die Antwort ist das Token als Text. Es gilt 24 Stunden, ein Refresh-Token gibt es nicht. Der Schlüssel gilt je nach Wahl 30, 90, 180 oder 365 Tage; Garmin schreibt etwa eine Woche vor Ablauf eine Mail.
- Abfragen mit `Authorization: Bearer <Token>` an dieselbe Adresse. Es gibt Endpunkte für Aktivitäten (Liste, Einzelheiten, Originaldatei als ZIP), Tageswerte, Schlaf, HRV, Body Battery, VO2max, Pulszonen, Puls des Tages, Stress, Schritte, Gewicht.
- **Training Readiness kommt in Garmins Client nicht vor.** Die „Bereitschaft“ in rennma muss also ein eigener Wert aus Schlaf, HRV, Body Battery und dem eigenen Eindruck sein. Garmins FAQ nennt abgeleitete Werte aus den eigenen Daten ausdrücklich als vorgesehen.
- Grenzen für Abfragen gibt es, Zahlen nennt Garmin nicht. Wie weit die Daten zurückreichen, steht nirgends; das Skript probiert ein, zwei und fünf Jahre.
- Nur privat und nicht kommerziell, nur die eigenen Daten; für Schlüssel und Daten ist man selbst verantwortlich. Eine Pflicht zur Kennzeichnung nennt die FAQ nicht; den Wortlaut der „Supplemental Terms for Personal API Access“ haben wir nicht gefunden (Stand 21.12.2026); Garmins FAQ erlaubt ausdrücklich, die eigenen Daten langfristig und sicher in einer privaten Datenbank zu speichern.

Quellen: <https://developer.garmin.com/gc-developer-program/personal/personal-api>, <https://developer.garmin.com/gc-developer-program/personal/personal-faq/>, <https://github.com/garmin/connect-personal-api-python>

## Ergebnis des Versuchs (20.12.2026, Abend)

Alle 21 Abfragen kamen mit 200 zurück, in 200 bis 700 ms. Gelesen wurde nur der Aufbau (`report.md`), nicht die Werte.

| Frage | Befund |
|---|---|
| Aktivitäten | Liste mit Seiten (`start`, `limit`) und Datumsbereich. Je Aktivität schon in der Liste: Art (`activityType.typeKey`, mit Obergruppe `parentTypeId`), Dauer, Distanz, Höhenmeter, Puls, **Zeit in den fünf Pulszonen**, Training Effect aerob und anaerob, **Trainingsbelastung** (`activityTrainingLoad`), bei Leistungsmessung Leistung, TSS und Zonen, bei Kraft Sätze und Wiederholungen |
| Originaldatei | ZIP mit einer `.fit`-Datei. Runden und Verläufe (Tabelle „Kilometer“ im Entwurf) stehen nur dort, nicht in der Liste |
| Tageswerte | Ruhepuls, Stress, **Body Battery** (Tiefst-, Höchst-, letzter Wert, geladen, verbraucht), Schritte, Intensitätsminuten, Atmung, SpO2. 90 Tage in einer Abfrage (149 kB, 264 ms) |
| Schlaf | Dauer, Phasen, Wachzeiten, **Schlafwert** (`sleepScores.overall.value`) mit Einordnung |
| HRV | Nachtmittel, Höchstwert, Basisbereich, Status. Der Status kann „noch keine Basis“ heißen (`status: NONE`, Rückmeldung `ONBOARDING_…`), und es gibt nicht für jede Nacht einen Eintrag: Die Ansicht braucht den Zustand „Garmin lernt noch“ |
| VO2max | allgemein und fürs Rad, je mit Datum |
| Pulszonen | Grenzen der fünf Zonen, Ruhe- und Maximalpuls |
| Training Readiness | **kein Endpunkt**. Die „Bereitschaft“ wird ein eigener Wert aus Schlafwert, HRV gegen die Basis, Body Battery, Ruhepuls, Belastung der letzten Tage und dem eigenen Eindruck |
| Geplante Trainings | `…/workouts` zu einer Aktivität war leer; ein Endpunkt für den Trainingskalender ist nicht dokumentiert. Der Plan gehört rennma |
| Wie weit zurück | Aktivitäten von vor einem, zwei und fünf Jahren kommen (8, 8 und 15 in je einem Monat); ältere haben weniger Felder (keine Zonen, keine Leistung). Schlaf von vor einem Jahr kommt |
| Grenzen | keine Kopfzeilen dazu in den Antworten; bei einer Abfrage je Sekunde keine Ablehnung |

Folgen für den Entwurf:

- **Sportarten:** In den letzten fünf Aktivitäten standen vier Arten (Bouldern, Rad indoor, Skating, Kraft), nicht Laufen, Rad und Kraft wie im Beispiel. Die Diagrammfarben stehen deshalb für **Gruppen**. Entscheidung des Nutzers (20.12.2026): **Rad**, **Laufen** (mit Langlauf und Trailrunning), **Schwimmen**, **Kraft**, alles Übrige **Sonstiges**. Garmins `activityType.typeKey` wird einer Gruppe zugeordnet (über `parentTypeId` fällt z. B. `indoor_cycling` unter Rad); das Icon bleibt das der einzelnen Art.
- **Farben** (Designsprache `v7`): Schwimmen `--series-1` (Blau), Rad `--series-2` (Orange), Laufen `--series-3` (Grün), Kraft `--series-4` (Purpur); „Sonstiges“ ist schraffiert (`.other`) statt grau, weil Grau bei Rot-Grün-Schwäche wie das Grün aussieht. Eine fünfte Farbe gibt es nicht: Im dunklen Schema besteht keine die Prüfung gegen alle anderen.
- **Belastung:** Garmins Trainingsbelastung je Aktivität taugt besser als Stunden; Stunden bleiben die zweite Zahl.
- **Aktivität:** Zonen und Kennzahlen ohne FIT; die Tabelle der Runden erst, wenn die FIT-Datei gelesen wird.
- **Abgleich:** ein Token je Tag, Aktivitäten der letzten Tage und die Tageswerte in wenigen Abfragen; der erste Import seitenweise rückwärts.

## Trainingsplanung (Vorarbeit zu R2, Stand 21.12.2026)

Der Plan entsteht aus einem festen Regelwerk, nicht aus einem Modell. Noch ohne Datenbank, API und Oberfläche: eine Bibliothek aus reinen Funktionen, die später von R2 (Plan und Bewertung) und R3 (Vorschlag für heute) aufgerufen wird.

- **Quellen:** [`trainingsplanung-quellen.md`](trainingsplanung-quellen.md). Was jede Arbeit sagt, wie weit sie gelesen ist, was nur Gewohnheit ist und wo die Literatur schweigt.
- **Regelwerk:** `backend/app/services/planning/rules_v3.toml` (Fassung 1.3; `rules_v1.toml` und `rules_v2.toml` sind die älteren). 57 Regeln mit Text, Evidenzstufe und Quellen, darunter alle Stellschrauben. Zum Durchsehen gedacht; eine Änderung an Zahlen oder Texten bekommt eine neue Version.
- **Bibliothek:** `backend/app/services/planning/`. `build_frame` (Saison: Phasen, Wochenstunden, welche Sportart trägt was), `build_week` (Einheiten einer Woche aus dem Rahmen und dem, was zuletzt wirklich trainiert wurde), `suggest_today` (behalten, locker oder Pause).
- **Zielwerte und Ablauf:** `build_workout` zerlegt eine Einheit in Einwärmen, Wiederholungen, Pausen und Ausklang, jeweils mit Zielspannen aus den Schwellen (`Thresholds`). Laufen: Puls und Tempo; Rad indoor: Watt und Puls, draußen Puls; Schwimmen: Tempo je 100 m, wenn die kritische Schwimmgeschwindigkeit eingetragen ist; Trail und Langlauf: Puls und Eindruck. Eigene Eingaben gehen vor (`with_own`), Tempo- und Watt-Schwellen älter als ein halbes Jahr werden nicht verwendet. Rad gilt von November bis März als indoor (`Profile.indoor_months`).
- **Kalender:** `calendar` schreibt iCalendar mit ganztägigen Einträgen. Die Kennungen (`session_uids`) entstehen einmal mit der Woche und müssen gespeichert werden, damit Verschobenes derselbe Eintrag bleibt.
- **Workout-Dateien:** `export_workout`, Hersteller in `MAKERS`. Garmin (FIT), Wahoo ACE/BOLT 3/ROAM 3 (FIT, nur Rad), Zwift (ZWO, nur Rad), sonstige (FIT). Coros, Polar und Suunto stehen mit Begründung ohne Datei darin: In ihren Hilfeseiten fand sich am 21.12.2026 kein Import dafür. **An einem echten Gerät ist noch nichts geprüft** (`tested` ist überall falsch).
- **Ziel und Mittel sind getrennt:** Das Ziel hat eine Sportart (Triathlon, Laufen, Radfahren, Langlaufen, Trailrunning, Schwimmen). Womit trainiert wird, steht im Profil: je Sportart die Monate und eine Höchst- oder Mindestzahl an Einheiten. So kommt Langlaufen im Winter in einen Triathlon-Plan.
- **Geplant wird in Stunden und drei Intensitätsbereichen.** Garmins Trainingsbelastung bleibt die Zahl für das, was war; eine begutachtete Prüfung dieser Zahl fand sich nicht.
- **Uhr:** [`watch/`](../watch/README.md). App (holt die Workouts selbst) und Watchface für die Fenix 6; im Simulator geprüft, noch nicht auf der Uhr. Den Abruf liefert `watch_feed` in `watch.py`, einen Ersatzserver für den Simulator `scripts/watch_dev_server.py`.

Ansehen und prüfen, alles lokal (nur Standardbibliothek, Python 3.13 oder neuer):

```sh
cd backend
python3 scripts/plan_preview.py                          # die sieben Beispielsaisons
python3 scripts/plan_preview.py triathlon_winter 1 10 26  # eine davon, mit den Einheiten dieser Wochen
python3 scripts/plan_preview.py triathlon_winter 10 --steps  # dazu Ablauf und Zielwerte (erfundene Schwellen)
python3 scripts/sample_workouts.py                       # Probedateien nach ~/.cache/rennma/workouts/
python3 -m unittest discover -s tests -t .               # 139 Tests, darunter 300 erzeugte Saisons
ruff check . && ruff format --check .
```

Ändert eine Regel die Beispielpläne, schlägt `tests/test_planning_snapshots.py` an. Ist die Änderung gewollt: Pläne ansehen, dann `RENNMA_UPDATE_FIXTURES=1 python3 -m unittest tests.test_planning_snapshots`.

Der FIT-Schreiber ist ein eigener, weil die Lizenz von Garmins SDK die Weitergabe einschränkt; im Projekt liegt nichts davon. Gegenprobe nach Änderungen daran, außerhalb des Projekts: `pip download garmin-fit-sdk`, dann `Decoder(...).check_integrity()` und `.read()` auf die Probedateien. Am 21.12.2026 las er 277 erzeugte Dateien ohne Fehler.

Entscheidungen des Nutzers (21.12.2026):

- Die Woche gilt, sobald sie erzeugt ist; kein Bestätigen, Verschieben bleibt möglich. Die Tagesform schlägt weiterhin nur vor.
- Zielwerte je Einheit: Puls und Eindruck, dazu Tempo (Laufen) und Watt (Rad).
- Kraft von Anfang an, schlicht: Termin und Dauer, kein Übungsplan.
- Quellen: nur begutachtete Zeitschriften.
- Einheiten kommen als Anzeige (rennma, vorzimma), als Kalender zum Abonnieren und als Workout-Datei für Garmin und andere Hersteller mit Auswahl.
- Geräte: Garmin Fenix 6, kein Radcomputer (wenn, dann Garmin). Watt nur am Indoor-Rad, draußen Puls. Die neue Woche entsteht am Sonntagabend.
- Abgleich mit der Uhr über eine eigene Connect-IQ-App, nicht über Intervals.icu. Dazu ein Watchface: digital, dunkel, dezent, mit Training, Puls, Schritten, Sonne und Wetter; Schrift Saira Condensed, Farben Türkis und Eisblau (`watch/entwurf/`, Entwurf I, 3C).

Noch offen: Uhr-App und Watchface auf der Uhr testen, Test der Workout-Dateien auf der Fenix 6, der Weg vom Plan zur Uhr-App (`/api/watch/feed`), mehrere Ziele in einer Saison, Höhenmeter im Trail.
