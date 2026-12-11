# Program for Teachers who want to begehen 🎵 Arbeitzeitbetrug 🎵

Ein Python-Grundstein für Lehrkräfte: **Schülerlautstärke-Detektor**, **Sitzplan-Speicher**, **Hausaufgaben-Schreiber (powered by AI)** und mehr.

> **Spaßprojekt, keine echte Arbeitszeitbetrug-Software.** Der Name ist ein Running Gag. Das Tool erfasst keine Arbeitszeiten, keine Personen und keine Gespräche. Die Lärmampel misst ausschließlich den Schallpegel und speichert keine Audiodaten.

---

## Was ist das?

Ein sauber strukturierter Startpunkt für ein Schulprojekt oder einen Werkzeugkasten für den Unterrichtsalltag. Die drei Bereiche sind bewusst getrennt und lassen sich einzeln weiterbauen:

| Modul | Zweck | Status |
|---|---|---|
| 🎵 **Lärmampel** | Mikrofon-basierte Pegelmessung mit Schwelle, Vorwarnung, Hysterese und Statistik | Grundstein fertig |
| 🪑 **Sitzplan-Speicher** | Sitzpläne als JSON anlegen, anzeigen, verschieben, speichern | Grundstein fertig |
| 📚 **Hausaufgaben-Schreiber** | Arbeitsblätter, Hinweise und Quizze per KI erzeugen – öffentlich ohne Key, lokal per Ollama oder mit API-Key | Grundstein fertig |
| 🖥️ **CLI** | Ein Einstiegspunkt für alles | fertig |
| ✅ **Tests + CI** | Unit-Tests und GitHub Actions | fertig |

**Wichtig:** Die Lärmampel ist kein Überwachungswerkzeug. Sie speichert nur aggregierte Pegelwerte (z. B. Durchschnitt, Spitze, Sekunden über der Schwelle), niemals Roh-Audio. Details stehen in [docs/DATENSCHUTZ.md](docs/DATENSCHUTZ.md).

---

## Schnellstart

```bash
# in den Projektordner wechseln
cd /media/ben/2d7b00bc-6067-46d0-985b-a572f7bba2f9/repos/Program-for-Teachers-who-want-to-begehen-Arbeitszeitbetrug

# virtuelle Umgebung anlegen
python3 -m venv .venv
source .venv/bin/activate

# Basis + Mikrofon + Test-Tools installieren
pip install -e ".[mic,dev]"

# Umgebung prüfen
python main.py doctor

# Lärmampel ohne Mikrofon testen (Simulation)
python main.py monitor --simulate --duration 10

# Lärmampel mit Mikrofon starten
python main.py monitor --threshold 65
```

Beenden mit `Ctrl+C`. Es werden nur Pegelwerte verarbeitet, keine Aufnahmen geschrieben.

### Ohne Installation testen

Die Kernlogik (Monitor, Sitzplan, Statistik) läuft mit der Standardbibliothek:

```bash
python main.py monitor --simulate --duration 5
python main.py seating new --rows 4 --cols 6
```

Für das echte Mikrofon wird `sounddevice` benötigt:

```bash
pip install -e ".[mic]"
```

---

## Lärmampel

```bash
python main.py monitor --threshold 65 --warning-margin 5 --cooldown 8
```

Wichtige Optionen:

| Option | Bedeutung |
|---|---|
| `--threshold 65` | Ab diesem Pegel ist es „zu laut“ |
| `--warning-margin 5` | Gelber Bereich 5 dB unter der Schwelle |
| `--reset-margin 3` | Hysterese: erst 3 dB unter der Schwelle wird zurückgeschaltet |
| `--smoothing 0.25` | Glättung (0 = träge, 1 = reagiert sofort) |
| `--cooldown 5` | Mindestabstand zwischen Erinnerungen in Sekunden |
| `--calibration-db 0` | Offset, falls mit einem Referenz-Schallpegelmesser kalibriert |
| `--simulate` | Demo ohne Mikrofon |
| `--save-session` | Aggregierte Statistik als JSON unter `data/sessions/` speichern |

Beispielausgabe (interaktiv):

```text
[██████████░░░░░░░░░░░░░░░░░░]  62.4 dB  ACHTUNG   (Roh:  64.1 dB)
🔔 Zu laut: 66.2 dB (Schwelle 65.0 dB). Bitte etwas leiser.
```

Die Pegel sind ohne Kalibrierung relative dBFS-Werte. Mit `--calibration-db` lässt sich ein Offset setzen, wenn ein geeichtes Messgerät zur Hand ist.

---

## Sitzplan-Speicher

Die CLI zählt Zeilen und Spalten **ab 1**, intern wird 0-basiert gespeichert.

```bash
# Neuen Plan anlegen
python main.py seating new --rows 4 --cols 6

# Schüler:innen setzen
python main.py seating add "Anna" 1 1
python main.py seating add "Ben" 1 2
python main.py seating add "Clara" 2 3

# Anzeigen
python main.py seating show

# Versetzen und entfernen
python main.py seating move "Anna" 2 3
python main.py seating remove "Ben"

# Alle Positionen ausgeben
python main.py seating list

# Anderer Plan
python main.py seating new --plan 5a --rows 5 --cols 6
python main.py seating --plan 5a show
```

Gespeichert wird unter `data/seating/<plan>.json`. Das Format ist bewusst einfach:

```json
{
  "name": "default",
  "rows": 4,
  "cols": 6,
  "seats": {
    "0,0": "Anna",
    "0,1": "Ben",
    "1,2": "Clara"
  }
}
```

Ein Beispiel liegt unter [examples/seating-beispiel.json](examples/seating-beispiel.json).

---

## Hausaufgaben-Schreiber (KI)

Der Generator erzeugt Material **für Lehrkräfte**: Arbeitsblätter mit Lösungsschlüssel, gestufte Hinweise oder ein Quiz. Es gibt drei Wege – zwei davon ohne API-Key.

### 1. Ohne API-Key: öffentliches Free-Modell

```bash
python main.py homework --topic "Bruchrechnung" --grade 6 --provider public
```

Nutzt [Pollinations](https://pollinations.ai) über eine OpenAI-kompatible Schnittstelle. Kein Key nötig, aber anonym stark limitiert: laut Anbieter etwa **1 Antwort pro 45 Sekunden pro IP**. Der Prompt geht an einen externen Dienst – **keine personenbezogenen Daten eingeben**.

### 2. Lokal und privat: Ollama

```bash
# einmalig installieren: https://ollama.com
ollama pull llama3.2

python main.py homework --topic "Photosynthese" --grade 7 --provider ollama
```

Kein API-Key, keine externe Übertragung, kein Rate-Limit. Das Modell läuft lokal. Modellname über `OLLAMA_MODEL` änderbar, Server-URL über `OLLAMA_BASE_URL`.

### 3. Mit API-Key (OpenAI-kompatibel)

```bash
export AI_API_KEY="dein-key"
export AI_BASE_URL="https://api.openai.com/v1"
export AI_MODEL="gpt-4o-mini"

python main.py homework --topic "Photosynthese" --grade 7 --kind worksheet --count 5
python main.py homework --topic "Lineare Funktionen" --grade 9 --kind hints
python main.py homework --topic "Vokabeln Unit 3" --grade 8 --kind quiz
```

`--provider auto` (Default) wählt automatisch: `AI_API_KEY` → OpenAI, sonst Ollama, sonst öffentliches Free-Modell. Mit `--provider stub` läuft alles offline ohne KI.

Optionen:

| Option | Bedeutung |
|---|---|
| `--topic` | Thema (Pflicht) |
| `--grade` | Klassenstufe 1–13 |
| `--kind` | `worksheet`, `hints` oder `quiz` |
| `--count` | Anzahl der Aufgaben (1–20) |
| `--language` | `de` oder `en` |
| `--provider` | `auto`, `public`, `ollama`, `openai` oder `stub` |

Der API-Key wird nur aus der Umgebung gelesen und nicht im Repo gespeichert. Beim Aufruf werden Topic und Prompt an den Anbieter geschickt – **keine Schülerdaten eingeben**. Der System-Prompt weist die KI an, altersgerecht zu arbeiten, keine Quellen zu erfinden und keine personenbezogenen Daten zu verwenden.

---

## Projektstruktur

```text
.
├── main.py                     # Einstiegspunkt
├── lehrer_tool/
│   ├── __init__.py
│   ├── audio.py                # RMS/dBFS, Mikrofon, Simulation
│   ├── monitor.py              # Lärmampel-Zustand, Hysterese, Statistik
│   ├── seating.py              # Sitzplan-Modell und JSON-Speicher
│   ├── homework.py             # KI-Provider: public, ollama, openai, stub
│   ├── storage.py              # atomare JSON-Dateien
│   └── cli.py                  # argparse-CLI
├── tests/                      # Unit-Tests (Standardbibliothek)
├── docs/DATENSCHUTZ.md         # Datenschutz und Grenzen
├── examples/                   # Beispiel-Sitzplan
├── .github/workflows/tests.yml # CI
├── pyproject.toml
└── README.md
```

---

## Tests

```bash
python -m unittest discover -s tests -v
```

Oder mit pytest:

```bash
python -m pytest
```

Die Tests brauchen weder Mikrofon noch API-Key.

---

## Datenschutz und Recht

- **Keine Audioaufnahmen.** Der Mikrofon-Stream wird nur im Arbeitsspeicher ausgewertet.
- **Keine Gesprächsinhalte.** Es wird ausschließlich der Schallpegel berechnet.
- **Keine Personenerkennung.** Keine Stimmerkennung, keine Zuordnung von Geräuschen zu Personen.
- **Nur Aggregate.** Gespeichert werden optional Durchschnitt, Spitze, Sekunden über der Schwelle und die Anzahl der Ereignisse.
- **Sitzplan:** Nur Anzeigenamen. Für echte Klassen besser Pseudonyme oder Kürzel verwenden.
- **KI:** Keine personenbezogenen Daten in Prompts. API-Key nicht committen. `--provider public` schickt Prompts an Pollinations; `--provider ollama` bleibt lokal.
- **Schulrecht beachten:** Mikrofonnutzung im Unterricht kann datenschutzrechtlich relevant sein. Vorher mit Schulleitung bzw. Datenschutzbeauftragten klären und die Klasse informieren.

Mehr dazu: [docs/DATENSCHUTZ.md](docs/DATENSCHUTZ.md)

---

## Roadmap

- [ ] Grafische Oberfläche (Tkinter oder Qt) mit großer Ampel
- [ ] Lärmprofil über eine Unterrichtsstunde als Diagramm
- [ ] Sitzplan-Import aus CSV
- [ ] PDF-Export für Arbeitsblätter
- [x] Lokales KI-Modell über Ollama
- [x] Öffentliches Free-Modell ohne API-Key
- [ ] Modell-Auswahl und Provider-URLs in einer Konfigurationsdatei
- [ ] Konfigurationsdatei statt vieler CLI-Optionen
- [ ] Packaging als `.deb`/Flatpak

---

## Lizenz

MIT – siehe [LICENSE](LICENSE).

Der GitHub-Repo-Name enthält aus technischen Gründen keine Leerzeichen und Emojis (GitHub erlaubt sie nicht). Der eigentliche Projektname steht in der Überschrift oben und in der Repo-Beschreibung.
