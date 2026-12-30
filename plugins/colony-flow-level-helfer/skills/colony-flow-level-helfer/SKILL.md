---
name: "colony-flow-level-helfer"
description: "Analysiert Screenshots oder Videos eines Colony Flow!-Levels (ABI Games), rechnet das Level mit einem Python-Werkzeug durch und gibt eine sichere Tipp-Reihenfolge ohne Stau aus. Immer nutzen, wenn der Nutzer Colony Flow erwähnt, einen Screenshot mit Pixelbild, Ameisenkisten und 5 Warteplätzen schickt oder dazu nach dem nächsten Zug, einer Levelnummer, einem Stau oder einem Neustart fragt, auch ohne den Spielnamen."
---

# Colony Flow! – Level-Helfer

Arbeite die Schritte der Reihe nach ab. Rate keine Zahlen und keine Züge. Das Werkzeug `werkzeug/colony.py` zählt und rechnet. Deine Aufgabe ist: Kisten ablesen, Ergebnis prüfen, Tabelle ausgeben.

Kannst du kein Python ausführen, gilt nur der Abschnitt „Ohne Python“.

## Antwort an den Nutzer

- Auf Deutsch. Standard ist nur die Tabelle, die das Werkzeug ausgibt: **Nr. | Kiste | Wo | Wann | Prognose**.
- Darunter höchstens drei kurze Sätze: Erfolgsquote, wann ein Screenshot nötig ist, was auf keinen Fall vertauscht werden darf.
- Ist der Versuch verloren: „Neustart“ und in einem Satz, warum.
- Booster kosten Geld. Nie einplanen.
- Sage offen, wenn etwas unsicher ist. Behaupte keine Quote, die nicht gerechnet wurde.

## Tempo

Der Nutzer wartet am Handy. Ziel: ein Folge-Screenshot in etwa 3 Werkzeugaufrufen.
- **Quelltext nicht lesen.** `colony.py`, `planen.py` und `motor.cpp` sind geprüft. Alles Nötige steht hier.
- **Keine eigenen Rechenskripte** neben `planen.py`. Unbekannte Truheninhalte und `?`-Felder belegt es selbst in jeder Variante anders.
- **Schritte bündeln:** Kisten eintragen und `planen.py` starten in einem Aufruf. Mehrere Bilder oder Dateien gleichzeitig ansehen.
- **Nicht mehrfach rechnen.** Ein Ergebnis mit mindestens 80 % der Varianten sofort ausgeben. Nur darunter einmal mit `--varianten 24 --zeit 120` nachrechnen, dann das bessere Ergebnis ausgeben und die Unsicherheit nennen.
- Den Skill nur nach einem Sieg oder einer Niederlage neu packen, nie zwischendurch.

## Ablauf

### Schritt 1: Gibt es das Level schon?
Levelnummer oben im Screenshot lesen. Dann in `level/<Nummer>.txt` nachsehen:
- `STATUS geloest`: `python3 werkzeug/colony.py loesung level/<Nummer>.txt`, Tabelle ausgeben, fertig.
- `STATUS offen`: KISTEN und HINWEISE übernehmen, weiter mit Schritt 2.
- Keine Datei: weiter mit Schritt 2.

### Schritt 2: Startbild auslesen
Nötig ist ein Screenshot vom **Levelstart**, bevor etwas angetippt wurde. Fehlt er, bitte den Nutzer darum (ein Neustart zeigt dasselbe Bild).

    python3 werkzeug/colony.py lesen BILD level/<Nummer>.txt

Danach das Kontrollbild `level/<Nummer>_kontrolle.png` ansehen. Liegt auf jedem Block genau ein Buchstabe? Wenn nicht: mit `--raster X0,Y0,BREITE,HOEHE` wiederholen.
Dann in der Datei korrigieren:
- **FARBEN:** Namen so wählen, dass jede Kistenfarbe genau einen eigenen Namen hat. Ähnliche Töne (Hellgrün/Dunkelgrün, Hellrot/Dunkelrot, Blassgelb/Hellorange) sind verschiedene Farben.
- **Schlüssel:** Felder, die nur der Schlüssel bedeckt, sind leer. Dort `.` eintragen und eines davon als `*`.
- **Lücken:** Meldet das Werkzeug leere Felder mitten im Bild und liegt dort kein Schlüssel, die fehlende Farbe eintragen.
- **Truhen:** verdeckte Felder als `1` bis `9` und dazu eine Zeile `TRUHE 1 = FARBE ZAHL`. Ist der Inhalt unbekannt, belegt `planen.py` ihn in jeder Variante anders. Fehlen einer Farbe Blöcke im Bild, liegen sie unter der Truhe: Zwei Gruppen, die beide darauf warten, blockieren zusammen 4 Plätze. Ist der Inhalt bekannt (Screenshot nach dem Öffnen), unter `UNTER` eintragen.

### Schritt 3: Kisten eintragen
Alle Spalten von links nach rechts, jede von vorne nach hinten. Schreibweise siehe `level/VORLAGE.txt`.
- Röhre (Verbinder zwischen Kisten) = `+`. Prüfe jede Kiste auf eine runde Kuppe mit Verbinder, auch in Nachbarspalten.
- Baumstamm über einer Spalte = `STAMM Farbe Zahl` als erster Eintrag, danach `?`. Beispiel: `Sp1: STAMM Weiß 4 | ?`
- Verdeckt oder nicht sicher lesbar = `?`. Nie raten.
- Kisten hinter der dritten Reihe sind unsichtbar. Jede Spalte endet deshalb mit `?`, bis ihr Ende gesehen wurde.

### Schritt 4: Prüfen

    python3 werkzeug/colony.py pruefen level/<Nummer>.txt

**Immer selbst nachzählen**, auch wenn das Werkzeug „passt“ meldet. Es kann ähnliche Farbtöne verwechseln oder Blöcke an Schlüssel und Truhe übersehen.
1. Den Screenshot vergrößert in Ausschnitten ansehen, nicht nur das Kontrollbild.
2. Seltene Farben, ähnliche Farbtöne und die Ränder von Schlüssel und Truhe Block für Block zählen. Bei großen Flächen reihenweise mit BILD vergleichen.
3. Weicht deine Zählung ab: die Stelle noch einmal vergrößern, die Datei korrigieren und `pruefen` wiederholen.
4. Lässt sich eine Stelle nicht sicher erkennen, sage das dem Nutzer.

Meldungen des Werkzeugs:
- „passt“ bei allen Farben und deine Zählung stimmt überein: weiter mit Schritt 5.
- „FEHLER … zu wenig im Bild“: Zahl falsch gelesen, Farbe verwechselt oder Blöcke unter einer Truhe. Am Screenshot nachzählen und korrigieren.
- „Blöcke ohne Kiste“: Diese Farben stecken in den unbekannten Kisten. Gibt es keine `?` mehr, wurde eine Kiste übersehen oder ein Feld beim Schlüssel falsch gezählt.

Schon ein einziger falscher Block kann die Rechnung kippen. Nicht weitermachen, solange ein Fehler gemeldet wird.

### Schritt 5: Rechnen

    python3 werkzeug/planen.py level/<Nummer>.txt

Das dauert meist 10 bis 30 Sekunden, höchstens gut eine Minute (`timeout` 300 Sekunden). Es ist besser als `colony.py loesen`, weil es für die verdeckten Kisten viele mögliche Varianten durchspielt und nur Züge nimmt, nach denen der Sieg in möglichst vielen Varianten offen bleibt.
- **VOLLSTÄNDIGE LÖSUNG:** Alle Kisten sind bekannt. Tabelle ausgeben. Quote unter 80 %: einmal mit `--zeit 200` wiederholen. Meldet das Werkzeug unbekannte Felder, ist die Quote nur eine Schätzung: Tabelle nur bis zum Öffnen der Truhe ausgeben, dann Screenshot.
- **PLAN BIS ZUR NÄCHSTEN NEUEN KISTE:** Tabelle ausgeben und nach dem letzten Zug um einen Screenshot bitten. Die Prozentzahl der Varianten ist eine Schätzung. Nie als Siegquote verkaufen.
- **KEIN WEG GEFUNDEN:** Bild und Kisten noch einmal prüfen, dann einmal mit `--varianten 24 --zeit 120` wiederholen. Sonst „Neustart“.
- Will der Nutzer weniger Screenshots schicken: `--lang`. Die Folgen sind länger, aber im Test etwas weniger sicher.
- Meldet das Werkzeug „g++ fehlt“: `python3 werkzeug/colony.py loesen level/<Nummer>.txt` benutzen.

Sichtbare Kiste mit runder Kuppe, deren Partner noch verdeckt ist: `Weiß 25 + ?` eintragen, danach ` | ?`. Nicht als einzelne Kiste eintragen.

**Faustregeln bei verdeckten Kisten**
- Keine Kiste auf Risiko nehmen, die komplett auf dem Warteplatz stehen bleibt. Vorher alle Züge spielen, die glatt durchlaufen.
- Sind fast alle Kisten bekannt, die Spaltenlängen vergleichen: Oft sind sie gleich oder fast gleich lang. Die letzten verdeckten Kisten stecken dann eher in der kürzeren Spalte. Das ist nur ein Indiz.
- Nicht eine Spalte tief ausräumen, während andere noch voll sind. Spalten mit vielen verdeckten Kisten früh aufdecken, solange alle Plätze frei sind.
- Geht ein Versuch verloren: vor dem Neustart noch einen Zug tippen lassen, der neue Kisten aufdeckt, und sofort einen Screenshot machen lassen.

### Schritt 6: Neuer Screenshot oder Video
Von einem Video das letzte ruhige Bild nehmen: `ffmpeg -ss SEKUNDE -i video.mp4 -frames:v 1 bild.png`. Am besten läuft darauf keine Ameise.
1. Neu sichtbare Kisten in `level/<Nummer>.txt` eintragen. Die Datei beschreibt weiter den **Start**, also gespielte Kisten nicht löschen.
2. Stand auslesen, prüfen und weiterrechnen, alles in **einem** Aufruf:

       python3 werkzeug/planen.py level/<Nummer>.txt --bild BILD --gespielt "2.1 1.1" --wartend "Gelb 5 + Rot 0"

3. Das Prüfbild `level/<Nummer>_ansicht.png` ansehen (links Bild mit erkannten Buchstaben, rechts die Kisten) und die Farben der nächsten Züge selbst nachzählen.
   - **STAND PASST:** Alle Blockzahlen stimmen mit den gespielten Kisten überein. Keine weiteren Ausschnitte nötig, wenn deine Zählung passt.
   - **STAND PASST NICHT:** Das Werkzeug nennt Farbe und Fehlzahl und rechnet nicht. Nur diese Farben vergrößert ansehen, `level/<Nummer>_stand.txt` korrigieren und mit `--stand level/<Nummer>_stand.txt` statt `--bild` wiederholen.

   `--gespielt` = alle bisherigen Züge als Spalte.Gruppe, gezählt wie beim Start. `--wartend` = Kisten, die noch auf den Warteplätzen stehen, mehrere Gruppen mit `|` trennen. Eine fertige Kiste ohne Zahl in einem Paar ist `0`.

   Gibt es eine Truhe, rechnet das Werkzeug ihren Zähler selbst auf den Stand um und gibt ihn aus. Die Zahl muss zum Screenshot passen. Weicht sie ab: Stand nachzählen oder die abgelesene Zahl mit `--truhe-zaehler "1=158"` vorgeben. Ist die Truhe schon offen: die Felder `1` in der Stand-Datei durch die sichtbaren Farben ersetzen und den Inhalt möglichst unter `UNTER` eintragen.

Sind alle Kisten bekannt und es gibt vom jetzigen Stand aus keine gute Lösung: „Neustart“ empfehlen und die Lösung vom Levelstart ausgeben.

### Schritt 7: Ergebnis speichern
- **Gewonnen:** `STATUS geloest` und die Zugfolge unter `LOESUNG` eintragen.
- **Verloren:** Ursache als kurzen Satz unter `HINWEISE` eintragen, höchstens fünf Sätze. Keine Zugfolge.
- Den Skill dem Nutzer mit der neuen Level-Datei zum Speichern anbieten.

## Spielregeln

**Ziel:** Alle Blöcke abräumen. Ein Level ist nach jedem Neustart genau gleich.

**Ameisen**
- Sie kommen aus dem Loch unten, laufen außen um das Bild und erreichen nur Blöcke, die am Rand liegen oder an eine freie, nach außen offene Fläche grenzen.
- Jede Ameise nimmt den untersten erreichbaren Block ihrer Farbe, in der Reihe von links nach rechts.
- Eine Kiste räumt nur ihren exakten Farbton ab.

**Kisten**
- Nur die vorderste Kiste einer Spalte ist antippbar. Ihre Zahl ist die Zahl der Blöcke, die sie abräumt.
- Es gibt 5 Warteplätze. Eine Kiste bleibt dort, bis ihre Zahl 0 ist.
- **Stau = verloren:** Alle Plätze sind belegt oder zu wenige frei, und keine Kiste findet mehr einen Block.
- Leere Spalten verschwinden, die übrigen rücken zusammen. Nenne dem Nutzer immer die Spalte, wie sie **jetzt** steht. Die Tabelle des Werkzeugs macht das schon.

**Röhren:** Verbundene Kisten starten gemeinsam, brauchen je einen Platz und geben alle Plätze erst frei, wenn alle fertig sind. Hängt eine Kiste an einer anderen Spalte, müssen beide vorne stehen.

**Schloss und Schlüssel:** Das Schloss versperrt die Kisten dahinter. Es öffnet nur, wenn der Weg vom Bildrand zum Schlüssel frei ist **und** das Schloss in der ersten Reihe steht.

**Baumstamm:** Er liegt über einer ganzen Spalte und trägt eine farbige Scheibe mit Zähler. Der Zähler sinkt mit jeder fertig gespielten Kiste in der Farbe der Scheibe (weiße Scheibe mit 4 = 4 weiße Kisten). Bei 0 gibt er die Spalte frei. Die Kisten dieser Farbe früh einplanen.

**Truhen:** Die Zahl sinkt mit jedem Block in der Farbe des Truhenrands. Bei 0 öffnet sie und gibt die Blöcke darunter frei. **Schokoladentafeln** zählen jede Farbe.

**Fragezeichen-Kisten** zeigen ihre Farbe erst ganz vorne.

## Regeln für das Spielen

1. Immer nur einen Zug tippen. Der nächste kommt erst, wenn **keine Ameise mehr läuft**. Eine stehende Zahl reicht nicht: Laufende Ameisen legen noch Blöcke frei.
2. Reihenfolge der Tabelle nicht ändern, auch wenn eine andere Kiste gerade bequem erreichbar ist.
3. Weicht ein Rest deutlich von der Prognose ab: nicht weitertippen, Screenshot schicken.

## Ohne Python

Dann gibt es keine sichere Lösung. Sage das dem Nutzer. Plane höchstens drei Züge und bitte danach um einen Screenshot. Prüfe jeden Zug mit dieser Liste, alle Antworten müssen „ja“ sein:

1. Steht die Kiste vorne, und bei einer Röhre auch jeder Partner?
2. Sind für **jede** Kiste der Gruppe mindestens so viele Blöcke erreichbar wie ihre Zahl?
3. Haben Kisten derselben Farbe, die noch laufen oder warten, zusammen genug Blöcke?
4. Bleiben nach dem Zug mindestens 2 Plätze frei?
5. Wird die Farbe nicht später gebraucht, um eine eingeschlossene Farbe freizulegen?

Gibt es mehrere mögliche Züge, nimm in dieser Reihenfolge: (a) die Kiste, die sicher ganz durchläuft, (b) die Kiste, hinter der ein großes Paar oder ein `?` steht, (c) die Farbe, die den Weg zum Schlüssel oder zu eingeschlossenen Farben öffnet. Spiele große Paare früh, solange viele Plätze frei sind. Die meisten Niederlagen entstehen, weil am Ende nur noch Paare übrig sind.