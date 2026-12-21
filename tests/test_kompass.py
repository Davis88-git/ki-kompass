from __future__ import annotations

import base64
import json
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from kompass import audio
from kompass.config import ConfigError, load_config
from kompass.feeds import Article
from kompass.kurs import fill, load_curriculum, plain_text, render_text, unplanned
from kompass.llm import InvalidResponse
from kompass.news import NewsItem, add_week, merge, parse_picks, Pick
from kompass.render import render_site

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc)


def config():
    cfg = load_config(ROOT / "config.yaml")
    return cfg.model_copy(update={"models": cfg.models.model_copy(update={"retry_backoff_seconds": [0]})})


def mini_course(root: Path, text: str = "Ein **wichtiger** Text.") -> None:
    (root / "lektionen").mkdir(parents=True)
    (root / "kurs.yaml").write_text(
        'titel: "Test"\ninteressen:\n  garten: "Garten"\nmodule:\n  - titel: "Teil"\n    lektionen: [eins, zwei]\n',
        encoding="utf-8",
    )
    (root / "assistenten.yaml").write_text(
        'standard: alpha\nanleitungen:\n  foto: "Foto schicken"\nassistenten:\n'
        '  alpha:\n    name: "Alpha"\n    anleitungen:\n      foto: ["Alpha-Schritt"]\n'
        '  beta:\n    name: "Beta"\n    anleitungen:\n      foto: ["Beta-Schritt"]\n',
        encoding="utf-8",
    )
    extra = {
        "eins": 'anleitung: foto\nuebung:\n  schritte: ["Öffnen Sie {assistent}."]\n'
                '  frage: "[[Ich bin {alter} Jahre alt. ]]Was ist das?"\n',
        "zwei": "interesse: garten\n",
    }
    for lesson_id in ("eins", "zwei"):
        (root / "lektionen" / f"{lesson_id}.yaml").write_text(
            f'titel: "Lektion {lesson_id}"\nkurz: "kurz"\ndauer: 3\ntext: "{text}"\nmerksatz: "Merken."\n'
            + extra[lesson_id]
            + 'quiz:\n  - frage: "F?"\n    antworten: ["a", "b"]\n    richtig: 2\n    erklaerung: "Weil."\n',
            encoding="utf-8",
        )


def write_lesson_field(root: Path, lesson_id: str, old: str, new: str) -> None:
    path = root / "lektionen" / f"{lesson_id}.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")


def mini_game(root: Path) -> None:
    (root / "spiel.yaml").write_text(
        "punkte:\n  lektion: {einsteiger: 30}\n"
        "level:\n  - { ab: 0, titel: Start }\n  - { ab: 50, titel: Weiter }\n"
        'erfolge:\n  - { id: erste, symbol: "🎬", titel: Erste, text: Erste Lektion, zaehler: lektionen, min: 1 }\n'
        '  - { id: probe_gemacht, symbol: "🧩", titel: Probe, text: Probe, zaehler: mission_probe, min: 1 }\n',
        encoding="utf-8",
    )
    (root / "missionen.yaml").write_text(
        '- id: probe\n  stufe: einsteiger\n  titel: "Probe"\n  aufgabe: "Öffnen Sie {assistent}."\n'
        '  ergebnis: "Wie war es?"\n  xp: 20\n  tags: [probe]\n',
        encoding="utf-8",
    )


class FakeClient:
    """Liefert ein festes Dialog-Skript und 1 s Stille als Audio."""

    def __init__(self, turns: list[dict]):
        self.script_calls = 0
        self.tts_calls = 0
        self.models = SimpleNamespace(generate_content=self._generate)
        self.interactions = SimpleNamespace(create=self._tts)
        self._payload = json.dumps({"turns": turns})

    def _generate(self, model, contents, config):
        self.script_calls += 1
        return SimpleNamespace(text=self._payload)

    def _tts(self, **kwargs):
        self.tts_calls += 1
        return {"output_audio": {"data": base64.b64encode(b"\x00\x00" * audio.SAMPLE_RATE).decode()}}


DIALOG = [{"speaker": s, "text": f"Satz {i}."} for i, s in enumerate(["Anna", "Thomas"] * 3)]


class CourseTests(unittest.TestCase):
    def test_real_course_is_valid_and_complete(self):
        curriculum = load_curriculum(ROOT / "kurs")
        self.assertGreaterEqual(len(curriculum.entries), 10)
        self.assertEqual(unplanned(ROOT / "kurs", curriculum), [])
        self.assertTrue(curriculum.glossary)
        used = {e.lesson.interesse for e in curriculum.entries} - {None}
        self.assertEqual(used, set(curriculum.course.interessen), "jedes Interesse braucht mindestens eine Lektion")
        for entry in curriculum.entries:
            self.assertTrue(entry.lesson.quiz, f"{entry.id}: Quiz fehlt")
        stages = set(curriculum.course.stufen)
        self.assertEqual({e.stufe for e in curriculum.entries}, stages, "jede Stufe braucht Lektionen")
        self.assertIsNotNone(curriculum.game)
        self.assertEqual({m.stufe for m in curriculum.missions}, stages, "jede Stufe braucht Missionen")

    def test_stages_must_exist_and_modules_must_be_sorted(self):
        stages = ('stufen:\n  leicht: {titel: "Leicht"}\n  schwer: {titel: "Schwer"}\n'
                  'interessen:\n  garten: "Garten"\n')
        cases = {
            "unknown": 'module:\n  - titel: "Teil"\n    stufe: mittel\n    lektionen: [eins, zwei]\n',
            "unsorted": 'module:\n  - titel: "A"\n    stufe: schwer\n    lektionen: [eins]\n'
                        '  - titel: "B"\n    stufe: leicht\n    lektionen: [zwei]\n',
        }
        for name, modules in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                mini_course(root)
                (root / "kurs.yaml").write_text('titel: "Test"\n' + stages + modules, encoding="utf-8")
                with self.assertRaises(ConfigError):
                    load_curriculum(root)

    def test_game_rules_are_checked_against_course(self):
        cases = {
            "unbekannter Zähler": ("zaehler: lektionen,", "zaehler: gibt_es_nicht,"),
            "unbekannte Mission": ("zaehler: lektionen,", "zaehler: mission_unbekannt,"),
            "unbekannte Stufe": ("zaehler: lektionen,", "zaehler: lektionen_mittel,"),
            "Level ohne Start 0": ("ab: 0,", "ab: 10,"),
        }
        for name, (old, new) in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                mini_course(root)
                mini_game(root)
                path = root / "spiel.yaml"
                path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
                with self.assertRaises(ConfigError):
                    load_curriculum(root)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mini_course(root)
            mini_game(root)
            curriculum = load_curriculum(root)
            self.assertEqual([m.id for m in curriculum.missions], ["probe"])

    def test_fill_drops_optional_sections_with_empty_fields(self):
        template = "[[Ich bin {alter} Jahre alt. ]]Öffne {assistent}.[[ Beruf: {beruf}.]]"
        self.assertEqual(fill(template, {"assistent": "Gemini", "alter": "70"}), "Ich bin 70 Jahre alt. Öffne Gemini.")
        self.assertEqual(fill(template, {"assistent": "Claude", "alter": " ", "beruf": "Lehrer"}),
                         "Öffne Claude. Beruf: Lehrer.")

    def test_placeholder_rules_are_enforced(self):
        cases = [
            ('  frage: "[[Ich bin {alter} Jahre alt. ]]Was ist das?"', '  frage: "Ich bin {alter} Jahre alt."'),
            ('  frage: "[[Ich bin {alter} Jahre alt. ]]Was ist das?"', '  frage: "[[Name: {name}]]"'),
            ('  frage: "[[Ich bin {alter} Jahre alt. ]]Was ist das?"', '  frage: "[[Ich bin {alter} Jahre alt."'),
            ('text: "Ein', 'text: "Mit {assistent} ein'),
            ("anleitung: foto", "anleitung: video"),
        ]
        for old, new in cases:
            with self.subTest(new=new), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                mini_course(root)
                write_lesson_field(root, "eins", old, new)
                with self.assertRaises(ConfigError):
                    load_curriculum(root)

    def test_unknown_interest_and_incomplete_assistant_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mini_course(root)
            write_lesson_field(root, "zwei", "interesse: garten", "interesse: kochen")
            with self.assertRaisesRegex(ConfigError, "kochen"):
                load_curriculum(root)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mini_course(root)
            path = root / "assistenten.yaml"
            path.write_text(path.read_text(encoding="utf-8").replace('foto: ["Beta-Schritt"]', "{}"), encoding="utf-8")
            with self.assertRaisesRegex(ConfigError, "beta"):
                load_curriculum(root)

    def test_quiz_answer_out_of_range_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mini_course(root)
            path = root / "lektionen" / "eins.yaml"
            path.write_text(path.read_text(encoding="utf-8").replace("richtig: 2", "richtig: 3"), encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_curriculum(root)

    def test_missing_lesson_file_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mini_course(root)
            (root / "lektionen" / "zwei.yaml").unlink()
            with self.assertRaisesRegex(ConfigError, "zwei"):
                load_curriculum(root)

    def test_render_text_escapes_html_and_supports_mini_markdown(self):
        html = str(render_text("## Kopf\nText mit <script>x</script> und **fett**.\n\n- eins\n- zwei"))
        self.assertIn("<h2>Kopf</h2>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("<strong>fett</strong>", html)
        self.assertIn("<ul><li>eins</li><li>zwei</li></ul>", html)
        self.assertNotIn("<script>", html)

    def test_plain_text_strips_markup(self):
        self.assertEqual(plain_text("## Kopf\n- **a**"), "Kopf.\na")


class AudioTests(unittest.TestCase):
    def test_script_instruction_uses_stage_audience(self):
        curriculum = load_curriculum(ROOT / "kurs")
        cfg = config()
        basic = audio.build_script_instruction(cfg, 400, 800, curriculum.by_id("was-ist-ki").level)
        expert = audio.build_script_instruction(cfg, 400, 800, curriculum.by_id("skills-bauen").level)
        self.assertIn("Englisch vermeiden", basic)
        self.assertNotIn("Englisch vermeiden", expert)
        self.assertIn("Skills und Agenten", expert)

    def test_script_prompt_is_neutral(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mini_course(root)
            prompt = audio.build_script_prompt(load_curriculum(root).by_id("eins"), "Ihre KI-App")
        self.assertIn("Öffnen Sie Ihre KI-App.", prompt)
        self.assertIn('"frage": "Was ist das?"', prompt)
        self.assertNotIn("Jahre alt", prompt)

    def test_parse_script_maps_speakers_and_rejects_bad_dialogs(self):
        hosts = ["Anna", "Thomas"]
        payload = json.dumps({"turns": [*DIALOG, {"speaker": "Fremd", "text": "x"}]})
        turns = audio.parse_script(payload, hosts, 500)
        self.assertEqual(len(turns), 6)
        with self.assertRaises(InvalidResponse):
            audio.parse_script(json.dumps({"turns": DIALOG[:2]}), hosts, 500)
        with self.assertRaises(InvalidResponse):
            audio.parse_script(payload, hosts, 5)

    def test_produce_writes_script_and_mp3_and_regenerates_only_when_needed(self):
        cfg = config()
        with tempfile.TemporaryDirectory() as tmp:
            kurs, mp3s = Path(tmp) / "kurs", Path(tmp) / "audio"
            mini_course(kurs)
            curriculum = load_curriculum(kurs)
            entry = curriculum.by_id("eins")
            client = FakeClient(DIALOG)

            first = audio.produce(entry, cfg, kurs, mp3s, client=client, sleep=lambda s: None)
            self.assertTrue(first.is_file())
            self.assertEqual(client.script_calls, 1)
            self.assertEqual([e.id for e in audio.pending(curriculum, kurs, mp3s)], ["zwei"])

            # Manuelle Korrektur im Skript: neu vertonen, aber kein neues Skript; alte MP3 wird entfernt.
            path = audio.script_path(kurs, "eins")
            data = json.loads(path.read_text(encoding="utf-8"))
            data["dialog"][0]["text"] = "Korrigiert."
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertIn("eins", [e.id for e in audio.pending(curriculum, kurs, mp3s)])
            second = audio.produce(entry, cfg, kurs, mp3s, client=client, sleep=lambda s: None)
            self.assertEqual(client.script_calls, 1)
            self.assertNotEqual(first.name, second.name)
            self.assertEqual(sorted(p.name for p in mp3s.iterdir()), [second.name])

            # Geänderter Lektionstext: Skript ist veraltet und wird neu geschrieben.
            shutil.rmtree(kurs)
            mini_course(kurs, text="Ganz neuer Text.")
            changed = load_curriculum(kurs).by_id("eins")
            self.assertIsNone(audio.current_script(changed, kurs))


class NewsTests(unittest.TestCase):
    def test_parse_picks_filters_ids_lessons_and_limit(self):
        rows = [
            {"id": "a1", "ueberschrift": "Eins", "was_passiert": "x", "was_bedeutet_das": "y", "lektion": "betrug-erkennen"},
            {"id": "zz", "ueberschrift": "Fremd", "was_passiert": "x", "was_bedeutet_das": "y", "lektion": "keine"},
            {"id": "a2", "ueberschrift": "Zwei", "was_passiert": "x", "was_bedeutet_das": "y", "lektion": "erfunden"},
            {"id": "a3", "ueberschrift": "Drei", "was_passiert": "x", "was_bedeutet_das": "y", "lektion": "keine"},
        ]
        picks = parse_picks(json.dumps({"items": rows}), {"a1", "a2", "a3"}, {"betrug-erkennen"}, 2)
        self.assertEqual(list(picks), ["a1", "a2"])
        self.assertEqual(picks["a1"].lesson, "betrug-erkennen")
        self.assertEqual(picks["a2"].lesson, "")
        with self.assertRaises(InvalidResponse):
            parse_picks(json.dumps({"items": []}), {"a1"}, set(), 3)

    def test_merge_takes_title_and_link_from_feed(self):
        article = Article("k", "Originaltitel", "https://example.org/a", "Quelle", NOW, "snip")
        item = merge(article, Pick("KI-Überschrift", "Was", "Bedeutung", ""))
        self.assertEqual((item.title, item.url, item.source), ("Originaltitel", "https://example.org/a", "Quelle"))

    def test_add_week_replaces_same_week_and_keeps_newest(self):
        weeks = [{"woche": f"2026-W{w:02d}", "meldungen": []} for w in (45, 46, 47)]
        result = add_week(weeks, "2026-W47", NOW, "m", [], keep=2)
        self.assertEqual([w["woche"] for w in result], ["2026-W47", "2026-W46"])
        self.assertEqual(result[0]["modell"], "m")


class RenderTests(unittest.TestCase):
    def test_render_site_writes_pages_audio_and_drops_unsafe_links(self):
        cfg = config()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kurs, mp3s, out = base / "kurs", base / "audio", base / "dist"
            mini_course(kurs)
            curriculum = load_curriculum(kurs)
            audio.produce(curriculum.by_id("eins"), cfg, kurs, mp3s, client=FakeClient(DIALOG), sleep=lambda s: None)
            good = NewsItem("T", "https://example.org/x", "Q", "2026-12-05T10:00:00Z", "Gute Meldung", "W", "B", "eins")
            bad = NewsItem("T", "javascript:alert(1)", "Q", "2026-12-05T10:00:00Z", "Böse Meldung", "W", "B", "")
            weeks = add_week([], "2026-W49", NOW, "m", [good, bad], keep=5)

            render_site(cfg, curriculum, weeks, generated_at=NOW, out_dir=out, template_dir=ROOT / "templates",
                        static_dir=ROOT / "static", kurs_dir=kurs, audio_dir=mp3s)

            names = {p.name for p in out.iterdir()}
            self.assertTrue({"index.html", "eins.html", "zwei.html", "nachrichten.html", "glossar.html",
                             "hilfe.html", "profil.html", "version.json", "manifest.webmanifest", "audio"} <= names)
            self.assertEqual(len(list((out / "audio").iterdir())), 1)
            lesson = (out / "eins.html").read_text(encoding="utf-8")
            self.assertIn('src="audio/eins-', lesson)
            self.assertIn('href="zwei.html"', lesson)
            # Ohne Profil: Standard-Assistent sichtbar, andere versteckt; Vorlage für app.js bleibt erhalten.
            self.assertIn('<div data-assistent="alpha">', lesson)
            self.assertIn('<div data-assistent="beta" hidden>', lesson)
            self.assertIn('data-vorlage="Öffnen Sie {assistent}.">Öffnen Sie Alpha.</li>', lesson)
            self.assertIn(">Was ist das?</blockquote>", lesson)
            self.assertIn('"interesse": "garten"', (out / "index.html").read_text(encoding="utf-8"))
            self.assertNotIn("<audio", (out / "zwei.html").read_text(encoding="utf-8"))
            news = (out / "nachrichten.html").read_text(encoding="utf-8")
            self.assertIn("Gute Meldung", news)
            self.assertNotIn("Böse Meldung", news)
            self.assertIn("Woche ab 30. November 2026", news)
            self.assertIn('href="eins.html"', news)

    def test_quiz_answers_are_spread_over_positions_and_stay_correct(self):
        from kompass.render import _spread_answers

        curriculum = load_curriculum(ROOT / "kurs")
        positions = set()
        for entry in curriculum.entries:
            for original, spread in zip(entry.lesson.quiz, _spread_answers(entry)):
                self.assertEqual(spread["antworten"][spread["richtig"]], original.antworten[original.richtig - 1])
                self.assertEqual(sorted(spread["antworten"]), sorted(original.antworten))
                if len(original.antworten) == 3:
                    positions.add(spread["richtig"])
        self.assertEqual(positions, {0, 1, 2})

    def test_render_site_with_game_writes_achievements_and_workshop(self):
        cfg = config()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kurs, mp3s, out = base / "kurs", base / "audio", base / "dist"
            mini_course(kurs)
            mini_game(kurs)
            mp3s.mkdir()
            curriculum = load_curriculum(kurs)
            render_site(cfg, curriculum, [], generated_at=NOW, out_dir=out, template_dir=ROOT / "templates",
                        static_dir=ROOT / "static", kurs_dir=kurs, audio_dir=mp3s)
            self.assertIn('data-erfolg="erste"', (out / "erfolge.html").read_text(encoding="utf-8"))
            workshop = (out / "werkstatt.html").read_text(encoding="utf-8")
            self.assertIn('data-mission="probe"', workshop)
            self.assertIn('data-vorlage="Öffnen Sie {assistent}.">Öffnen Sie Alpha.</p>', workshop)
            self.assertIn('data-lektion-id="eins"', (out / "eins.html").read_text(encoding="utf-8"))
            self.assertIn('"spiel": {', (out / "index.html").read_text(encoding="utf-8"))

    def test_render_site_without_game_has_no_game_pages(self):
        cfg = config()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kurs, mp3s, out = base / "kurs", base / "audio", base / "dist"
            mini_course(kurs)
            mp3s.mkdir()
            render_site(cfg, load_curriculum(kurs), [], generated_at=NOW, out_dir=out, template_dir=ROOT / "templates",
                        static_dir=ROOT / "static", kurs_dir=kurs, audio_dir=mp3s)
            self.assertFalse((out / "erfolge.html").exists())
            self.assertNotIn("erfolge.html", (out / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
