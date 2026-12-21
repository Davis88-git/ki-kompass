"""Statische Seiten erzeugen: index, je Lektion eine Seite, nachrichten, glossar, hilfe (+ Manifest, version.json)."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

from .audio import published_audio
from .config import Config
from .kurs import Curriculum, Entry, fill, render_text

MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember")
_WEEK = re.compile(r"^(\d{4})-W(\d{2})$")


def csp_hash(value: str) -> Markup:
    digest = base64.b64encode(hashlib.sha256(str(value).encode("utf-8")).digest()).decode("ascii")
    return Markup(f"'sha256-{digest}'")


def version_for(generated_at: datetime) -> str:
    return generated_at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def long_date(day: date) -> str:
    return f"{day.day}. {MONTHS[day.month - 1]} {day.year}"


def week_label(key: str) -> str:
    match = _WEEK.match(key)
    if not match:
        return key
    monday = date.fromisocalendar(int(match.group(1)), int(match.group(2)), 1)
    return f"Woche ab {long_date(monday)}"


def _minutes(seconds: float) -> int:
    return max(1, round(seconds / 60))


def _spread_answers(entry: Entry) -> list[dict]:
    """Richtige Antwort reihum auf alle Positionen verteilen (reproduzierbar, sonst steht sie meist in der Mitte)."""
    result = []
    for index, q in enumerate(entry.lesson.quiz):
        right = q.antworten[q.richtig - 1]
        others = [a for i, a in enumerate(q.antworten) if i != q.richtig - 1]
        target = (entry.number + index) % len(q.antworten)
        answers = others[:target] + [right] + others[target:]
        result.append({"frage": q.frage, "antworten": answers, "richtig": target, "erklaerung": q.erklaerung})
    return result


def _lesson_view(entry: Entry, curriculum: Curriculum, cfg: Config, kurs_dir: Path, audio_dir: Path) -> dict:
    lesson = entry.lesson
    index = entry.number - 1
    entries = curriculum.entries
    audio = None
    found = published_audio(entry, kurs_dir, audio_dir)
    if found:
        script, mp3 = found
        seconds = mp3.stat().st_size * 8 / (cfg.audio.bitrate_kbps * 1000)
        audio = {
            "src": f"audio/{mp3.name}",
            "minutes": _minutes(seconds),
            "turns": [{"speaker": t.speaker, "text": t.text} for t in script.turns],
        }
    def neighbour(other: Entry | None) -> dict | None:
        return {"id": other.id, "titel": other.lesson.titel} if other else None

    assistants = curriculum.assistants
    defaults = {"assistent": assistants.assistenten[assistants.standard].name}

    def personal(template: str) -> dict:
        # "text" ist die Fassung ohne Profil; app.js füllt "vorlage" mit dem Profil neu.
        return {"vorlage": template, "text": fill(template, defaults)}

    uebung = None
    if lesson.uebung:
        uebung = {
            "titel": personal(lesson.uebung.titel),
            "schritte": [personal(s) for s in lesson.uebung.schritte],
            "frage": personal(lesson.uebung.frage) if lesson.uebung.frage else None,
        }
    anleitung = None
    if lesson.anleitung:
        anleitung = {
            "titel": assistants.anleitungen[lesson.anleitung],
            "varianten": [
                {"key": key, "name": a.name, "hinweis": a.hinweis, "schritte": a.anleitungen[lesson.anleitung],
                 "standard": key == assistants.standard}
                for key, a in assistants.assistenten.items()
            ],
        }

    return {
        "id": entry.id,
        "number": entry.number,
        "module_index": entry.module_index,
        "module": entry.module.titel,
        "symbol": entry.module.symbol,
        "stufe": entry.stufe,
        "interesse": lesson.interesse or "",
        "interesse_label": curriculum.course.interessen.get(lesson.interesse or "", ""),
        "titel": lesson.titel,
        "kurz": lesson.kurz,
        "dauer": lesson.dauer,
        "text": render_text(lesson.text),
        "merksatz": lesson.merksatz,
        "anleitung": anleitung,
        "uebung": uebung,
        "quiz": _spread_answers(entry),
        "audio": audio,
        "prev": neighbour(entries[index - 1] if index > 0 else None),
        "next": neighbour(entries[index + 1] if index + 1 < len(entries) else None),
    }


def _news_view(weeks: list[dict], curriculum: Curriculum, tz: ZoneInfo) -> list[dict]:
    titles = {e.id: e.lesson.titel for e in curriculum.entries}
    result = []
    for week in weeks:
        items = []
        for item in week.get("meldungen", []):
            url = str(item.get("url", ""))
            if urlsplit(url).scheme not in ("http", "https"):
                continue
            try:
                published = datetime.fromisoformat(str(item.get("published", "")).replace("Z", "+00:00"))
                when = long_date(published.astimezone(tz).date())
            except ValueError:
                when = ""
            lesson = str(item.get("lesson", ""))
            items.append({
                "headline": item.get("headline", ""),
                "what": item.get("what", ""),
                "meaning": item.get("meaning", ""),
                "title": item.get("title", ""),
                "url": url,
                "source": item.get("source", ""),
                "when": when,
                "lesson": {"id": lesson, "titel": titles[lesson]} if lesson in titles else None,
            })
        if items:
            result.append({"label": week_label(str(week.get("woche", ""))), "entries": items, "model": week.get("modell", "")})
    return result


def _manifest(cfg: Config) -> dict:
    return {
        "id": "./",
        "name": cfg.site.title,
        "short_name": cfg.site.short_name,
        "description": cfg.site.description,
        "lang": "de",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": "#fbf8f3",
        "theme_color": "#fbf8f3",
        "icons": [
            {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
            {"src": "icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"},
        ],
    }


def _mission_views(curriculum: Curriculum) -> list[dict]:
    assistants = curriculum.assistants
    defaults = {"assistent": assistants.assistenten[assistants.standard].name}

    def personal(template: str) -> dict:
        return {"vorlage": template, "text": fill(template, defaults)}

    return [
        {
            "id": m.id,
            "titel": m.titel,
            "stufe": m.stufe,
            "symbol": m.symbol,
            "aufgabe": personal(m.aufgabe),
            "schritte": [personal(s) for s in m.schritte],
            "prompt": personal(m.prompt) if m.prompt else None,
            "ergebnis": m.ergebnis,
            "xp": m.xp,
            "prompts": m.prompts,
            "tags": m.tags,
        }
        for m in curriculum.missions
    ]


def _game_data(curriculum: Curriculum, missions: list[dict]) -> dict | None:
    """Regeln für app.js (Punkte, Level, Erfolge-Bedingungen, Missionswerte)."""
    game = curriculum.game
    if not game:
        return None
    return {
        "punkte": game.punkte.model_dump(),
        "level": [{"ab": lv.ab, "titel": lv.titel, "symbol": lv.symbol} for lv in game.level],
        "erfolge": [
            {"id": e.id, "titel": e.titel, "symbol": e.symbol, "zaehler": e.zaehler, "min": e.min,
             "punkte": e.punkte, "geheim": e.geheim}
            for e in game.erfolge
        ],
        "missionen": [{"id": m["id"], "xp": m["xp"], "prompts": m["prompts"], "tags": m["tags"]} for m in missions],
    }


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def render_site(
    cfg: Config,
    curriculum: Curriculum,
    news_weeks: list[dict],
    *,
    generated_at: datetime,
    out_dir: Path,
    template_dir: Path,
    static_dir: Path,
    kurs_dir: Path,
    audio_dir: Path,
) -> str:
    """Schreibt alle Seiten nach out_dir. Rückgabe: Version."""
    tz = ZoneInfo(cfg.site.timezone)
    version = version_for(generated_at)
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["csp_hash"] = csp_hash
    lessons = [_lesson_view(e, curriculum, cfg, kurs_dir, audio_dir) for e in curriculum.entries]
    modules = [
        {
            "index": i,
            "titel": m.titel,
            "symbol": m.symbol,
            "stufe": m.stufe,
            "lessons": [v for v in lessons if v["module_index"] == i],
        }
        for i, m in enumerate(curriculum.course.module, start=1)
    ]
    stufen = [
        {
            "key": key,
            "titel": level.titel,
            "symbol": level.symbol,
            "beschreibung": level.beschreibung,
            "modules": [m for m in modules if m["stufe"] == key],
            "total": sum(len(m["lessons"]) for m in modules if m["stufe"] == key),
        }
        for key, level in curriculum.course.stufen.items()
    ]
    stufen = [s for s in stufen if s["modules"]]
    missions = _mission_views(curriculum)
    news = _news_view(news_weeks, curriculum, tz)
    assistants = curriculum.assistants
    # Für app.js (Profil, Interessen, Reihenfolge, Spiel); als JSON-Datenblock eingebettet, wird nicht ausgeführt.
    kursdaten = {
        "lektionen": [
            {"id": v["id"], "titel": v["titel"], "interesse": v["interesse"], "stufe": v["stufe"], "modul": v["module_index"]}
            for v in lessons
        ],
        "stufen": [{"key": s["key"], "titel": s["titel"], "symbol": s["symbol"]} for s in stufen],
        "interessen": curriculum.course.interessen,
        "assistenten": {k: a.name for k, a in assistants.assistenten.items()},
        "standard": assistants.standard,
        "spiel": _game_data(curriculum, missions),
    }
    common = {
        "site": cfg.site,
        "course": curriculum.course,
        "version": version,
        "total": len(lessons),
        "order": [v["id"] for v in lessons],
        "kursdaten": kursdaten,
        "spiel": curriculum.game,
        "assistenten": [{"key": k, "name": a.auswahl or a.name, "anbieter": a.anbieter} for k, a in assistants.assistenten.items()],
        "stamp": f"Stand {long_date(generated_at.astimezone(tz).date())}",
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.html"):
        old.unlink()
    pages = {
        "index.html": env.get_template("index.html.j2").render(
            **common, page="index", modules=modules, stufen=stufen, latest=news[0] if news else None
        ),
        "nachrichten.html": env.get_template("nachrichten.html.j2").render(**common, page="nachrichten", weeks=news),
        "glossar.html": env.get_template("glossar.html.j2").render(
            **common, page="glossar", terms=[{"begriff": t.begriff, "erklaerung": t.erklaerung} for t in curriculum.glossary]
        ),
        "hilfe.html": env.get_template("hilfe.html.j2").render(**common, page="hilfe"),
        "profil.html": env.get_template("profil.html.j2").render(**common, page="profil"),
    }
    if curriculum.game:
        pages["erfolge.html"] = env.get_template("erfolge.html.j2").render(
            **common, page="erfolge", level=curriculum.game.level, achievements=curriculum.game.erfolge
        )
        pages["werkstatt.html"] = env.get_template("werkstatt.html.j2").render(
            **common, page="werkstatt", stufen=stufen, missions=missions
        )
    lesson_template = env.get_template("lektion.html.j2")
    for view in lessons:
        pages[f"{view['id']}.html"] = lesson_template.render(**common, page="lektion", l=view)
    for name, html in pages.items():
        _write(out_dir / name, html)

    _write(out_dir / "version.json", json.dumps({"version": version, "lessons": len(lessons)}) + "\n")
    _write(out_dir / "manifest.webmanifest", json.dumps(_manifest(cfg), ensure_ascii=False, indent=2) + "\n")
    target_audio = out_dir / "audio"
    if target_audio.exists():
        shutil.rmtree(target_audio)
    for view in lessons:
        if view["audio"]:
            target_audio.mkdir(exist_ok=True)
            shutil.copy2(audio_dir / Path(view["audio"]["src"]).name, target_audio)
    for asset in sorted(static_dir.iterdir()):
        if asset.is_file():
            shutil.copy2(asset, out_dir / asset.name)
    return version
