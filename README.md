# KI-Kompass

Ein KI-Lernkurs für **Einsteiger, Fortgeschrittene und Experten** als statische, handytaugliche Seite: Deutsch,
große Schrift, kurze Lektionen mit Hörfassung, Übung im KI-Assistenten der Wahl (ChatGPT, Gemini, Claude,
Copilot …) und kleinem Quiz – dazu **Punkte, Level und Erfolge** und eine **Werkstatt** mit Praxis-Missionen.
Jede Person passt den Kurs über **„Mein Profil“** an sich an – Profil und Spielstand bleiben auf dem Gerät.
Dazu jede Woche „KI-Nachrichten – einfach erklärt“. Kein Login, kein Server, kein Tracking. Technisch ein
Ableger von [daily-ai-briefing](https://github.com/Davis88-git/daily-ai-briefing) (GitHub Actions + Gemini Free
Tier + GitHub Pages).

## Was die Lernenden bekommen

Der Kurs hat drei **Stufen** ([kurs/kurs.yaml](kurs/kurs.yaml) → `stufen`); beim ersten Öffnen (oder im Profil)
wählt man seine Erfahrung, der große „Weiter“-Knopf beginnt dann bei der passenden Stufe. Alle Stufen bleiben
immer offen.

- 🌱 **Einsteiger – 16 Grundlagen-Lektionen für alle:** Was ist KI? · Erste Schritte mit dem KI-Assistenten ·
  Briefe & Fotos · Mit Verstand und Vorsicht (Fehler, Datenschutz, **Schockanruf mit KI-Stimme**, Deepfakes) ·
  KI in der Welt (Arbeit, EU-Regeln, Ausblick) – plus **8 Wahl-Lektionen nach Interessen:** Familie ·
  Handwerk/Haus/Garten · Beruf/Büro · Reisen · Gesundheit · Kochen/Haushalt · Verein/Ehrenamt · Fotos/Erinnerungen
- 🚀 **Fortgeschritten – 10 Lektionen:** Prompting wie ein Profi (Bausteine, Beispiele, Schritt für Schritt,
  Prompts verbessern) · Die KI auf sich einstellen (eigene Anweisungen, Dokumente & Daten, Recherche, Bilder) ·
  Zuverlässig und sicher arbeiten (Ergebnisse prüfen, Datenschutz für Profis)
- 🧠 **Experte – 10 Lektionen:** Automatisieren (Aufgaben finden, **Skills bauen**, Agenten verstehen, Werkzeuge
  anbinden) · Tiefer verstehen (Tokens & Kontext, Wissensbasis/RAG, Testen & Vergleichen, Sicherheit für Agenten,
  lokale Modelle) · KI im Team einführen
- Je Lektion (5–12 Min.): Text, **🎧 Gespräch zweier KI-Stimmen** (+ Mitlesen), **🔊 Vorlesen** per Gerätestimme,
  💡 Merksatz, 📱 Anleitung für die eigene KI-App, ✋ Übung mit „📋 Frage kopieren“ und **Rückmeldung**, ❓ 2–3
  Quizfragen
- **Fortschritt** nur lokal auf dem Gerät: „Weiter mit Lektion X“, Häkchen, Fortschrittsbalken je Stufe
- **A− / A+** für die Schriftgröße, helles/dunkles Design automatisch, große Tippflächen
- **📰 Nachrichten der Woche**: 3 Meldungen aus deutschsprachigen Quellen, einfach erklärt, mit „Was heißt das
  für mich?“ und Verweis auf die passende Lektion
- **📖 Begriffe A–Z**, **❔ Hilfe** und **👤 Mein Profil**

## Spielelemente (Punkte, Level, Erfolge)

Alles läuft im Browser (`localStorage`, Schlüssel `kompass-spiel`); die Regeln stehen in
[kurs/spiel.yaml](kurs/spiel.yaml), die Praxis-Aufgaben in [kurs/missionen.yaml](kurs/missionen.yaml). Wer lieber
ohne Spiel lernt, schaltet es im Profil aus (der Spielstand läuft still weiter).

| Baustein | Beschreibung |
|---|---|
| **Punkte (XP)** | Lektion erledigt (Einsteiger 30 / Fortgeschritten 50 / Experte 80), Quizfrage richtig (10, einmalig), Quiz perfekt (+20), Übung ausprobiert (15), Mission (je Mission), Tagesbonus (10) |
| **Level** | 12 Level von „Neugierig“ 🌱 bis „KI-Legende“ 👑 (u. a. Prompt-Handwerker, Skill-Schmied, Agenten-Architekt, KI-Stratege) |
| **Erfolge** | 44 Erfolge, teils geheim, mit Fortschrittsbalken: z. B. „Erster Skill“, „Prompt-Routine“ (20 Prompts), „Wochenserie“, „Faktenprüfer“, „Agenten-Führerschein“ |
| **Rückmeldungen** | Nach jeder Übung 😀/🙂/😕; Missionen zusätzlich mit Notiz. Ehrliche Rückmeldung zählt (auch „hat nicht geklappt“ gibt Punkte) |
| **Werkstatt** | 🎯 Praxis-Missionen je Stufe, z. B. „Mein erster Skill“, „Fünf Behauptungen prüfen“, „Eine Aufgabe automatisieren“, „Prompt-Injection-Köder“ |
| **Prompt-Zähler** | Auf „🏆 Erfolge“ meldet man selbst jeden genutzten Prompt (bis 5 Einträge/Tag mit Punkten) |
| **Serie** | Aufeinanderfolgende aktive Tage (Erfolge ab 3, 7, 30 Tagen) |
| **Sicherung** | „Spielstand-Code kopieren / wiederherstellen“ (Gerätewechsel, iPhone-Home-Bildschirm-App hat eigenen Speicher) |

Erfolge hängen an **Zählern** (`lektionen`, `lektionen_<stufe>`, `module`, `stufen`, `quiz_richtig`,
`quiz_perfekt`, `uebungen`, `prompts`, `missionen`, `mission_<tag>`, `rueckmeldungen`, `serie`, `tage`, `xp`,
`level`). Der Build prüft Zähler, Stufen und Missions-Tags und bricht bei Tippfehlern mit klarer Meldung ab.
Erfolgs- und Missions-IDs nie umbenennen. Der Spielstand ist reine Selbstauskunft – ohne Server gibt es keine
Bestenliste; das ist Absicht (Datenschutz, keine Konten).

**Wenn die statische Seite nicht mehr reicht:** Konto + geräteübergreifender Spielstand, Team-Ranglisten oder
Missions-Auswertung wären der Moment für Firebase (Auth + Firestore, PWA-Service-Worker) wie in `family-brain`.
Die Spiellogik in `templates/app.js` ist so getrennt (`aktion()`, `cleanStand()`), dass nur das Laden/Speichern des
Spielstands ausgetauscht werden müsste.

## Personalisierung

Ein Repo, eine Seite für alle – angepasst wird im Browser. **Normalfall: Link zur Seite schicken, fertig.** Beim
ersten Öffnen fragt die Startseite nur „Welche KI-App?“ und „Was interessiert Sie?“ (oder „Überspringen“). Alles
Weitere steht freiwillig unter „👤 Mein Profil“:

| Im Profil | Wirkung |
|---|---|
| KI-App (ChatGPT, Gemini, Claude, Copilot, andere) | App-Anleitungen (installieren, sprechen, Foto, Datenschutz) und „{assistent}“ in Übungen |
| Interessen | Passende Wahl-Lektionen erscheinen; die übrigen stehen unter „Weitere Themen“ |
| Erfahrung (Einsteiger, Fortgeschritten, Experte) | Der „Weiter“-Knopf beginnt bei dieser Stufe; deren Abschnitt ist aufgeklappt |
| Punkte und Erfolge anzeigen | Schaltet Level-Anzeige, Meldungen, Werkstatt- und Erfolge-Links ein oder aus |
| Alter, Beruf, Hobbys, Familie (optional) | Werden in die Übungsfragen eingesetzt, die man selbst in die KI-App kopiert |
| Vorname | Begrüßung auf der Übersicht |
| Ansprechperson (WhatsApp, SMS, Anruf oder E-Mail) | Knopf „💬 Frage? … fragen“ unten auf jeder Seite |

- **Datenschutz:** Das Profil liegt nur im `localStorage` des Geräts. Im Repo steht nichts Persönliches.
- **Für andere vorab einrichten (optional, z. B. inkl. Ansprechperson):** Profil ausfüllen → „🔗 Link erstellen und teilen“. Die Angaben stecken im `#`-Teil des
  Links (wird nie an einen Server geschickt). Die Person öffnet den Link, prüft und tippt „Speichern“.
- **Ohne Profil** sieht man alle Lektionen und die ChatGPT-Anleitungen (`standard` in `kurs/assistenten.yaml`).
- **Lektionstexte und Hörfassungen sind für alle gleich**; nur Übungen und App-Anleitungen sind personalisiert.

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
| `kurs/kurs.yaml` | Lehrplan: Interessen, Module und Reihenfolge der Lektionen |
| `kurs/lektionen/*.yaml` | Eine Datei je Lektion (Format siehe unten) |
| `kurs/assistenten.yaml` | App-Anleitungen je KI-Assistent |
| `kurs/glossar.yaml` | Begriffe A–Z |
| `kurs/spiel.yaml` | Punkte, Level und Erfolge (Spielregeln) |
| `kurs/missionen.yaml` | Praxis-Missionen der Werkstatt |
| `kurs/skripte/*.json` | Von Gemini erzeugte Dialoge der Hörfassungen – prüfbar und korrigierbar |
| `audio/*.mp3` | Hörfassungen (Dateiname enthält Hash des Dialogs) |
| `data/news.json`, `data/seen.json` | Nachrichten-Archiv (12 Wochen) und bereits gesehene Artikel |
| `config.yaml` | Zielgruppe, Modelle, Stimmen, Nachrichten-Feeds und -Themen |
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
   Die restlichen Hörfassungen kommen mit den täglichen Läufen (44 Lektionen ≈ 11 Tage; schneller: Actions →
   **KI-Kompass** → **Run workflow**, mehrmals am Tag). Erste Nachrichten: am Sonntag oder per **Run workflow**
   mit Haken „news“.
7. **Hörfassungen gegenhören** und bei Bedarf `kurs/skripte/<id>.json` korrigieren (siehe unten).

**Zuverlässiger Zeitplan:** GitHubs Cron ist „best effort“. Wie bei daily-ai-briefing kann cron-job.org den
Workflow per API starten (`…/actions/workflows/ki-kompass.yml/dispatches`, Body `{"ref":"main"}`), z. B. sonntags
morgens. Manuelle/API-Läufe erzeugen die Nachrichten nur mit `"inputs":{"news":"true"}`.

## Jemanden einrichten

1. Selbst die Seite öffnen → **👤 Mein Profil** → für die Person ausfüllen (KI-App, Interessen, optional Alter,
   Beruf, Hobbys, Familie – und sich selbst als Ansprechperson) → **🔗 Link erstellen und teilen**.
   Nicht auf „Speichern“ tippen, sonst wird es Ihr eigenes Profil.
2. Bei der Person (am besten gemeinsam): Seite in **Safari** öffnen → Teilen-Symbol (bei neueren iOS-Versionen
   zuerst „…“) → **Zum Home-Bildschirm** → **Hinzufügen**. Android/Chrome: ⋮ → **Zum Startbildschirm hinzufügen**.
3. Die App über das 🧭-Symbol öffnen → **Mein Profil** → den Profil-Link kopieren und **„📋 Kopierten Link
   einsetzen“** → **Speichern**. Grund: Auf dem iPhone haben Home-Bildschirm-Apps einen eigenen Speicher; ein in
   Safari gespeichertes Profil (und Fortschritt) wandert nicht mit. Ohne Home-Bildschirm-App genügt es, den Link
   einfach zu öffnen und zu speichern – Safari löscht Daten selten besuchter Seiten aber irgendwann.
4. Gemeinsam die Lektion „Den KI-Assistenten aufs Handy holen“ machen; danach geht es allein weiter.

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
interesse: garten              # optional: nur bei diesem Profil-Interesse (Schlüssel aus kurs.yaml → interessen)
anleitung: foto                # optional: App-Anleitung aus assistenten.yaml → anleitungen
uebung:                        # optional
  titel: "Probieren Sie es aus"  # optional
  schritte: ["Öffnen Sie {assistent}.", "Schritt 2"]
  frage: "[[Ich bin {alter} Jahre alt. ]]Text, der mit „Frage kopieren“ in die KI-App kommt"   # optional
quiz:                          # optional, bis 5 Fragen
  - frage: "…?"
    antworten: ["A", "B", "C"]
    richtig: 2                 # ab 1 gezählt
    erklaerung: "Warum B richtig ist."
```

**Platzhalter** (nur in `uebung`, der Text ist für alle gleich): `{assistent}` wird immer gefüllt (ChatGPT, Gemini …;
in der Hörfassung „Ihre KI-App“). `{alter}`, `{beruf}`, `{hobbys}`, `{familie}` können leer sein und müssen deshalb
in `[[…]]` stehen – fehlt die Angabe, entfällt der ganze Abschnitt. Sätze so formulieren, dass jeder App-Name
passt: „Öffnen Sie {assistent}“, „setzen Sie sie in {assistent} ein“. Der Build prüft diese Regeln.

**Neue KI-App oder neues Interesse:** Assistent in `kurs/assistenten.yaml` ergänzen (alle Anleitungen sind Pflicht)
bzw. Interesse in `kurs/kurs.yaml` → `interessen` eintragen und mindestens eine Lektion mit `interesse:` anlegen.
Lektions-IDs nie umbenennen – der Fortschritt der Lernenden hängt daran.

**Stufen:** In `kurs/kurs.yaml` → `stufen` stehen Einsteiger, Fortgeschritten und Experte (Reihenfolge =
Schwierigkeit). Jedes Modul trägt `stufe: <schlüssel>` (ohne Angabe: die erste Stufe) und die Module müssen nach
Stufe sortiert sein. `zielgruppe` und `sprache` einer Stufe ersetzen die Angaben aus `config.yaml` nur im
Prompt der Hörfassung (Experten-Lektionen dürfen Fachbegriffe nutzen). Neue Stufe = neuer Eintrag in `stufen`
und in `kurs/spiel.yaml` → `punkte.lektion` (Punkte je Lektion).

**Mission anlegen:** Eintrag in `kurs/missionen.yaml` (`id`, `stufe`, `titel`, `aufgabe`, `schritte`, optional
`prompt` zum Kopieren, `ergebnis` = Leitfrage der Rückmeldung, `xp`, `prompts` = Beitrag zum Prompt-Zähler,
`tags`). Aus Tags entstehen Zähler `mission_<tag>`, an die Erfolge in `kurs/spiel.yaml` anknüpfen. Platzhalter wie
in Übungen.

**Erfolg anlegen:** Eintrag in `kurs/spiel.yaml` → `erfolge` (`id`, `titel`, `symbol`, `text`, `zaehler`, `min`,
optional `punkte`, `geheim`).

**Hörfassung korrigieren:** In `kurs/skripte/<id>.json` den Text im `dialog` ändern und pushen – nur die MP3 wird
neu vertont, das Skript bleibt. Komplett neu schreiben lassen: Skriptdatei löschen. Sprecher, Stimmen und
Sprechtempo stehen unter `audio` in `config.yaml`.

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
- Lernende brauchen kein Konto; Fortschritt und Profil verlassen das Gerät nie (Profil-Links tragen die Angaben
  nur im `#`-Teil). Seite mit `noindex`, keine externen Ressourcen, strikte Content-Security-Policy, nur
  `http(s)`-Links aus Feeds; Profilwerte werden geprüft und nur als Text eingesetzt.
- LLM-Ausgaben gelten als nicht vertrauenswürdig: Autoescaping, Feed-Texte und Lektionen im Prompt als Daten markiert.
- Die App-Anleitungen (Stand Dezember 2026) sind bewusst allgemein gehalten und enden mit einem Ausweg; ändern die
  Anbieter ihre Oberfläche, die Schritte in `kurs/assistenten.yaml` anpassen.
