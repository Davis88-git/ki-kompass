# KI-Kompass

Ein KI-Lernkurs für Einsteiger als statische, iPhone-taugliche Seite: Deutsch, große Schrift, kurze Lektionen
mit Hörfassung, Übung in der ChatGPT-App und kleinem Quiz. Dazu jede Woche „KI-Nachrichten – einfach
erklärt“. Kein Login, kein Server, kein Tracking. Technisch ein Ableger von
[daily-ai-briefing](https://github.com/Davis88-git/daily-ai-briefing) (GitHub Actions + Gemini Free Tier +
GitHub Pages).

## Was der Lernende bekommt

- **20 Lektionen in 5 Teilen** ([kurs/kurs.yaml](kurs/kurs.yaml)): Was ist KI? · Erste Schritte mit ChatGPT ·
  KI im Alltag (Briefe, Fotos, Reisen, Werkstatt, Enkel, Beraterwissen) · Mit Verstand und Vorsicht (Fehler,
  Datenschutz, **Betrug/Enkeltrick mit KI-Stimme**, Deepfakes) · KI in der Welt (Arbeit, EU-Regeln, Ausblick)
- Je Lektion (5–8 Min.): Text, **🎧 Gespräch zweier KI-Stimmen** (+ Mitlesen), **🔊 Vorlesen** per iPhone-Stimme,
  💡 Merksatz, ✋ Übung mit „📋 Frage kopieren“ für ChatGPT, ❓ 2–3 Quizfragen mit Erklärung
- **Fortschritt** nur lokal auf dem Gerät (localStorage): „Weiter mit Lektion X“, Häkchen, Fortschrittsbalken
- **A− / A+** für die Schriftgröße, helles/dunkles Design automatisch, große Tippflächen
- **📰 Nachrichten der Woche**: 3 Meldungen aus deutschsprachigen Quellen, einfach erklärt, mit „Was heißt das
  für mich?“ und Verweis auf die passende Lektion
- **📖 Begriffe A–Z** und **❔ Hilfe** (inkl. Anleitung „Zum Home-Bildschirm“, optional Knopf „Marco fragen“)

## So funktioniert's

```text
Push auf main ──────────────┐
Cron täglich 05:23 UTC ─────┼─► update: Kurs validieren
Run workflow (manuell) ─────┘           ─► sonntags/manuell: Nachrichten (Feeds → 1 Gemini-Request → data/news.json)
                                        ─► Hörfassungen fehlender/geänderter Lektionen (max. 4 je Lauf):
                                           Gemini-Dialog → kurs/skripte/<id>.json → Gemini-TTS → audio/<id>-<hash>.mp3
                                        ─► Commit der erzeugten Dateien [skip ci]
                              build: Tests + python -m kompass build → dist/ ─► deploy: GitHub Pages
```

Die **Lektionstexte sind fest im Repo** (von Hand geprüft) – Gemini erzeugt nur Hörfassung und Nachrichten.
Ändert sich eine Lektion, wird ihre Hörfassung automatisch neu erzeugt. Fehlschläge bei Gemini sind nicht fatal:
Die Seite wird mit dem vorhandenen Stand gebaut, der nächste Lauf holt Fehlendes nach.

| Pfad | Zweck |
|---|---|
| `kurs/kurs.yaml` | Lehrplan: Module und Reihenfolge der Lektionen |
| `kurs/lektionen/*.yaml` | Eine Datei je Lektion (Format siehe unten) |
| `kurs/glossar.yaml` | Begriffe A–Z |
| `kurs/skripte/*.json` | Von Gemini erzeugte Dialoge der Hörfassungen – prüfbar und korrigierbar |
| `audio/*.mp3` | Hörfassungen (Dateiname enthält Hash des Dialogs) |
| `data/news.json`, `data/seen.json` | Nachrichten-Archiv (12 Wochen) und bereits gesehene Artikel |
| `config.yaml` | Zielgruppe, Modelle, Stimmen, Nachrichten-Feeds und -Themen, Hilfe-Link |
| `kompass/` | Python-Paket (`python -m kompass build|news|audio`) |
| `templates/` | Jinja2-Seiten, CSS, JS (inline eingebettet, CSP per Hash) |

## Einrichtung (einmalig)

Wie bei daily-ai-briefing; derselbe Gemini-Key kann verwendet werden (Free Tier, **kein Billing verknüpfen**).

1. **Repository** öffentlich anlegen, z. B. `ki-kompass` (ohne README/.gitignore/Lizenz).
2. **Secret:** Settings → Secrets and variables → Actions → `GEMINI_API_KEY`.
3. **Pages:** Settings → Pages → Source: **GitHub Actions**.
4. **Rechte:** Settings → Actions → General → Workflow permissions → **Read and write permissions**.
5. **Pushen:**

   ```powershell
   git remote add origin https://github.com/Davis88-git/ki-kompass.git
   git push -u origin main
   ```

6. Der erste Lauf startet durch den Push, erzeugt die ersten 4 Hörfassungen und veröffentlicht die Seite.
   Die restlichen Hörfassungen kommen mit den täglichen Läufen (oder schneller: Actions → **KI-Kompass** →
   **Run workflow**). Erste Nachrichten: am Sonntag oder per **Run workflow** mit Haken „news“.
7. **Hörfassungen gegenhören** und bei Bedarf `kurs/skripte/<id>.json` korrigieren (siehe unten).

**Zuverlässiger Zeitplan:** GitHubs Cron ist „best effort“. Wie bei daily-ai-briefing kann cron-job.org den
Workflow per API starten (`…/actions/workflows/ki-kompass.yml/dispatches`, Body `{"ref":"main"}`), z. B. sonntags
morgens. Manuelle/API-Läufe erzeugen die Nachrichten nur mit `"inputs":{"news":"true"}`.

## Auf das iPhone bringen

1. Link in **Safari** öffnen (nicht in WhatsApp-Vorschau oder Chrome).
2. Teilen-Symbol (bei neueren iOS-Versionen zuerst „…“) → **Zum Home-Bildschirm** → **Hinzufügen**.
3. Ab dann über das 🧭-Symbol öffnen. Wichtig: Safari löscht Daten von Webseiten, die man länger nicht
   besucht – als Home-Bildschirm-App bleibt der Fortschritt erhalten. Die Seite zeigt selbst einen Hinweis,
   solange sie nicht installiert ist.
4. Gemeinsam die Lektion „ChatGPT auf das iPhone holen“ machen; danach geht es allein weiter.

## Inhalte pflegen

**Lektion anlegen/ändern:** `kurs/lektionen/<id>.yaml` (ID: `a-z`, `0-9`, `-`), in `kurs/kurs.yaml` einplanen,
pushen. Nicht eingeplante Dateien gelten als Entwurf. Tippfehler im Format brechen den Build mit klarer Meldung ab.

```yaml
titel: "Kurzer Titel"
kurz: "Ein Satz für die Übersicht."
dauer: 6                       # Minuten
text: |
  Absätze durch Leerzeile getrennt. **fett** ist erlaubt.

  ## Zwischenüberschrift
  - Aufzählung
  - noch ein Punkt
merksatz: "Das Wichtigste in einem Satz."
uebung:                        # optional
  titel: "Probieren Sie es aus"  # optional
  schritte: ["Schritt 1", "Schritt 2"]
  frage: "Text, der mit „Frage kopieren“ in ChatGPT eingesetzt wird"   # optional
quiz:                          # optional, bis 5 Fragen
  - frage: "…?"
    antworten: ["A", "B", "C"]
    richtig: 2                 # ab 1 gezählt
    erklaerung: "Warum B richtig ist."
```

**Hörfassung korrigieren:** In `kurs/skripte/<id>.json` den Text im `dialog` ändern und pushen – nur die MP3 wird
neu vertont, das Skript bleibt. Komplett neu schreiben lassen: Skriptdatei löschen. Sprecher, Stimmen und
Sprechtempo stehen unter `audio` in `config.yaml`.

**„Marco fragen“-Knopf:** `site.help_link` in `config.yaml`, z. B. `https://wa.me/49170…` oder `mailto:…`.
Achtung: Repo und Seite sind öffentlich – eine Telefonnummer stünde damit im Netz.

**Nachrichten:** Quellen, Themen und Ausschlüsse unter `news` in `config.yaml`. Nur deutschsprachige Feeds,
damit die verlinkten Originalartikel lesbar sind. Titel, Link, Quelle und Datum kommen immer 1:1 aus dem Feed.

## Lokal entwickeln

```powershell
uv venv --python 3.14 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

.venv\Scripts\python -m kompass build               # Seite nach dist/ (kein Key nötig)
.venv\Scripts\python -m kompass news --dry-run      # echte Feeds, Auswahl ohne KI, schreibt nichts
.venv\Scripts\python -m kompass audio --dry-run     # zeigt, welche Lektionen vertont würden
.venv\Scripts\python -m unittest discover -s tests  # Unit-Tests
.venv\Scripts\python -m http.server 8000 --directory dist   # Vorschau: http://localhost:8000/
```

Echte Läufe lokal: `.env.example` nach `.env` kopieren, Key eintragen, dann `python -m kompass audio --only was-ist-ki`
bzw. `python -m kompass news`. Icons neu erzeugen: `uv run --no-project --with pillow python tools/make_icons.py`.

## Kosten, Sicherheit & Datenschutz

- 0 €: GitHub Actions/Pages (öffentliches Repo) und Gemini Free Tier ohne Billing. Die Hörfassungen werden nur
  einmal je Lektion erzeugt; danach fallen nur die wöchentlichen Nachrichten an (1 Request).
- Zur EWR-Klausel der Gemini-API-Bedingungen und zur Datennutzung im Free Tier gilt dasselbe wie im
  [README von daily-ai-briefing](https://github.com/Davis88-git/daily-ai-briefing#kosten-sicherheit--datenschutz).
  An Gemini gehen nur die öffentlichen Lektionstexte und Feed-Titel/-Anreißer.
- Der Lernende braucht kein Konto; der Fortschritt verlässt das Gerät nie. Seite mit `noindex`, keine
  externen Ressourcen, strikte Content-Security-Policy, nur `http(s)`-Links aus Feeds.
- LLM-Ausgaben gelten als nicht vertrauenswürdig: Autoescaping, Feed-Texte und Lektionen im Prompt als Daten markiert.
- Die Lektionen beschreiben die ChatGPT-App (Stand Dezember 2026) bewusst allgemein; ändert OpenAI die Oberfläche,
  die betroffenen Schritte in den YAML-Dateien anpassen.
