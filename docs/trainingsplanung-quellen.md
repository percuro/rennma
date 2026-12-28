# Trainingsplanung: Quellen

Was die Trainingsplanung von rennma aus der Literatur übernimmt, wie gut das belegt ist und was davon nur Gewohnheit ist. Das Regelwerk selbst steht in `backend/app/services/planning/rules_v3.toml`; jede Regel dort nennt ihre Quellen mit dem Kürzel aus diesem Dokument. Ein Test hält beide zusammen: Keine Quelle im Regelwerk ohne Eintrag hier, keine Regel hier, die es dort nicht gibt.

Stand: 28.12.2026, Regelwerk 1.3 (neu: Bilanz am Morgen und am Abend, Krankheit, Verletzung, Zyklus, Empfehlung ohne Plan, Challenge). Alles aus 1.2 gilt unverändert; `rules_v1.toml` und `rules_v2.toml` bleiben als alte Fassungen liegen.

## Wie geprüft wurde

- **Nur begutachtete Zeitschriften.** Keine Blogs, keine Herstellerseiten, keine Preprints.
- **Jede Arbeit gibt es.** Alle Einträge sind bei Crossref über die DOI nachgeschlagen; Autoren, Jahr, Band und Seiten im Regelwerk stimmen mit Crossref überein (zuletzt am 28.12.2026 abgeglichen; wo Crossref Band oder Seiten fehlen, bei PubMed).
- **Lesestand je Quelle**, ehrlich angegeben:
  - **V** – Volltext frei zugänglich (PubMed Central); die Stellen mit den Zahlen, auf die sich eine Regel stützt, sind dort nachgelesen.
  - **Z** – nur die Zusammenfassung gelesen (Europe PMC). Der Volltext liegt hinter einer Bezahlschranke oder wurde nicht durchgesehen.
  - **–** – nicht gelesen; steht nur unter „Nicht verwendet“.
- Kein Volltext wurde von vorn bis hinten gelesen. Wo eine Regel an einer einzelnen Zahl hängt, ist die Quelle mit **V** gelesen oder die Regel als Ableitung oder Konvention gekennzeichnet.

## Evidenzstufen

So heißen sie im Regelwerk und so stehen sie später unter „Warum diese Einheit?“:

- **Meta-Analyse** – mehrere kontrollierte Studien zusammengefasst.
- **kontrollierte Studie** – mindestens eine Studie mit Vergleichsgruppe.
- **Beobachtung** – Kohorten, Trainingsdaten, Beschreibungen von Spitzenathleten. Zeigt, was erfolgreiche Leute tun, nicht, dass es deshalb wirkt.
- **Übersichtsarbeit** – erzählende Übersicht ohne eigene Auswertung.
- **Ableitung** – aus den Quellen gefolgert, selbst nicht geprüft. Hier steckt eigenes Urteil.
- **Konvention** – übliche Praxis, nicht belegt. Diese Zahlen sind Stellschrauben.

Von den 57 Regeln sind 3 durch Meta-Analysen gestützt, 2 durch kontrollierte Studien, 7 durch Beobachtung, 3 durch Übersichtsarbeiten; 30 sind Ableitungen und 12 Konventionen. Der Plan ist also eher eine sorgfältig begründete Konvention als angewandte Wissenschaft, und das Regelwerk sagt das an jeder Stelle dazu.

## Was sich gegenüber dem ersten Plan geändert hat

Der Plan vom 20.12.2026 zitierte einiges aus dem Gedächtnis. Beim Nachlesen stimmte Folgendes nicht oder nur halb:

1. **Frandsen 2025 ist nicht von Garmin finanziert.** Geld kam von der Aarhus University Research Foundation und der dänischen Rheumagesellschaft; Garmin half bei der Rekrutierung und „had no role“ in Auswertung und Veröffentlichung. Außerdem: Sprünge im Verhältnis akut zu chronisch (ACWR) gingen dort mit *weniger* Verletzungen einher, und das Verhältnis von Woche zu Woche zeigte keinen Zusammenhang.
2. **Menges 2026 belegt keine Austauschbarkeit von Rad und Laufen.** Die Autoren schreiben das ausdrücklich. In den Studien zur Laufleistung waren etwa 20 bis 50 % der Läufe durch Rad ersetzt; die Vertrauensbereiche sind weit, die Protokolle alt.
3. **Wang 2023 stützt vor allem kurze Tapering-Phasen.** 17 der 23 Datensätze hatten höchstens 7 Tage, nur 5 mehr. Für zwei Wochen spricht eher Bosquet 2007 und für Freizeitläufer Smyth 2021.
4. **Paquette 2018 trägt keine Regel.** Vorher-nachher-Vergleich innerhalb der Gruppen, 6 bis 9 Jugendliche je Gruppe, 4 Wochen.
5. **Sandbakk & Holmberg 2017 ist nicht im Volltext gelesen.** Die Zahlen daraus (750 bis 950 Stunden im Jahr, etwa 90 % Ausdauer, 50 bis 60 % in Ski-spezifischen Bewegungsformen) stammen aus Arbeiten, die sie zitieren (Torvik 2021, Talsnes 2020). Wie der spezifische Anteil übers Jahr wächst, zeigt Solli 2017 an einer Athletin.
6. **Neu und wichtig: Talsnes 2020.** Die einzige gefundene Studie, in der Läufer monatelang überwiegend Ski-spezifisch trainierten. Das ist die nächste Evidenz zur Frage „Langlaufen im Winter für ein Laufziel“.
7. **Lolli 2019 ist ein Editorial, Vermeire 2022 ein Kommentar.** Beide sind keine Grundlage für eine Regel. Loy 1995 und Cejuela 2011 wurden nicht gelesen.
8. **„Langlaufen übernimmt im Winter einen Großteil“ war zu viel.** Andere Sportarten ersetzen jetzt höchstens die Hälfte des lockeren Umfangs außerhalb der harten Einheiten. Bei einem Triathlon sind das im Winter rund 20 bis 25 % der Wochenzeit.
9. **Garmins HRV ist ungenauer als angenommen.** Dial 2025 nennt die Übereinstimmung der Fenix 6 mit dem EKG „poor“ (CCC 0,87, mittlerer Fehler 10,5 %). Die HRV ist deshalb nur das zweite Signal hinter dem eigenen Eindruck und wird nur gegen den eigenen Bereich gelesen.

## Grenzen des Ansatzes

- **Ein Regelwerk ist grob.** Kiely 2012 warnt ausdrücklich vor „overly simplistic rule-based decision making“ in der Periodisierung: Menschen reagieren verschieden auf dasselbe Training. Die Antwort darauf ist hier nicht mehr Rechnen, sondern dass sich jede Einheit verschieben lässt, dass der eigene Eindruck vor dem Zielwert zählt und dass die nächste Woche vom wirklich Trainierten ausgeht.
- **Fast alles stammt von Spitzen- oder gut trainierten Athleten.** Für Freizeitsportler gibt es große Beobachtungsdaten (Muniz-Pumares 2025, Smyth 2021, Frandsen 2025, Knopp 2024), aber wenige Experimente.
- **Die drei Intensitätsbereiche sind über Schwellen definiert**, die Studien über Laktat oder Atemgase bestimmen. rennma hat nur, was Garmin schätzt: Schwellenpuls, FTP und fünf Pulsbereiche. Die Grenzen kommen aus dem Schwellenpuls; fehlt er, gelten Garmins Bereiche (1 und 2 locker, 3 mittel, 4 und 5 hoch). Beides ist eine Näherung. Garmins Bereiche rechnen hier mit der Pulsreserve, nicht mit einer Schwelle, und gelten für alle Sportarten zugleich.
- **Keine Leistungsvorhersage.** Modelle wie Banister sind für Einzelne zu ungenau (Hellard 2006, Vermeire 2022) und werden nicht verwendet; ebenso wenig das Verhältnis akut zu chronisch (Impellizzeri 2020 und 2021, Frandsen 2025).

## Lücken

- **Langlaufen als Wintertraining für Läufer, Radfahrer oder Triathleten:** kein kontrollierter Versuch gefunden. Talsnes 2020 kommt am nächsten und hat keine Kontrollgruppe.
- **Entlastungswochen im Ausdauersport:** keine Studie gefunden. Was es gibt, betrifft Krafttraining.
- **Schwimmumfang bei Altersklassen-Triathleten:** keine Studie gefunden, die Häufigkeit oder Umfang des Schwimmens für sich prüft.
- **Garmins Trainingsbelastung** (`activityTrainingLoad`): keine begutachtete Prüfung gefunden. Sie wird nicht als Planungsgröße verwendet.
- **Aufteilung der Zeit im Triathlon** auf die drei Disziplinen: beschrieben, nie verglichen.
- **Garmins Schätzung von Schwellenpuls, Schwellentempo und FTP:** bei einer kurzen Suche keine begutachtete Prüfung gefunden. Eine eigene Eingabe geht deshalb immer vor.
- **Zielbereiche in Prozent der Schwelle:** Die Grenzen 90 % (Puls), 75, 85 und 95 % (Watt) und die Intervallbereiche sind abgeleitet oder üblich, nicht geprüft.
- **Phasenlängen** (6 Wochen spezifisch, 8 Wochen Aufbau): Gewohnheit.
- **Ein reiner Grundlagenblock** über Wochen, ohne Rennen am Ende: keine Studie gefunden, die ihn gegen etwas anderes prüft.
- **Reihenfolge der Schwerpunkte:** Bei Sylta 2016 war sie egal. Der Wechsel Grundlage, Schwelle, VO2max ist Gewohnheit.
- **Wiedereinstieg nach einer Pause:** Wie viel verloren geht, ist gut beschrieben; wie man am besten zurückkommt, hat keine gefundene Studie verglichen.
- **Nebenrennen mitten im Aufbau:** Untersucht ist das Tapering vor dem einen wichtigen Rennen, meist über sieben Tage. Zu zwei bis vier leichteren Tagen vor einem unwichtigen fand sich nichts.
- **Tage bis zum ersten harten Training nach einer Krankheit:** Der IOC-Konsens nennt keine Zahl, nur vier Studien berichten sie überhaupt.
- **Fristen nach einer Verletzung,** wenn die App die Verletzung nicht kennt: keine gefunden. Die Stufen hier sind vorsichtig gesetzt und ersetzen keinen ärztlichen Rat.
- **Garmins Ruhepuls als Zeichen für Überlastung:** Geprüft ist der Puls der Nacht mit anderen Geräten. Zum Zyklus liefert Garmin rennma nichts; die Tage werden von Hand eingetragen.
- **Erholung nach Rad-, Schwimm- und Langlaufrennen:** keine passende Studie gefunden; die Tage sind geschätzt. Auch wie viel eines Rennens in welchem Bereich liegt, ist geschätzt.

## Regeln und ihre Quellen

Der Text jeder Regel steht hier so, wie er im Regelwerk steht.

- `tid_mostly_low` · Beobachtung · Quellen: `seiler2010`, `muniz2024`, `sperlich2023`, `haugen2022`, `munoz2014`
  Der größte Teil der Ausdauerzeit ist locker. Wer mehr trainiert, trainiert vor allem mehr Lockeres.
- `tid_presets` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `kenneally2018`, `rosenblat2019`, `stoggl2014`, `oliveira2024`, `knopp2024`, `solli2017`, `cejuela2022`
  Zwei Verteilungen stehen zur Wahl: pyramidal (mehr mittlere als hohe Intensität) und polarisiert (mehr hohe als mittlere). Schwellenlastig ist keine davon. Die Anteile sind Voreinstellungen innerhalb der Spannen aus der Literatur.
- `tid_phase_shift` · kontrollierte Studie · Quellen: `filipas2022`, `casado2022`, `cejuela2022`, `sperlich2023`
  Im Aufbau pyramidal, in den letzten Wochen vor einem kürzeren Wettkampf polarisiert. Vor langen Wettkämpfen bleibt es pyramidal.
- `phases_layout` · Konvention aus der Praxis, nicht belegt · Quellen: `kiely2012`, `molmen2019`
  Die Saison gliedert sich vom Wettkampf rückwärts in Tapering, spezifischen Abschnitt, Aufbau und Grundlage. Die Längen sind Gewohnheit, kein Befund.
- `progression_weekly_ramp` · Konvention aus der Praxis, nicht belegt · Quellen: `buist2008`, `nielsen2014`, `frandsen2025`
  Der Umfang wächst höchstens um ein Zehntel je Woche. Belegt ist das nicht; es hält den Anstieg ruhig. Verletzungen hängen in den Daten am einzelnen Lauf, nicht an der Wochensumme.
- `progression_recovery_week` · Konvention aus der Praxis, nicht belegt · Quellen: keine
  Jede vierte Woche ist eine Entlastungswoche mit einem Viertel weniger Umfang. Für Ausdauersport fand sich dazu keine Studie; abschaltbar.
- `progression_from_actual` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `aubry2014`
  Verpasstes wird nicht nachgeholt. Die nächste Woche geht von dem aus, was zuletzt wirklich trainiert wurde. Absichtliches Überziehen vor dem Tapering bringt nichts, wenn es in Überlastung endet.
- `hard_days` · Beobachtung · Quellen: `seiler2010`, `casado2022`, `haugen2022`, `vesterinen2016`
  Höchstens zwei bis drei harte Tage je Woche und nie zwei hintereinander: harte Tage hart, lockere Tage locker.
- `run_single_session_spike` · Beobachtung · Quellen: `frandsen2025`
  Kein Lauf ist mehr als ein Zehntel länger als der längste Lauf der letzten 30 Tage. In einer Kohorte von 5.205 Läufern war die Verletzungsrate darüber 1,5- bis 2,3-mal so hoch.
- `run_continuity` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `frandsen2025`, `talsnes2020`
  Ist Laufen Teil des Ziels, bleiben auch im Winter mindestens zwei Läufe je Woche im Plan, damit der lange Lauf später ohne Sprung wachsen kann.
- `taper_volume` · Meta-Analyse · Quellen: `bosquet2007`, `wang2023`, `smyth2021`
  In den letzten ein bis zwei Wochen sinkt der Umfang schrittweise um 41 bis 60 %. Intensität und Zahl der Einheiten bleiben.
- `transfer_classes` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `tanaka1994`, `millet2002`, `millet2009`, `menges2026`, `talsnes2020`
  Wie viel ein Trainingsmittel für eine Zieldisziplin zählt: spezifisch (dasselbe), nah (Rad und Laufen füreinander), allgemein (Langlaufen für Laufen und Rad) oder gar nicht (Schwimmen und alles andere).
- `transfer_caps` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `solli2017`, `sandbakk2017`, `torvik2021`, `talsnes2020`
  Andere Sportarten ersetzen nur lockere Einheiten, nie harte samt ihrem Aufwärmen, und je näher der Wettkampf, desto weniger. Die Anteile folgen dem Muster aus dem Langlauf: in der Grundlage etwa die Hälfte spezifisch, vor dem Wettkampf 80 bis 90 %.
- `transfer_swim_specific` · Beobachtung · Quellen: `tanaka1994`, `millet2002`
  Schwimmen wird durch nichts ersetzt und ersetzt nichts: Es gibt kaum Übertragung in die eine oder andere Richtung.
- `transfer_specific_unavailable` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `tanaka1994`, `talsnes2020`
  Steht die Sportart der Zieldisziplin in diesem Zeitraum nicht zur Verfügung, übernimmt die nächstliegende ihre Zeit ganz. Das hält die Ausdauer, nicht die Technik.
- `triathlon_split` · Konvention aus der Praxis, nicht belegt · Quellen: `millet2002`, `etxebarria2019`
  Die Zeit verteilt sich nach Distanz auf Schwimmen, Rad und Laufen. Die Anteile sind eine Voreinstellung.
- `triathlon_brick` · Übersichtsarbeit · Quellen: `millet2000`
  Im spezifischen Abschnitt folgt einmal je Woche ein kurzer Lauf direkt auf das Rad: Der Wechsel kostet Laufökonomie, und daran gewöhnt man sich.
- `trail_downhill` · Übersichtsarbeit · Quellen: `bontemps2020`, `vernillo2017`, `ehrstrom2018`
  Bergab ist das Besondere am Trail. Wer es dosiert übt, verträgt es besser; im Aufbau und im spezifischen Abschnitt hat deshalb eine Einheit je Woche bewusst Bergab-Anteil.
- `strength_sessions` · Meta-Analyse · Quellen: `berryman2018`, `llanos2024a`, `llanos2024b`, `llanos2025`, `ronnestad2014`
  Krafttraining mit hohen Lasten verbessert Ökonomie und Leistung in Laufen, Rad, Langlauf und Schwimmen. Zwei Einheiten je Woche im Aufbau, eine vor dem Wettkampf.
- `today_readiness` · kontrollierte Studie · Quellen: `nuuttila2022`, `vesterinen2016`, `manresa2021`, `duking2021`, `plews2013`, `saw2016`, `dial2025`
  Vor einer harten Einheit zählt zuerst der eigene Eindruck: Ist er schlecht, heißt der Vorschlag heute locker. Eine HRV der letzten Woche unter dem eigenen Bereich ändert nur dann etwas, wenn der Eindruck fehlt oder mittelmäßig ist.
- `session_shape` · Konvention aus der Praxis, nicht belegt · Quellen: keine
  Dauer, Aufwärmen und die Länge der Intervalle sind übliche Werte, keine Befunde.
- `rest_day` · Konvention aus der Praxis, nicht belegt · Quellen: keine
  Sind alle sieben Tage möglich, bleibt einer frei. Der Tag vor dem Wettkampf bleibt frei.
- `target_ranges` · Beobachtung · Quellen: `iannetta2020`, `borszcz2018`, `inglis2020`, `mackey2021`, `jones2019`
  Zielwerte sind Spannen, keine Punkte. Feste Prozentsätze treffen die Schwellen Einzelner schlecht, und auch gemessene Schwellen streuen. Passt der Zielwert nicht zum Gefühl, zählt das Gefühl.
- `target_effort` · Beobachtung · Quellen: `seiler2006`, `stoggl2015`
  Der Eindruck auf der Skala von 0 bis 10: locker bis 4, Schwelle 5 bis 6, Intervalle ab 7. Bei Langläufern ergab das dieselbe Verteilung wie der Puls.
- `target_heart_rate` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `tonnessen2014`, `stoggl2015`, `muniz2024`
  Locker heißt unter 90 % des Schwellenpulses, Schwelle 90 bis 100 %. Ohne Schwellenpuls gelten Garmins Zonen: 1 und 2 locker, 3 Schwelle, 4 und 5 Intervalle. Bei Intervallen bis fünf Minuten hinkt der Puls nach und ist nur ein Hinweis.
- `target_pace` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `muniz2024`, `smyth2020`, `jones2019`
  Lauftempo aus dem Schwellentempo: locker bis 82 %, Schwelle 92 bis 100 %, Intervalle darüber. Nur mit einer Schwelle aus dem letzten halben Jahr.
- `target_power` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `inglis2020`, `borszcz2018`, `mackey2021`
  Watt aus der FTP, nur wo gemessen wird: locker bis 75 %, Schwelle 85 bis 95 %, Intervalle 105 bis 120 %. Die Schwelle endet unter 100 %, weil die FTP im Mittel über der Leistung liegt, die sich wirklich im Gleichgewicht halten lässt.
- `target_swim` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `dekerle2005`, `wakayoshi1992`
  Schwimmtempo aus der kritischen Schwimmgeschwindigkeit: Schwelle 90 bis 96 %, weil sie über dem wirklichen Gleichgewicht liegt. Ohne sie zählt nur der Eindruck; Puls gibt es im Wasser keinen.
- `target_terrain` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `millet2009`
  Trail und Langlauf bekommen kein Tempo: Es hängt dort am Gelände und am Schnee. Es gelten Puls und Eindruck. Garmin liefert nur einen Satz Pulszonen für alle Sportarten; auf dem Rad liegt der Puls meist niedriger als beim Laufen.
- `block_length` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `wen2019`, `bacon2013`, `sylta2016`
  Ohne Rennen plant die App einen Abschnitt von 4, 8, 12 oder 16 Wochen. In den Studien zeigen sich Wirkungen nach 4 bis 12 Wochen; die letzte Woche ist leichter, damit sie ankommen.
- `block_lead_in` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `helgerud2007`, `seiler2013`, `neal2013`
  Schwelle und VO2max stehen höchstens acht Wochen im Mittelpunkt, so lange dauern die Studien dazu. Was davor an Zeit bleibt, ist Grundlage.
- `block_renewal` · Konvention aus der Praxis, nicht belegt · Quellen: `sylta2016`
  Bis auf weiteres heißt: Alle zwölf Wochen beginnt ein neuer Abschnitt, ausgehend von dem, was du zuletzt wirklich trainiert hast. Der Wechsel der Schwerpunkte ist Gewohnheit; in einer Studie mit 63 Radfahrenden machte die Reihenfolge keinen Unterschied.
- `focus_base` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `rosenblat2025`, `seiler2010`
  Grundlage: viel Lockeres, dazu wenig Mittleres und Hartes, und der Umfang wächst langsam. Freizeitsportliche profitieren in einer Meta-Analyse eher von dieser pyramidalen Verteilung, Leistungssportliche eher von der polarisierten. Einen reinen Grundlagenblock über Wochen hat keine der Studien geprüft.
- `focus_threshold` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `londeree1997`, `neal2013`, `seiler2013`
  Schwelle: zwei Einheiten je Woche im mittleren Bereich, der Umfang bleibt. Wer wenig trainiert ist, hebt die Schwelle damit gut; bei gut Trainierten war Polarisiertes in einer kleinen Studie überlegen.
- `focus_vo2max` · Meta-Analyse · Quellen: `bacon2013`, `wen2019`, `helgerud2007`, `seiler2013`
  VO2max: zwei, bei viel Umfang drei Einheiten je Woche mit Intervallen von drei bis fünf Minuten, sonst locker. Lange Intervalle mit mindestens 15 Minuten Belastung heben die maximale Sauerstoffaufnahme am meisten.
- `focus_maintain` · Übersichtsarbeit · Quellen: `spiering2021`, `hickson1981`, `hickson1982`, `hickson1985`, `madsen1993`
  Form halten: ein Drittel weniger Zeit, aber die harten Einheiten bleiben hart. So hielt sich die maximale Sauerstoffaufnahme in Studien bis zu 15 Wochen; mit weniger Intensität ging sie zurück. Die lange Ausdauer lässt trotzdem etwas nach.
- `focus_return` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `coyle1984`, `houmard1992`, `zheng2022`
  Wiedereinstieg: zwei Wochen nur locker mit etwa 60 % des gewohnten Umfangs, dann eine mittlere Einheit je Woche, bis der alte Umfang erreicht ist. Nach zwei bis drei Wochen Pause fehlen 4 bis 7 % der maximalen Sauerstoffaufnahme, nach acht Wochen etwa 16 %. Wie man am besten zurückkommt, hat niemand geprüft.
- `focus_suggestion` · Konvention aus der Praxis, nicht belegt · Quellen: `sylta2016`
  Der Vorschlag folgt festen Regeln: nach Rennen oder Pause der Wiedereinstieg, nach viel Hartem Grundlage, nach Wochen mit fast nur Lockerem VO2max, sonst abwechselnd. Er ist eine Meinung aus deinen letzten Wochen, kein Befund.
- `side_race_taper` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `shepley1992`, `houmard1994`, `spilsbury2021`, `bosquet2007`
  Vor einem Nebenrennen werden wenige Tage leichter: kürzer und nichts Hartes. Untersucht sind sieben Tage mit deutlich weniger Umfang; kürzere, wie hier vor kurzen Rennen, sind davon abgeleitet. Der Aufbau läuft weiter.
- `side_race_load` · Konvention aus der Praxis, nicht belegt · Quellen: keine
  Das Rennen zählt als harte Einheit und mit seiner ganzen Dauer zur Woche; dafür fällt eine andere harte Einheit weg. Wie hart welche Strecke ist, ist geschätzt.
- `side_race_recovery` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `macchi2021`, `sherman1984`, `petersen2007`, `stanley2013`
  Nach einem Nebenrennen kommen lockere, kürzere Tage: zwei nach 5 km, fünf nach einem Halbmarathon, vierzehn nach einem Marathon. Nach hügeligen 20 km waren Läuferinnen und Läufer nach vier Tagen noch nicht ganz erholt, nach einem Marathon nach sieben. Für Rad, Schwimmen und Langlauf sind die Tage geschätzt.
- `impression_first` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `saw2016`, `gavriloff2018`
  Erst kommt deine Einschätzung, dann stehen die Werte der Nacht da. Das eigene Befinden bildet Belastung besser ab als Messwerte, und eine Zahl zur Nacht färbt, wie man sich danach fühlt. Gezeigt ist das an Menschen mit Schlafstörung.
- `night_short` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `craven2022`, `nuuttila2024`
  Eine kurze Nacht und ein erhöhter Ruhepuls machen eine harte Einheit nur zusammen leichter, und nur, wenn deine Einschätzung fehlt oder mittelmäßig ist. Nach höchstens sechs Stunden Schlaf war die Leistung im Schnitt um gut sieben Prozent geringer, am Morgen kaum. Beim Ruhepuls allein ist der Zusammenhang schwach.
- `shown_only` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `siepe2025`
  Body Battery und Stress stehen da, entscheiden aber nichts. In einer Studie mit 781 Studierenden passte der Stresswert von Garmin bei den meisten nicht zum eigenen Empfinden.
- `exertion_counts` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `haddad2017`
  Was du mit 7 von 10 oder mehr bewertest, zählt als harter Tag, auch wenn der Puls es nicht zeigt, etwa bei Kraft. Die Skala ist gut geprüft, die Grenze bei 7 ist unsere.
- `illness_rest` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `schwellnus2022`, `weidner1998`
  Bei Fieber, Husten in der Brust, Gliederschmerzen oder Magen-Darm ist Pause. Bei Schnupfen oder Halsweh höchstens kurz und locker: Bei einem Schnupfenvirus verlängerte mäßiges Training die Beschwerden nicht, geprüft an nur 50 Personen. Welche Belastung bei leichter Erkrankung sicher ist, weiß laut IOC-Konsens niemand genau.
- `illness_return` · Konvention aus der Praxis, nicht belegt · Quellen: `schwellnus2022`, `snyders2022`
  Nach leichter Krankheit kommen zwei lockere Tage, nach starker so viele, wie sie gedauert hat, mindestens zwei und höchstens sieben. Erst dann wieder hart. Belegt ist, stufenweise und nach Beschwerden zurückzukommen; eine feste Zahl von Tagen nennt der IOC-Konsens nicht, diese hier ist unsere.
- `injury_sport` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `ardern2016`, `menges2026`
  Eine Verletzung sperrt nur die Sportart, die du nennst. Deine Form sinkt dadurch nicht. Was geht, bleibt locker im Plan: Rad statt Laufen brachte bei Gesunden keinen belegten Nachteil für die Ausdauer, aber nur in sieben kleinen Studien.
- `injury_pain` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `silbernagel2007`, `smith2017`
  Etwas Schmerz beim Training heißt nicht aufhören, deutlicher Schmerz schon. Mit Schmerzkontrolle weiter zu laufen schadete bei Beschwerden der Achillessehne nicht; das waren 38 Personen mit genau dieser Verletzung.
- `injury_return` · Konvention aus der Praxis, nicht belegt · Quellen: `ardern2016`
  Zurück geht es in Stufen: erst eine Woche mit etwa der halben üblichen Dauer, hart frühestens nach zwei Wochen ohne deutliche Schmerzen. Nach weniger als einer Woche Pause genügen drei lockere Tage. Dass es stufenweise gehen soll, ist Konsens; die Fristen sind unsere.
- `cycle_form` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `mcnulty2020`, `colenso2023`
  Die Periode senkt die Form nicht von selbst. Im Schnitt ist der Unterschied in der Leistung sehr klein und schlecht belegt, von Mensch zu Mensch sehr verschieden. Beschwerden zählen deshalb über deine Einschätzung. Training nach Zyklusphase gibt es hier nicht, dafür reichen die Belege nicht.
- `cycle_compare` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `schmalenberger2019`, `dejager2026`
  In der zweiten Zyklushälfte ist die HRV im Schnitt niedriger, ohne dass man schlechter erholt ist. Nach drei eingetragenen Zyklen wird deshalb mit derselben Zyklushälfte verglichen. Bis dahin macht eine niedrige HRV in dieser Zeit allein nichts leichter. Wo die Hälften beginnen, ist geschätzt.
- `advice_open` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `seiler2010`, `stanley2013`, `casado2022`
  Ohne Plan gilt: hart frühestens am dritten Tag nach der letzten harten Einheit, höchstens zwei bis drei harte je Woche, sonst zügig oder locker. Nach Hartem braucht das vegetative Nervensystem mindestens 48 Stunden. Bei wenig Verlauf bleibt es bei locker.
- `advice_minutes` · Konvention aus der Praxis, nicht belegt · Quellen: keine
  Die Dauer kommt aus deinen Einheiten der letzten vier Wochen: um deine übliche herum, bei Zügigem und Hartem eher kürzer. Nach sechs Tagen Training hintereinander heißt es Pause.
- `late_training` · Beobachtung · Quellen: `leota2025`
  Endet anstrengendes Training weniger als vier Stunden vor dem Schlafen, beginnt der Schlaf im Schnitt später, ist kürzer, und die HRV der Nacht ist niedriger. Bei mindestens vier Stunden Abstand zeigte sich das nicht. Beobachtet an 14.689 Personen, kein Versuch.
- `bedtime` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `hirshkowitz2015`
  Die Schlafenszeit ist deine übliche Aufstehzeit minus dein üblicher Schlaf, mindestens aber sieben Stunden. Für Erwachsene gelten sieben bis neun Stunden als passend.
- `challenge_choice` · Ableitung aus den Quellen, selbst nicht geprüft · Quellen: `patel2021`
  Drei Vorschläge, du wählst, und sie gelten gleich heute. Selbst gewählte Ziele, die sofort beginnen, brachten in einem Versuch rund 1.400 Schritte mehr am Tag. Teilgenommen haben Menschen mit erhöhtem Herzrisiko, also nur bedingt übertragbar.

## Quellen nach Thema

Format: Kürzel · Autoren, Zeitschrift, Jahr · DOI · Lesestand · Art. Darunter Befund und Grenze.

### Intensitätsverteilung

- `seiler2010` · Seiler, Int J Sports Physiol Perform 2010 · doi:10.1123/ijspp.5.3.276 · Z · Übersichtsarbeit
  Befund: Spitzenathleten vieler Ausdauersportarten absolvieren etwa 80 % ihrer Einheiten locker und etwa 20 % hart. Grenze: nach Einheiten gezählt, nicht nach Zeit; erzählende Übersicht.
- `muniz2024` · Muniz-Pumares et al., Sports Med 2025 · doi:10.1007/s40279-024-02137-7 · Z · Beobachtung
  Befund: 151.813 Marathons von 119.452 Läufern. Schnellere trainieren mehr, und das Mehr ist fast nur Lockeres; über 80 % der Schnellsten trainieren pyramidal. Grenze: Zonen aus dem Tempo geschätzt, keine Aussage über Ursache.
- `sperlich2023` · Sperlich, Matzka, Holmberg, Front Sports Act Living 2023 · doi:10.3389/fspor.2023.1258585 · V · Übersichtsarbeit
  Befund: 175 beschriebene Verteilungen von Spitzenathleten, davon 89 pyramidal, 65 polarisiert, 8 schwellenlastig. Radfahrer und Schwimmer liegen öfter unter 72 % im untersten Bereich und über 16 % im mittleren. Grenze: beschreibt, vergleicht nicht.
- `haugen2022` · Haugen et al., Sports Med Open 2022 · doi:10.1186/s40798-022-00438-7 · V · Übersichtsarbeit
  Befund: Weltklasseläufer laufen mindestens 80 % des Umfangs locker; der Umfang sinkt erst in den letzten 7 bis 10 Tagen vor dem Wettkampf deutlich. Grenze: Weltklasse, 11 bis 14 Einheiten je Woche.
- `munoz2014` · Muñoz et al., Int J Sports Physiol Perform 2014 · doi:10.1123/ijspp.2012-0352 · Z · Beobachtung
  Befund: 9 Triathleten, 18 Wochen vor einem Ironman. Mehr Trainingszeit im untersten Bereich hing mit besserer Zeit zusammen (r = −0,92), mehr Anteil im mittleren mit schlechterer (r = 0,94). Grenze: neun Menschen, Korrelation.
- `kenneally2018` · Kenneally, Casado, Santos-Concejero, Int J Sports Physiol Perform 2018 · doi:10.1123/ijspp.2017-0327 · Z · systematische Übersicht
  Befund: 16 Arbeiten zu Mittel- und Langstreckenläufern; pyramidal und polarisiert schneiden besser ab als schwellenlastig. Grenze: nur 6 davon Versuche; einige der besten Marathonläufer trainieren trotzdem schwellenlastig.
- `rosenblat2019` · Rosenblat, Perrotta, Vicenzino, J Strength Cond Res 2019 · doi:10.1519/jsc.0000000000002618 · Z · Meta-Analyse
  Befund: polarisiert gegen schwellenlastig, Effekt −0,66 zugunsten polarisiert im Zeitfahren. Grenze: nur 3 Studien.
- `stoggl2014` · Stöggl, Sperlich, Front Physiol 2014 · doi:10.3389/fphys.2014.00033 · V · kontrollierte Studie
  Befund: 48 gut Trainierte, 9 Wochen, vier Gruppen; die polarisierte Gruppe gewann am meisten bei der maximalen Sauerstoffaufnahme (+11,7 %) und den meisten anderen Messgrößen; Schwellentraining und reiner Umfang brachten nichts dazu. Grenze: eine Studie, kurze Dauer.
- `oliveira2024` · Silva Oliveira, Boppre, Fonseca, Sports Med 2024 · doi:10.1007/s40279-024-02034-z · V · Meta-Analyse
  Befund: 17 Studien, 437 Personen. Polarisiert ist nur bei der maximalen Sauerstoffaufnahme leicht im Vorteil (SMD 0,24; 0,01 bis 0,48), im Zeitfahren nicht (SMD −0,01). Grenze: Der Vorteil ist klein und trägt nicht bis zur Leistung.
- `knopp2024` · Knopp et al., Sports Med Open 2024 · doi:10.1186/s40798-024-00717-5 · Z · Beobachtung
  Befund: 92 veröffentlichte Marathonpläne unterhalb der Spitze, letzte 12 Wochen. Alle drei Umfangsklassen (im Mittel 43, 59 und 108 km je Woche) sind pyramidal aufgebaut. Grenze: Pläne, keine Ergebnisse.
- `filipas2022` · Filipas et al., Scand J Med Sci Sports 2022 · doi:10.1111/sms.14101 · Z · kontrollierte Studie
  Befund: 60 gut trainierte Läufer, 16 Wochen, vier Gruppen. Erst pyramidal, dann polarisiert brachte am meisten (etwa 1,5 % über 5 km). Grenze: eine Studie; die Unterschiede zwischen den Gruppen sind klein.
- `casado2022` · Casado et al., Int J Sports Physiol Perform 2022 · doi:10.1123/ijspp.2021-0435 · Z · systematische Übersicht
  Befund: 10 Arbeiten. Hochtrainierte Läufer trainieren überwiegend pyramidal und wechseln harte und lockere Tage ab; Marathonläufer eher pyramidal, 1500-m-Läufer eher polarisiert. Grenze: beschreibend.
- `cejuela2022` · Cejuela, Sellés-Pérez, Front Physiol 2022 · doi:10.3389/fphys.2022.835705 · V · Beobachtung
  Befund: ein Weltklasse-Triathlet auf dem Weg zu Olympia: 14,7 Stunden je Woche, 81,9 / 7,2 / 10,9 %, früh pyramidal, spät polarisiert. Dort auch die Belastungsfaktoren Laufen 1,0, Schwimmen 0,75, Rad 0,5. Grenze: ein Mensch.
- `solli2017` · Solli, Tønnessen, Sandbakk, Front Physiol 2017 · doi:10.3389/fphys.2017.01069 · V · Beobachtung
  Befund: die erfolgreichste Langläuferin: 937 Stunden im Jahr, 92,3 / 2,9 / 4,8 %. Anteil spezifisch (Ski, Skiroller) 52 % in der allgemeinen Vorbereitung, 78 % in der spezifischen, 85 % in der Wettkampfzeit; übers Jahr 63 % spezifisch, 34 % Laufen, 3 % Rad. Grenze: ein Mensch.

### Periodisierung und Steigerung

- `kiely2012` · Kiely, Int J Sports Physiol Perform 2012 · doi:10.1123/ijspp.7.3.242 · Z · Übersichtsarbeit
  Befund: Die klassischen Periodisierungsmodelle sind eher Tradition als Befund; starre Regeln übersehen, wie verschieden Menschen reagieren. Grenze: Kritik, kein Gegenmodell.
- `molmen2019` · Mølmen, Øfsteng, Rønnestad, Open Access J Sports Med 2019 · doi:10.2147/oajsm.s180408 · V · Meta-Analyse
  Befund: 20 Arbeiten, 6 davon zusammengerechnet. Blockperiodisierung mit kleinem Vorteil gegenüber gemischtem Training. Grenze: mittlere Studienqualität 3,7 von 10 Punkten; deshalb hier nicht umgesetzt.
- `buist2008` · Buist et al., Am J Sports Med 2008 · doi:10.1177/0363546507307505 · Z · kontrollierte Studie
  Befund: 532 Laufanfänger; mit der Zehn-Prozent-Regel 20,8 % Verletzte, ohne 20,3 %. Die Regel schützt also nicht nachweisbar. Grenze: Anfänger, 8 bis 13 Wochen.
- `nielsen2014` · Nielsen et al., J Orthop Sports Phys Ther 2014 · doi:10.2519/jospt.2014.5164 · Z · Beobachtung
  Befund: 874 Laufanfänger, 202 Verletzte. Insgesamt kein gesicherter Unterschied zwischen weniger als 10 %, 10 bis 30 % und mehr als 30 % Steigerung der Wochenstrecke; bei den typischen Überlastungsverletzungen tendenziell mehr über 30 % (Hazard Ratio 1,59; 0,96 bis 2,66). Grenze: nicht signifikant.
- `frandsen2025` · Schuster Brandt Frandsen et al., Br J Sports Med 2025 · doi:10.1136/bjsports-2024-109380 · V · Beobachtung
  Befund: 5.205 Läufer, 588.071 Läufe, 35 % verletzt. Ein einzelner Lauf, der den längsten der letzten 30 Tage um 10 bis 30 % übertrifft, geht mit 1,64-facher Verletzungsrate einher (1,31 bis 2,05), um 30 bis 100 % mit 1,52-facher, um mehr als 100 % mit 2,28-facher (1,50 bis 3,48). Schon 1 bis 10 % mehr zeigten in der Nebenauswertung eine höhere Rate. Wochenverhältnis und ACWR sagten nichts vorher. Grenze: selbst gemeldete Verletzungen, Beobachtung, Garmin-Nutzer.
- `aubry2014` · Aubry et al., Med Sci Sports Exerc 2014 · doi:10.1249/mss.0000000000000301 · Z · kontrollierte Studie
  Befund: 33 Triathleten. Mehr Belastung vor dem Tapering brachte mehr, aber nicht bei denen, die dabei in eine funktionelle Überlastung gerieten; die hatten auch mehr Infekte. Grenze: eine Studie.

### Harte Tage

- `vesterinen2016` · Vesterinen et al., Med Sci Sports Exerc 2016 · doi:10.1249/mss.0000000000000910 · Z · kontrollierte Studie
  Befund: 40 Freizeitläufer. Wer harte Einheiten nur bei normaler HRV machte, kam auf weniger davon (13,2 gegen 17,7 in 8 Wochen) und verbesserte sich über 3000 m eher mehr (2,1 % gegen 1,1 %). Grenze: kleine Gruppen, kleiner Unterschied.

Dazu `seiler2010`, `casado2022` und `haugen2022` oben.

### Tapering

- `bosquet2007` · Bosquet et al., Med Sci Sports Exerc 2007 · doi:10.1249/mss.0b013e31806010e0 · Z · Meta-Analyse
  Befund: 27 Studien. Am meisten bringt ein Tapering von zwei Wochen, bei dem der Umfang schrittweise um 41 bis 60 % sinkt und Intensität und Häufigkeit bleiben. Grenze: Wettkampfsportler, vor allem Schwimmen, Laufen, Rad.
- `wang2023` · Wang et al., PLoS One 2023 · doi:10.1371/journal.pone.0282838 · V · Meta-Analyse
  Befund: 14 Studien. Tapering verbessert die Leistung im Zeitfahren; wirksam sind höchstens 21 Tage mit 41 bis 60 % weniger Umfang bei gleicher Intensität und Häufigkeit. Grenze: 17 der 23 Datensätze mit höchstens 7 Tagen.
- `smyth2021` · Smyth, Lawlor, Front Sports Act Living 2021 · doi:10.3389/fspor.2021.735220 · V · Beobachtung
  Befund: über 158.000 Freizeitläufer vor einem Marathon. Wer konsequent und länger (bis drei Wochen) reduzierte, lief schneller als mit kurzem oder unstetem Tapering. Grenze: Beobachtung.

### Übertragung zwischen Sportarten

- `tanaka1994` · Tanaka, Sports Med 1994 · doi:10.2165/00007256-199418050-00005 · Z · Übersichtsarbeit
  Befund: Die maximale Sauerstoffaufnahme überträgt sich zwischen Sportarten zum Teil, am deutlichsten, wenn Laufen die zweite Sportart ist; vom Schwimmen kaum. Anderes Training übertrifft nie das in der eigenen Sportart. Grenze: alt, erzählend, wenige Studien.
- `millet2002` · Millet et al., Int J Sports Med 2002 · doi:10.1055/s-2002-19276 · Z · Beobachtung
  Befund: Modellrechnung an 4 Spitzentriathleten über 40 Wochen: Übertragung zwischen Rad und Laufen, keine vom oder zum Schwimmen; das Lauftraining wirkte am stärksten auf die Triathlonleistung. Grenze: vier Menschen.
- `millet2009` · Millet, Vleck, Bentley, Sports Med 2009 · doi:10.2165/00007256-200939030-00002 · Z · Übersichtsarbeit
  Befund: Laufen überträgt sich eher aufs Rad als umgekehrt; der Puls bei gleicher Belastung unterscheidet sich zwischen beiden. Grenze: erzählend.
- `menges2026` · Menges et al., Front Sports Act Living 2026 · doi:10.3389/fspor.2026.1843803 · V · Meta-Analyse
  Befund: 7 kontrollierte Studien, nur Laufen gegen nur Rad oder gemischt. Kein gesicherter Unterschied, aber weite Vertrauensbereiche; die Autoren verneinen ausdrücklich, dass das Austauschbarkeit belegt. Ersetzt waren etwa 20 bis 50 % der Läufe. Grenze: alte, kleine Studien.
- `talsnes2020` · Talsnes et al., Front Sports Act Living 2020 · doi:10.3389/fspor.2020.00103 · V · Beobachtung
  Befund: 15 Läufer (und 9 Ruderer und Kanuten) trainierten sechs Monate Ski-spezifisch, 30 % der Ausdauer blieb Laufen. Laufleistung und maximale Sauerstoffaufnahme im Laufen blieben gleich, die Leistung auf Skirollern stieg um 13 % (Läufer 16 %). Grenze: keine Kontrollgruppe, junge Leistungssportler.
- `sandbakk2017` · Sandbakk, Holmberg, Int J Sports Physiol Perform 2017 · doi:10.1123/ijspp.2016-0749 · Z · Übersichtsarbeit
  Befund: Trainingsmuster der besten Langläufer: viel Umfang, weit überwiegend locker, wachsender spezifischer Anteil zum Winter. Grenze: Volltext nicht zugänglich; Zahlen nur aus zitierenden Arbeiten.
- `torvik2021` · Torvik, Solli, Sandbakk, Front Sports Act Living 2021 · doi:10.3389/fspor.2021.641389 · V · Beobachtung
  Befund: 12 Weltklasse-Langdistanzläufer: 861 Stunden im Jahr, davon 92 % Ausdauer, verteilt 88,7 / 6,4 / 4,8 %. Nennt für olympische Langläufer 750 bis 950 Stunden nach Sandbakk & Holmberg. Grenze: Fragebogen, zwölf Athleten.

### Triathlon

- `etxebarria2019` · Etxebarria, Mujika, Pyne, Sports 2019 · doi:10.3390/sports7050101 · V · Übersichtsarbeit
  Befund: Überblick über Training und Wettkampfvorbereitung im Triathlon. Grenze: nennt übliche Aufteilungen, vergleicht sie nicht.
- `millet2000` · Millet, Vleck, Br J Sports Med 2000 · doi:10.1136/bjsm.34.5.384 · Z · Übersichtsarbeit
  Befund: Nach dem Rad kostet Laufen 1,6 bis 11,6 % mehr Energie als sonst, je nach Leistungsstand; die Arbeit leitet daraus Empfehlungen fürs Training ab. Grenze: Empfehlung aus Physiologie, kein Trainingsversuch.

### Trailrunning

- `bontemps2020` · Bontemps et al., Sports Med 2020 · doi:10.1007/s40279-020-01355-z · V · Übersichtsarbeit
  Befund: Bergablaufen schädigt die Muskulatur stärker als ebenes Laufen. Am besten schützt, es vorher dosiert getan zu haben. Grenze: erzählend.
- `vernillo2017` · Vernillo et al., Sports Med 2017 · doi:10.1007/s40279-016-0605-y · Z · Übersichtsarbeit
  Befund: Bergauf und bergab unterscheiden sich in Mechanik und Stoffwechsel deutlich vom ebenen Laufen. Grenze: erzählend.
- `ehrstrom2018` · Ehrström et al., Med Sci Sports Exerc 2018 · doi:10.1249/mss.0000000000001467 · Z · Beobachtung
  Befund: Bei einem Trail über 27 km hingen die Kraftausdauer der Kniestrecker (r = 0,91) und die maximale Sauerstoffaufnahme (r = −0,76) am stärksten mit der Zeit zusammen. Grenze: 9 Läufer.

### Krafttraining

- `berryman2018` · Berryman et al., Int J Sports Physiol Perform 2018 · doi:10.1123/ijspp.2017-0032 · Z · Meta-Analyse
  Befund: 28 Studien aus Laufen, Rad, Langlauf und Schwimmen. Ein Kraftblock verbessert die Leistung auf Mittel- und Langstrecken (SMD 0,52; 0,33 bis 0,70) und die Ökonomie (0,65); Maximalkrafttraining wirkt am stärksten, unabhängig vom Leistungsstand. Grenze: Methoden und Sportarten gemischt.
- `llanos2024a` · Llanos-Lagos et al., Sports Med 2024 · doi:10.1007/s40279-023-01978-y · V · Meta-Analyse
  Befund: Bei Läufern verbessert Training mit hohen Lasten (ab 80 % der Maximalkraft) die Laufökonomie. Grenze: meist 6 bis 14 Wochen.
- `llanos2024b` · Llanos-Lagos et al., Sports Med 2024 · doi:10.1007/s40279-024-02018-z · V · Meta-Analyse
  Befund: Hohe Lasten verbessern auch die Laufleistung selbst; die Studien nutzten 1 bis 4 Einheiten je Woche. Grenze: wie oben.
- `llanos2025` · Llanos-Lagos, Ramirez-Campillo, Sáez de Villarreal, Eur J Appl Physiol 2026 · doi:10.1007/s00421-025-05883-2 · V · Meta-Analyse
  Befund: dasselbe für Radfahrer, mit 1 bis 3 Einheiten je Woche. Zitiert einen Versuch, in dem zwei Einheiten je Woche die Leistung verbesserten und eine je Woche den Gewinn hielt. Grenze: kleine Studien.
- `ronnestad2014` · Rønnestad, Mujika, Scand J Med Sci Sports 2014 · doi:10.1111/sms.12104 · Z · Übersichtsarbeit
  Befund: Schweres oder explosives Krafttraining neben dem Ausdauertraining verbessert die Laufökonomie und die Laufleistung; fürs Rad ist schweres Krafttraining am besten belegt. Grenze: erzählend.

### Tagesform

- `nuuttila2022` · Nuuttila et al., Med Sci Sports Exerc 2022 · doi:10.1249/mss.0000000000002968 · V · kontrollierte Studie
  Befund: 30 Freizeitläufer. Wurde die Belastung zweimal je Woche nach nächtlicher HRV (Mittel der letzten Tage gegen das Mittel der letzten vier Wochen ± 0,5 Standardabweichungen), empfundener Erholung und Puls-Tempo-Verhältnis angepasst, verbesserten sie sich über 10 km stärker als mit festem Plan. Grenze: eine Studie, drei Signale zugleich.
- `manresa2021` · Manresa-Rocamora et al., Int J Environ Res Public Health 2021 · doi:10.3390/ijerph181910299 · V · Meta-Analyse
  Befund: HRV-gesteuertes Training gegen festen Plan: kleiner, nicht gesicherter Vorteil bei der Leistung (SMD 0,20; −0,09 bis 0,48). Grenze: wenige Studien.
- `duking2021` · Düking et al., J Sci Med Sport 2021 · doi:10.1016/j.jsams.2021.04.012 · Z · Meta-Analyse
  Befund: 8 Studien, 198 Personen. Kein gesicherter Leistungsvorteil (g = 0,08), aber meist weniger harte Einheiten und weniger Personen, die auf das Training gar nicht ansprechen. Grenze: wenige Studien.
- `plews2013` · Plews et al., Sports Med 2013 · doi:10.1007/s40279-013-0071-8 · Z · Übersichtsarbeit
  Befund: Bei Spitzenathleten sind die Befunde zu einzelnen HRV-Messungen widersprüchlich; die Arbeit empfiehlt, über etwa eine Woche zu mitteln und gegen den eigenen Normalbereich zu lesen. Grenze: erzählend; die Empfehlung steht im Volltext, den ich nicht gelesen habe.
- `saw2016` · Saw, Main, Gastin, Br J Sports Med 2016 · doi:10.1136/bjsports-2015-094758 · V · systematische Übersicht
  Befund: 56 Studien. Das selbst berichtete Befinden bildet akute und dauerhafte Belastung empfindlicher und beständiger ab als objektive Messwerte; beide hängen kaum zusammen. Grenze: verschiedene Fragebögen.
- `dial2025` · Dial et al., Physiol Rep 2025 · doi:10.14814/phy2.70527 · V · Beobachtung
  Befund: 13 Personen, 536 Nächte, gegen EKG. Nächtliche HRV der Garmin Fenix 6: CCC 0,87, mittlerer Fehler 10,5 %, von den Autoren als „poor“ eingestuft (Oura 0,97 bis 0,99). Beim Ruhepuls wurde Garmin aus methodischen Gründen nicht ausgewertet. Grenze: ein Garmin-Modell, wenige Personen.

### Zielwerte

Außerdem stützen sich die Zielwerte auf `muniz2024` (Übergang vom lockeren Bereich bei 82,3 % der kritischen Geschwindigkeit, eine Annahme der Autoren) und `millet2009` (oben).

- `seiler2006` · Seiler, Kjerland, Scand J Med Sci Sports 2006 · doi:10.1111/j.1600-0838.2004.00418.x · Z · Beobachtung
  Befund: 11 junge Langläufer, 32 Tage. Puls und empfundene Anstrengung ergaben fast dieselbe Verteilung (75 / 8 / 17 % und 76 / 6 / 18 %). Die Grenzen auf der Skala (bis 4, 4 bis 7, ab 7) stehen in der Tabelle von `stoggl2015`. Grenze: Anstrengung der ganzen Einheit, nicht des einzelnen Abschnitts; hier auf Abschnitte übertragen.
- `stoggl2015` · Stöggl, Sperlich, Front Physiol 2015 · doi:10.3389/fphys.2015.00295 · V · Übersichtsarbeit
  Befund: Tabelle der Zonen vieler Studien. Eine davon: Zone 1 bei 60 bis 81 % des Maximalpulses, Zone 2 bei 82 bis 87 %, Zone 3 ab 88 %. Grenze: Spitzenathleten.
- `tonnessen2014` · Tønnessen et al., PLoS One 2014 · doi:10.1371/journal.pone.0101796 · V · Beobachtung
  Befund: Skala von 29 Langläufern der Spitze: locker bis 83 % des Maximalpulses, zwischen den Schwellen 84 bis 88 %, darüber ab 89 %. Die erste Schwelle liegt damit bei rund 93 bis 94 % der zweiten. Grenze: Mittelwerte; die Autoren verlangen eine Anpassung je Person.
- `iannetta2020` · Iannetta et al., Med Sci Sports Exerc 2020 · doi:10.1249/mss.0000000000002147 · Z · Beobachtung
  Befund: 100 Personen. Die erste Schwelle lag zwischen 60 und 90 % des Maximalpulses, das maximale Laktat-Gleichgewicht zwischen 75 und 97 %. Feste Prozentsätze steuern die Belastung deshalb schlecht. Grenze: auf dem Rad im Labor.
- `borszcz2018` · Borszcz et al., Int J Sports Med 2018 · doi:10.1055/s-0044-101546 · Z · Beobachtung
  Befund: 23 Radfahrer. FTP aus 20 und aus 60 Minuten und die Laktatschwelle liegen im Mittel fast gleich, bei Einzelnen aber bis rund 60 W auseinander. Grenze: trainierte Männer.
- `inglis2020` · Inglis et al., Int J Sports Physiol Perform 2020 · doi:10.1123/ijspp.2019-0214 · Z · Beobachtung
  Befund: 18 Personen. Das maximale Laktat-Gleichgewicht lag bei 93,1 % (± 5,1) der üblichen FTP (95 % aus 20 Minuten). Daher endet der Schwellenbereich hier bei 95 % der FTP. Grenze: kleine Gruppe; die Autoren raten auch von einem festen Umrechnungswert ab.
- `mackey2021` · Mackey, Horner, J Sports Sci 2021 · doi:10.1080/02640414.2021.1955515 · Z · Übersichtsarbeit
  Befund: 15 Studien zum 20-Minuten-Test: wiederholbar, aber nicht mit anderen Schwellen austauschbar. Grenze: wenige Studien, meist trainierte Männer.
- `jones2019` · Jones et al., Physiol Rep 2019 · doi:10.14814/phy2.14098 · V · Übersichtsarbeit
  Befund: Laktat-Gleichgewicht und kritische Leistung sind nicht dasselbe; die kritische Leistung liegt etwas höher und ist nur rund 20 bis 30 Minuten zu halten. Grenze: Standpunkt der Autoren.
- `smyth2020` · Smyth, Muniz-Pumares, Med Sci Sports Exerc 2020 · doi:10.1249/mss.0000000000002412 · V · Beobachtung
  Befund: Über 25.000 Freizeitläufer. Die kritische Geschwindigkeit lässt sich aus Trainingsdaten schätzen; den Marathon liefen sie im Mittel bei 84,8 % davon. Grenze: Schätzung hängt an wirklich schnellen Abschnitten im Training.
- `dekerle2005` · Dekerle et al., Int J Sports Med 2005 · doi:10.1055/s-2004-821227 · Z · Beobachtung
  Befund: 8 gut trainierte Schwimmer. Die kritische Schwimmgeschwindigkeit (92,7 % der maximalen aeroben) liegt über dem Laktat-Gleichgewicht (88,3 %), also bei rund 95 % endet der Schwellenbereich. Grenze: acht Personen.
- `wakayoshi1992` · Wakayoshi et al., Eur J Appl Physiol 1992 · doi:10.1007/bf00717953 · Z · Beobachtung
  Befund: 9 Schwimmer. Die kritische Schwimmgeschwindigkeit hängt eng mit der Laktatschwelle (r = 0,95) und der Zeit über 400 m zusammen. Grenze: Strömungskanal, neun Personen.

### Abschnitte und Schwerpunkte

Dazu `seiler2010` oben.

- `rosenblat2025` · Rosenblat et al., Sports Med 2025 · doi:10.1007/s40279-024-02149-3 · Z · Meta-Analyse
  Befund: 13 Studien mit den Daten von 348 Personen. Zwischen polarisiert und pyramidal insgesamt kein Unterschied; Leistungssportliche verbesserten sich eher polarisiert, Freizeitsportliche eher pyramidal. Grenze: kurze Studien, kein reiner Grundlagenblock darunter.
- `londeree1997` · Londeree, Med Sci Sports Exerc 1997 · doi:10.1097/00005768-199706000-00016 · Z · Meta-Analyse
  Befund: Training an der Schwelle reicht Untrainierten, um sie zu heben; Trainierte brauchen vermutlich mehr Intensität. Grenze: alte Studien mit verschiedenen Schwellenbegriffen.
- `neal2013` · Neal et al., J Appl Physiol 2013 · doi:10.1152/japplphysiol.00652.2012 · Z · kontrollierte Studie
  Befund: 12 trainierte Radfahrer, je 6 Wochen beides im Wechsel. Polarisiert stieg die Spitzenleistung um 8 %, schwellenlastig um 3 %; die Leistung an der Laktatschwelle um 9 % gegen 2 %. Grenze: zwölf Personen.
- `seiler2013` · Seiler et al., Scand J Med Sci Sports 2013 · doi:10.1111/j.1600-0838.2011.01351.x · Z · kontrollierte Studie
  Befund: 35 Radsportliche in vier Gruppen, 7 Wochen, zwei Einheiten je Woche. 4 × 8 Minuten hoben die maximale Sauerstoffaufnahme um 11,4 %, 4 × 16 um 5,6 %, 4 × 4 um 5,5 %, nur Lockeres um 4,2 %. Grenze: rund neun Personen je Gruppe.
- `helgerud2007` · Helgerud et al., Med Sci Sports Exerc 2007 · doi:10.1249/mss.0b013e3180304570 · Z · kontrollierte Studie
  Befund: 40 Männer, dreimal je Woche, 8 Wochen, gleiche Gesamtarbeit. Intervalle bei 90 bis 95 % des Maximalpulses hoben die maximale Sauerstoffaufnahme mehr als langes Lockeres und mehr als Training an der Schwelle. Grenze: mäßig trainierte Männer.
- `bacon2013` · Bacon et al., PLoS One 2013 · doi:10.1371/journal.pone.0073182 · V · Meta-Analyse
  Befund: 37 Studien mit 334 Personen, 6 bis 13 Wochen. Im Mittel 0,51 l/min mehr; Studien mit längeren Intervallen zeigten die größeren Zuwächse. Grenze: überwiegend Untrainierte und Freizeitsportliche.
- `wen2019` · Wen et al., J Sci Med Sport 2019 · doi:10.1016/j.jsams.2019.01.013 · Z · Meta-Analyse
  Befund: 53 kontrollierte Studien. Am meisten brachten Intervalle ab 2 Minuten, mindestens 15 Minuten Belastung je Einheit und 4 bis 12 Wochen Dauer. Grenze: Trainierte sind in der Minderheit.
- `sylta2016` · Sylta et al., Med Sci Sports Exerc 2016 · doi:10.1249/mss.0000000000001007 · Z · kontrollierte Studie
  Befund: 63 Radfahrende, 12 Wochen mit 24 Intervalleinheiten, in steigender, fallender oder gemischter Reihenfolge der Intensität. Alle wurden 5 bis 10 % besser, die Reihenfolge machte keinen Unterschied. Grenze: nur harte Einheiten vertauscht, der lockere Umfang war gleich.

### Form halten und Pausen

- `spiering2021` · Spiering et al., J Strength Cond Res 2021 · doi:10.1519/jsc.0000000000003964 · Z · Übersichtsarbeit
  Befund: Ausdauer hielt sich bis zu 15 Wochen mit zwei Einheiten je Woche oder mit 33 bis 66 % weniger Umfang, solange die Intensität blieb; Kraft bis zu 32 Wochen mit einer Einheit je Woche. Grenze: Für Leistungssportliche reichen die Daten nach Ansicht der Autoren nicht.
- `hickson1981` · Hickson, Rosenkoetter, Med Sci Sports Exerc 1981 · doi:10.1249/00005768-198101000-00011 · Z · kontrollierte Studie
  Befund: 12 Personen, nach 10 Wochen mit sechs harten Tagen nur noch zwei oder vier. Die maximale Sauerstoffaufnahme hielt sich 15 Wochen. Grenze: vorher untrainiert, Intensität und Dauer je Einheit unverändert.
- `hickson1982` · Hickson et al., J Appl Physiol 1982 · doi:10.1152/jappl.1982.53.1.225 · Z · kontrollierte Studie
  Befund: Einheiten um bis zu zwei Drittel kürzer, Intensität gleich. Die maximale Sauerstoffaufnahme hielt sich 15 Wochen, die lange Ausdauer fiel bei 13 Minuten am Tag um 10 %. Grenze: kleine Gruppen.
- `hickson1985` · Hickson et al., J Appl Physiol 1985 · doi:10.1152/jappl.1985.58.2.492 · Z · kontrollierte Studie
  Befund: 12 Personen, 15 Wochen mit einem oder zwei Dritteln weniger Intensität. Die maximale Sauerstoffaufnahme hielt sich nicht, die lange Ausdauer fiel um 21 und 30 %. Grenze: kleine Gruppen.
- `madsen1993` · Madsen et al., J Appl Physiol 1993 · doi:10.1152/jappl.1993.75.4.1444 · Z · Beobachtung
  Befund: 9 Ausdauersportliche, 4 Wochen mit nur einer harten Einheit von 35 Minuten je Woche. Die maximale Sauerstoffaufnahme blieb, die Zeit bis zur Erschöpfung bei 75 % fiel um 21 %. Deshalb hier zwei Einheiten und eine lange. Grenze: neun Personen.
- `coyle1984` · Coyle et al., J Appl Physiol 1984 · doi:10.1152/jappl.1984.57.6.1857 · Z · Beobachtung
  Befund: 7 gut Trainierte ohne Training. Die maximale Sauerstoffaufnahme fiel um 7 % nach 21 Tagen und 16 % nach 56, danach blieb sie gleich. Grenze: sieben Personen.
- `houmard1992` · Houmard et al., Int J Sports Med 1992 · doi:10.1055/s-2007-1024567 · Z · Beobachtung
  Befund: 12 Läufer, 14 Tage Pause. Maximale Sauerstoffaufnahme −4 %, Zeit bis zur Erschöpfung −9 %. Grenze: kleine Gruppe, Labor.
- `zheng2022` · Zheng et al., Biomed Res Int 2022 · doi:10.1155/2022/2130993 · V · Meta-Analyse
  Befund: 21 Studien. Eine Pause senkt die maximale Sauerstoffaufnahme, eine lange deutlich mehr als eine kurze (Effektgröße −1,42 gegen −0,62). Grenze: sagt nichts über den Weg zurück.

### Nebenrennen

Dazu `bosquet2007` oben.

- `shepley1992` · Shepley et al., J Appl Physiol 1992 · doi:10.1152/jappl.1992.72.2.706 · Z · kontrollierte Studie
  Befund: 9 Läufer, drei Arten von sieben Tagen Tapering. Wenig, aber intensiv: 22 % länger bis zur Erschöpfung; mäßig und locker: 6 % länger; nur Ruhe: 3 % kürzer. Grenze: neun Personen, kein Rennen.
- `houmard1994` · Houmard et al., Med Sci Sports Exerc 1994 · doi:10.1249/00005768-199405000-00016 · Z · kontrollierte Studie
  Befund: 24 Läufer, sieben Tage mit 85 % weniger Umfang und kurzen Intervallen: 5 km um 3 % schneller, die Vergleichsgruppen nicht. Grenze: kleine Gruppen.
- `spilsbury2021` · Spilsbury et al., Appl Physiol Nutr Metab 2021 · doi:10.1139/apnm-2021-0103 · Z · kontrollierte Studie
  Befund: 8 Mittelstreckenläufer, sieben Tage Tapering. 60 % weniger Umfang war besser als 30 %. Grenze: acht Personen, 1500 m.
- `macchi2021` · Macchi et al., Front Physiol 2021 · doi:10.3389/fphys.2021.649396 · V · Beobachtung
  Befund: 18 Läuferinnen und Läufer nach 20 hügeligen Kilometern. Nach vier Tagen war die Funktion noch nicht ganz zurück. Grenze: ein Rennen, bergiges Gelände.
- `sherman1984` · Sherman et al., J Appl Physiol 1984 · doi:10.1152/jappl.1984.57.6.1668 · Z · kontrollierte Studie
  Befund: 10 Läufer nach einem Marathon. Die Beinkraft war nach sieben Tagen noch vermindert, und wer in der Woche lief, erholte sich langsamer als mit Ruhe. Deshalb hier drei freie Tage. Grenze: zehn Personen.
- `petersen2007` · Petersen et al., Eur J Appl Physiol 2007 · doi:10.1007/s00421-007-0504-x · Z · Beobachtung
  Befund: 8 gut trainierte Läufer nach einem Marathon. Sprungleistung −18 % nach zwei und −12 % nach fünf Tagen. Grenze: acht Personen.
- `stanley2013` · Stanley, Peake, Buchheit, Sports Med 2013 · doi:10.1007/s40279-013-0083-4 · Z · Übersichtsarbeit
  Befund: Bis sich das vegetative Nervensystem erholt, dauert es nach Lockerem bis 24 Stunden, nach Schwellentraining 24 bis 48, nach Hartem mindestens 48. Grenze: nur die HRV, nicht Muskeln und Sehnen.

### Nacht, Messwerte und eigener Eindruck

- `craven2022` · Craven et al., Sports Med 2022 · doi:10.1007/s40279-022-01706-y · V · Meta-Analyse
  Befund: 69 Arbeiten, 959 Personen. Nach höchstens sechs Stunden Schlaf war die körperliche Leistung im Schnitt um 7,56 % geringer (95 %-Bereich 3,1 bis 11,9 %); der Verlust wächst mit jeder wachen Stunde um etwa 0,4 %, am Morgen ist er am kleinsten. Grenze: sehr uneinheitlich (I² 98 %), 89 % Männer, meist ganze oder halbe Nächte im Labor.
- `nuuttila2024` · Nuuttila et al., Eur J Sport Sci 2024 · doi:10.1002/ejsc.12115 · V · kontrollierte Studie
  Befund: 24 Freizeitläufer mit gesteigertem Training. Bei den 8 Überlasteten stieg der Nachtpuls um 3,2 %, bei den 12 gut Angepassten sank er um 2,8 %. Am empfindlichsten waren die eigenen Angaben. Grenze: sehr wenige Personen; die Autoren nennen keine übertragbaren Grenzwerte. Der Ruhepuls war weniger eindeutig, und Garmins Ruhepuls ist nicht genau der gemessene Nachtpuls. Deshalb zählt er nie allein.
- `gavriloff2018` · Gavriloff et al., J Sleep Res 2018 · doi:10.1111/jsr.12726 · Z · kontrollierte Studie
  Befund: 63 Personen mit Schlafstörung. Wer eine erfundene schlechte Schlafbewertung sah, fühlte sich danach tagsüber schlechter. Grenze: Menschen mit Schlafstörung.
- `siepe2025` · Siepe et al., J Psychopathol Clin Sci 2025 · doi:10.1037/abn0001013 · Z · Beobachtung
  Befund: 781 Studierende. Garmins Stresswert und der selbst berichtete Stress hingen bei den meisten nicht zusammen. Grenze: Studierende, ein Modell.
- `haddad2017` · Haddad et al., Front Neurosci 2017 · doi:10.3389/fnins.2017.00612 · V · Übersichtsarbeit
  Befund: 36 Studien stützen die Bewertung der ganzen Einheit auf der Skala von 0 bis 10 als Maß der Belastung, über viele Sportarten. Grenze: Ab welcher Zahl ein Tag als hart gilt, sagt die Arbeit nicht; die 7 ist gesetzt.

### Krankheit

- `schwellnus2022` · Schwellnus et al. (IOC-Konsens), Br J Sports Med 2022 · doi:10.1136/bjsports-2022-105759 · V · Übersichtsarbeit
  Befund: Rückkehr in Stufen und nach Beschwerden. Solange in Ruhe Fieber, Schüttelfrost, starke Müdigkeit, Gliederschmerzen, Atemnot, Brustschmerz, Schwindel oder stärkerer Husten da sind, kein Training; danach ein Versuch mit 60 bis 70 % der üblichen Belastung und Kontrolle während, gleich danach und nach 24 Stunden. Bei mäßiger oder schwerer Erkrankung ärztlich begleitet. Grenze: Die Autoren nennen **keine feste Zahl von Tagen** und schreiben, dass die sichere Belastung bei leichter Erkrankung nicht bekannt ist. Magen-Darm kommt nicht vor.
- `snyders2022` · Snyders et al., Br J Sports Med 2022 · doi:10.1136/bjsports-2021-104719 · Z · Meta-Analyse
  Befund: 54 Studien, 31.065 Sportlerinnen und Sportler. Beschwerden dauern im Schnitt 7,1 Tage; rund 80 % verlieren keinen Trainingstag. Grenze: nur vier Studien berichten die Tage bis zur Rückkehr.
- `weidner1998` · Weidner et al., Med Sci Sports Exerc 1998 · doi:10.1097/00005768-199811000-00004 · Z · kontrollierte Studie
  Befund: 50 Personen mit einem Schnupfenvirus. 40 Minuten bei 70 % der Pulsreserve jeden zweiten Tag änderten weder Stärke noch Dauer der Beschwerden. Grenze: ein einziges, harmloses Virus; auf Grippe oder Fieber nicht übertragbar.

### Verletzung

- `ardern2016` · Ardern et al. (Konsens Bern), Br J Sports Med 2016 · doi:10.1136/bjsports-2016-096278 · Z · Übersichtsarbeit
  Befund: Die Rückkehr zum Sport ist ein stufenweiser Weg, keine einzelne Entscheidung am Ende. Grenze: Die Autoren nennen die Belege knapp; feste Fristen stehen dort nicht.
- `silbernagel2007` · Silbernagel et al., Am J Sports Med 2007 · doi:10.1177/0363546506298279 · Z · kontrollierte Studie
  Befund: 38 Personen mit Beschwerden der Achillessehne. Weiter laufen und springen mit Schmerzkontrolle war nicht schlechter als sechs Wochen Pause davon. Grenze: eine Verletzung, wenige Personen.
- `smith2017` · Smith et al., Br J Sports Med 2017 · doi:10.1136/bjsports-2016-097383 · V · Meta-Analyse
  Befund: Übungen, die etwas wehtun dürfen, waren bei chronischen Schmerzen kurzfristig leicht im Vorteil (SMD −0,28), mittel- und langfristig gleich. Grenze: chronische Beschwerden, keine frischen Verletzungen.

Für den Ersatz einer Sportart durch eine andere gilt außerdem `menges2026` (oben): kein belegter Nachteil von Rad statt Laufen, aber auch kein Beleg, dass beide austauschbar sind.

### Zyklus

- `mcnulty2020` · McNulty et al., Sports Med 2020 · doi:10.1007/s40279-020-01319-3 · V · Meta-Analyse
  Befund: 78 Studien. Der Unterschied der Leistung zwischen den Phasen ist im Schnitt sehr klein (Effekt −0,06, am größten −0,14 zu Beginn). Grenze: Die Autoren nennen die Belege von niedriger Qualität und die Unterschiede zwischen Menschen groß; allgemeine Vorgaben leiten sie nicht ab.
- `colenso2023` · Colenso-Semple et al., Front Sports Act Living 2023 · doi:10.3389/fspor.2023.1054542 · V · systematische Übersicht
  Befund: Für Krafttraining nach Zyklusphase ist es verfrüht, einen Vorteil zu behaupten. Grenze: Übersicht über Übersichten von geringer Qualität.
- `schmalenberger2019` · Schmalenberger et al., J Clin Med 2019 · doi:10.3390/jcm8111946 · V · Meta-Analyse
  Befund: 37 Studien, 1.004 Personen. Die HRV ist in der zweiten Zyklushälfte niedriger als in der ersten (d = −0,39; −0,67 bis −0,11), am deutlichsten kurz vor der Periode. Grenze: nur natürliche Zyklen; mit hormoneller Verhütung anders oder gar nicht.
- `dejager2026` · de Jager et al., Sports Med 2026 · doi:10.1007/s40279-025-02388-y · V · systematische Übersicht
  Befund: 16 Studien mit Uhren und Ringen. Die HRV ist zu Beginn des Zyklus höher und gegen Ende niedriger, 3 bis 9 %. Grenze: wenige Studien, verschiedene Geräte.

### Abend, Schlaf und Challenge

- `leota2025` · Leota et al., Nat Commun 2025 · doi:10.1038/s41467-025-58271-x · V · Beobachtung
  Befund: 14.689 Personen, über vier Millionen Nächte. Endet anstrengendes Training weniger als vier Stunden vor dem Schlafen, beginnt der Schlaf später, ist kürzer, der Ruhepuls höher und die HRV niedriger. Bei mindestens vier Stunden Abstand kein Zusammenhang. Grenze: Beobachtung, Träger eines Armbands.
- `hirshkowitz2015` · Hirshkowitz et al., Sleep Health 2015 · doi:10.1016/j.sleh.2014.12.010 · Z · Übersichtsarbeit
  Befund: Ein Gremium aus 18 Fachleuten nennt für Erwachsene 7 bis 9 Stunden Schlaf, ab dem höheren Alter 7 bis 8. Grenze: Konsens; der Bedarf ist verschieden.
- `patel2021` · Patel et al., JAMA Cardiol 2021 · doi:10.1001/jamacardio.2021.3176 · Z · kontrollierte Studie
  Befund: 500 Personen. Wer sein Schrittziel selbst wählte und sofort damit begann, ging im Schnitt 1.384 Schritte mehr am Tag als ohne. Grenze: Menschen mit erhöhtem Herzrisiko und wenig Geld, mit Punkten und Stufen, die es hier nicht gibt.

## Gelesen, aber keine Regel stützt sich darauf

- Sylta, Tønnessen, Seiler 2014, Int J Sports Physiol Perform, doi:10.1123/ijspp.2013-0298 (Z): Dieselben Einheiten ergeben nach Zeit in Pulszonen 96 % locker, nach dem Ziel der Einheit 87 %. Wichtig für Soll und Ist in R2: Gemessene Zonenzeit darf nicht direkt gegen die geplanten Minuten gehalten werden.
- Esteve-Lanao et al. 2005, Med Sci Sports Exerc, doi:10.1249/01.mss.0000155393.78744.86 (Z): 8 Läufer, mehr lockere Zeit ging mit besseren Zeiten einher; deckt sich mit `munoz2014`.
- Hellard et al. 2019, Front Physiol, doi:10.3389/fphys.2019.00363 (V) und Pla et al. 2019, Int J Sports Physiol Perform, doi:10.1123/ijspp.2018-0179 (Z): Verteilungen bei Schwimmern; bei Pla 22 Jugendliche, polarisiert (81 / 4 / 15 %) leicht im Vorteil. Zu schmal für eine eigene Regel fürs Schwimmen.
- Javaloyes et al. 2019, Int J Sports Physiol Perform, doi:10.1123/ijspp.2018-0122 (Z) und Granero-Gallegos et al. 2020, Int J Environ Res Public Health, doi:10.3390/ijerph17217999 (V): HRV-gesteuertes Training; in `manresa2021` und `duking2021` enthalten.
- Ramskov et al. 2018, BMJ Open Sport Exerc Med, doi:10.1136/bmjsem-2017-000333 (V): Steigerung über Tempo oder Umfang bei Läufern; kein Unterschied bei Verletzungen.
- Impellizzeri et al. 2020, Int J Sports Physiol Perform, doi:10.1123/ijspp.2019-0864 und 2021, Sports Med, doi:10.1007/s40279-020-01378-6 (Z): Kritik am Verhältnis akut zu chronisch. Begründet, warum es nicht verwendet wird.
- Hellard et al. 2006, J Sports Sci, doi:10.1080/02640410500244697 (Z): Grenzen des Banister-Modells. Begründet, warum es keine Leistungsvorhersage gibt.
- Foster 1998, Med Sci Sports Exerc, doi:10.1097/00005768-199807000-00023; Foster et al. 2001, J Strength Cond Res, doi:10.1519/00124278-200102000-00019 (Z): Belastung aus Dauer mal empfundener Anstrengung. Die Skala selbst wird genutzt (`haddad2017`), das Produkt nicht.
- Mujika & Padilla 2000, Sports Med, doi:10.2165/00007256-200030020-00002 (Z): Folgen von Trainingspausen.
- Lucía et al. 2003, Med Sci Sports Exerc, doi:10.1249/01.mss.0000064999.82036.b4 (Z): Belastung bei Radrundfahrten.
- Wiewelhove et al. 2018, PLoS One, doi:10.1371/journal.pone.0207313 (Z): Erholung nach einem Halbmarathon mit verschiedenen Maßnahmen; zu speziell für eine Regel.
- Paquette et al. 2018, J Strength Cond Res, doi:10.1519/jsc.0000000000002042 (Z): Rad statt Laufen bei jugendlichen Läufern; zu klein, siehe oben.

## Nicht verwendet

- Lolli et al. 2019, Br J Sports Med, doi:10.1136/bjsports-2017-098110: Editorial ohne Zusammenfassung.
- Vermeire et al. 2022, Int J Sports Physiol Perform, doi:10.1123/ijspp.2021-0494: Kommentar.
- Loy et al. 1995, Sports Med, doi:10.2165/00007256-199519010-00001 (–): keine Zusammenfassung verfügbar, nicht gelesen.
- Cejuela & Esteve-Lanao 2011, J Hum Sport Exerc, doi:10.4100/jhse.2011.62.03 (–): nicht auffindbar in Europe PMC, nicht gelesen. Die Belastungsfaktoren daraus sind über `cejuela2022` bestätigt.
- Ein Konsenspapier zu Entlastungswochen wurde gesucht und nicht sicher gefunden; es wird nicht zitiert.
- Doherty et al. 2025, Transl Exerc Biomed, doi:10.1515/teb-2025-0001 und Cunha et al. 2023, Sports Med Open, doi:10.1186/s40798-023-00599-z (–): zu Bereitschaftswerten von Uhren und zu Schlaf; nicht gelesen.

## Was im Regelwerk Befund ist und was Stellschraube

- **Aus den Quellen:** überwiegend locker (mindestens 80 %); pyramidal oder polarisiert, nicht schwellenlastig; Tapering mit 41 bis 60 % weniger Umfang bei gleicher Intensität; kein Lauf mehr als 10 % über dem längsten der letzten 30 Tage; Schwimmen überträgt sich nicht; HRV als Wochenmittel gegen den eigenen Bereich mit ± 0,5 Standardabweichungen; Krafttraining ein- bis zweimal je Woche; für VO2max Intervalle über 2 Minuten mit mindestens 15 Minuten Belastung über 4 bis 12 Wochen; Form halten mit einem Drittel weniger Umfang, wenn die Intensität bleibt.
- **Abgeleitet:** alle Zielbereiche in Prozent von Schwellenpuls, Schwellentempo, FTP und kritischer Schwimmgeschwindigkeit; die Anteile 80 / 15 / 5 und 80 / 5 / 15; wie viel lockeren Umfang eine andere Sportart übernehmen darf (50 % in der Grundlage, 30 % im Aufbau, 15 % spezifisch, 0 % im Tapering; Langlaufen für Laufen und Rad im Aufbau nur 20 %, danach nichts); mindestens zwei Läufe je Woche; der Wiedereinstieg bei der Hälfte der geplanten Woche, als eigener Abschnitt bei 60 % des gewohnten Umfangs; Schwelle und VO2max höchstens acht Wochen am Stück; die leichteren Tage vor und nach einem Nebenrennen; was eine kurze Nacht mit erhöhtem Ruhepuls bedeutet; ab 7 von 10 ein harter Tag; der Vergleich der HRV mit derselben Zyklushälfte und die 14 Tage, die als zweite Hälfte gelten; ohne Plan hart frühestens am dritten Tag.
- **Konvention:** Phasenlängen; höchstens 10 % mehr je Woche; jede vierte Woche Entlastung mit 25 % weniger; Dauer, Aufwärmen und Wiederholungen der Einheiten; die Aufteilung im Triathlon; ein freier Tag vor dem Wettkampf; die Erneuerung alle zwölf Wochen und die Reihenfolge der Schwerpunkte; die Grenzen, nach denen die App einen Schwerpunkt vorschlägt; Dauer und Verteilung eines Nebenrennens; die lockeren Tage nach einer Krankheit und die Stufen nach einer Verletzung; die Dauer einer Einheit ohne Plan.
