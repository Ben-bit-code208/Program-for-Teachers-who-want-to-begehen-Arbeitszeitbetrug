# Datenschutz, Recht und Grenzen

Dieses Projekt ist ein technischer Grundstein für eine Lärmampel und
Unterrichtswerkzeuge. Es ist **kein Überwachungssystem**. Die folgenden
Punkte sind wichtig, wenn das Tool in einer echten Schule eingesetzt wird.

## 1. Keine Audioaufnahmen

Die Lärmampel liest Mikrofonblöcke in den Arbeitsspeicher, berechnet den
Effektivwert (RMS) und verwirft die Samples sofort. Es gibt bewusst keine
Funktion, die Roh-Audio auf die Festplatte schreibt. Im Repository sind
Audioformate in `.gitignore` ausgeschlossen.

Gespeichert werden optional nur Aggregate:

- Zeitstempel des Sitzungsstarts
- Anzahl der Messungen
- Durchschnitts- und Spitzenpegel
- Sekunden über der Schwelle
- Anzahl der Laut-Ereignisse
- die eingestellte Schwelle

Diese Werte lassen keine Rückschlüsse auf Gesprächsinhalte oder einzelne
Personen zu.

## 2. Keine Personenerkennung

Es gibt keine Stimmerkennung, keine Sprecherzuordnung und keine
Auswertung von Inhalten. Das Tool unterscheidet nicht, wer spricht.

## 3. Sitzplan

Der Sitzplan speichert nur einen Anzeigenamen pro Platz. Für echte
Klassen sind Pseudonyme, Kürzel oder Platznummern empfehlenswert. Der
Sitzplan ist keine Notendatei und sollte nicht mit weiteren
personenbezogenen Daten angereichert werden.

## 4. KI-Funktion

Der Hausaufgaben-Generator kann drei Wege nutzen:

| Modus | Datenfluss | Key nötig? |
|---|---|---|
| `--provider public` | Prompt geht an Pollinations (externer Dienst) | nein |
| `--provider ollama` | Prompt bleibt auf dem eigenen Rechner | nein |
| `--provider openai` | Prompt geht an den konfigurierten API-Anbieter | ja |

Dabei gilt:

- Keine Namen, Noten, Diagnosen oder andere personenbezogene Daten in
  den Prompt schreiben – auch nicht bei `ollama`.
- `--provider public` ist ein externer Dienst. Der Anbieter kann Prompts
  verarbeiten und speichern. Für sensible Inhalte oder echte Klassen-
  daten nicht verwenden.
- `--provider ollama` ist die datenschutzfreundlichste Variante, weil
  das Modell lokal läuft.
- Der API-Key wird nur aus der Umgebung gelesen (`AI_API_KEY`) und nicht
  im Repository gespeichert.
- Die Bedingungen und die Datenverarbeitung des jeweiligen Anbieters
  beachten.
- Das öffentliche Free-Modell ist rate-limitiert (ca. 1 Anfrage pro
  45 Sekunden pro IP). Das ist kein Sicherheitsmerkmal, sondern eine
  Begrenzung des Anbieters.
- Ergebnisse fachlich prüfen; KI kann Fehler machen.

## 5. Schulrecht und Einwilligung

Mikrofonnutzung im Unterricht kann datenschutzrechtlich relevant sein.
Vor einem dauerhaften Einsatz:

1. Mit der Schulleitung bzw. dem Datenschutzbeauftragten klären, ob und
   wie eine Pegelmessung zulässig ist.
2. Die Klasse transparent informieren: Was wird gemessen, was wird
   gespeichert, wie lange?
3. Nur so lange messen, wie es für die pädagogische Situation nötig ist.
4. Gespeicherte Statistiken regelmäßig löschen.
5. Keine versteckte oder heimliche Messung.

## 6. Pädagogische Grenzen

Eine Lärmampel ersetzt keine Klassenführung. Sie ist ein visuelles
Feedback-Werkzeug. Die Schwelle sollte gemeinsam mit der Klasse
besprochen und nicht als Strafe eingesetzt werden.

## 7. Empfohlene Standardeinstellungen

- `--threshold 65` als Startwert
- `--cooldown 5` bis `10`, damit Ermahnungen nicht im Sekundentakt kommen
- `--smoothing 0.25`, damit einzelne Geräusche nicht sofort rot auslösen
- `--save-session` nur, wenn die Statistik wirklich gebraucht wird
- Keine dauerhafte Installation ohne Zustimmung der Schule

## 8. Löschen von Daten

Alle lokal gespeicherten Daten liegen unter `data/` und können jederzeit
gelöscht werden:

```bash
rm -rf data/
```

Das Repository selbst enthält keine Schülerdaten.
