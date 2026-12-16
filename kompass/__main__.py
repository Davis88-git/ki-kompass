"""CLI: python -m kompass [build|news|audio] [Optionen]

  build   Seite aus kurs/, audio/ und data/news.json erzeugen (kein API-Aufruf)
  news    KI-Nachrichten der Woche abrufen und einfach erklären lassen (1 Gemini-Request)
  audio   fehlende/veraltete Hörfassungen der Lektionen erzeugen (Gemini + Gemini-TTS)
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from .audio import pending, produce
from .config import ConfigError, load_config
from .feeds import fetch_all, select_candidates
from .kurs import load_curriculum, unplanned
from .llm import LLMError, make_client
from .news import add_week, load_archive, mock_pick, pick_news, save_archive, week_key
from .render import render_site
from .seen import SeenStore

ROOT = Path(__file__).resolve().parent.parent
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_FEEDS_FAILED = 2
EXIT_LLM_FAILED = 3

log = logging.getLogger("kompass")


def load_dotenv(path: Path) -> None:
    """Minimaler .env-Loader für lokale Läufe; bereits gesetzte Variablen haben Vorrang."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.removeprefix("export ").strip()
        value = value.strip().strip("\"'")
        if key and value:
            os.environ.setdefault(key, value)


def annotate(level: str, message: str) -> None:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::{level}::{escaped}", flush=True)


def write_step_summary(lines: list[str]) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m kompass", description="KI-Kompass: Lernkurs als statische Seite.")
    parser.add_argument("command", nargs="?", default="build", choices=("build", "news", "audio"))
    parser.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    parser.add_argument("--kurs", type=Path, default=ROOT / "kurs")
    parser.add_argument("--audio-dir", type=Path, default=ROOT / "audio")
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--dry-run", action="store_true", help="ohne Gemini; schreibt nichts nach data/, kurs/ oder audio/")
    parser.add_argument("--force", action="store_true", help="news: Woche neu erzeugen, auch wenn schon vorhanden")
    parser.add_argument("--max", type=int, default=None, help="audio: höchstens so viele Lektionen (Standard: config)")
    parser.add_argument("--only", nargs="*", default=[], help="audio: nur diese Lektions-IDs")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def cmd_build(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    curriculum = load_curriculum(args.kurs)
    drafts = unplanned(args.kurs, curriculum)
    if drafts:
        log.info("Entwürfe (in keinem Modul eingeplant, nicht veröffentlicht): %s", ", ".join(drafts))
    weeks = load_archive(args.data / "news.json")
    version = render_site(
        cfg, curriculum, weeks,
        generated_at=datetime.now(timezone.utc),
        out_dir=args.out, template_dir=ROOT / "templates", static_dir=ROOT / "static",
        kurs_dir=args.kurs, audio_dir=args.audio_dir,
    )
    missing = pending(curriculum, args.kurs, args.audio_dir)
    log.info(
        "Seite erzeugt: %s (Version %s, %d Lektionen, %d mit Hörfassung, %d Nachrichten-Wochen)",
        args.out, version, len(curriculum.entries), len(curriculum.entries) - len(missing), len(weeks),
    )
    write_step_summary([
        f"### {cfg.site.title} – Version {version}",
        "",
        f"- Lektionen: {len(curriculum.entries)}, davon mit Hörfassung: {len(curriculum.entries) - len(missing)}",
        f"- Nachrichten-Wochen: {len(weeks)}",
    ])
    return EXIT_OK


def cmd_news(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    if not cfg.news.enabled:
        log.info("news.enabled = false – nichts zu tun")
        return EXIT_OK
    curriculum = load_curriculum(args.kurs)
    now = datetime.now(timezone.utc)
    week = week_key(now, cfg.site.timezone)
    archive_path = args.data / "news.json"
    weeks = load_archive(archive_path)
    if any(w["woche"] == week for w in weeks) and not args.force:
        log.info("Nachrichten für %s sind schon vorhanden (--force zum Ersetzen)", week)
        return EXIT_OK

    seen = SeenStore.load(args.data / "seen.json")
    pruned = seen.prune(now, cfg.news.seen_retention_days)
    results = fetch_all(cfg.news, now)
    for result in results:
        if result.ok:
            log.info("Feed ok: %s – %d Artikel im Zeitfenster", result.name, len(result.articles))
        else:
            log.warning("Feed fehlgeschlagen: %s – %s", result.name, result.error)
            annotate("warning", f"Feed fehlgeschlagen: {result.name} – {result.error}")
    if not any(r.ok for r in results):
        annotate("error", "Alle Nachrichten-Feeds fehlgeschlagen")
        log.error("Alle %d Feeds fehlgeschlagen – keine Nachrichten diese Woche", len(results))
        return EXIT_FEEDS_FAILED
    candidates = select_candidates(results, seen.keys(), cfg.news)
    log.info("%d neue Kandidaten", len(candidates))
    if not candidates:
        return EXIT_OK

    if args.dry_run:
        items, model = mock_pick(candidates, cfg), "Dry-Run"
    else:
        items, model = pick_news(candidates, cfg, curriculum, client=make_client(cfg))
    for item in items:
        log.info("Ausgewählt: [%s] %s → Lektion %s", item.source, item.headline, item.lesson or "–")
    if args.dry_run:
        log.info("Dry-Run: data/ bleibt unverändert")
        return EXIT_OK
    save_archive(archive_path, add_week(weeks, week, now, model, items, cfg.news.keep_weeks))
    added = seen.add((c.key for c in candidates), now)
    seen.save()
    log.info("news.json: %s gespeichert; seen.json +%d / −%d", week, added, pruned)
    write_step_summary([f"### Nachrichten {week} ({model})", ""] + [f"- {i.headline} ({i.source})" for i in items])
    return EXIT_OK


def cmd_audio(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    if not cfg.audio.enabled:
        log.info("audio.enabled = false – nichts zu tun")
        return EXIT_OK
    curriculum = load_curriculum(args.kurs)
    unknown = sorted(set(args.only) - {e.id for e in curriculum.entries})
    if unknown:
        raise ConfigError(f"--only: unbekannte Lektionen {unknown}")
    todo = pending(curriculum, args.kurs, args.audio_dir, args.only)
    limit = args.max or cfg.audio.max_lessons_per_run
    log.info("%d Lektion(en) ohne aktuelle Hörfassung, bis zu %d in diesem Lauf", len(todo), limit)
    if not todo:
        return EXIT_OK
    if args.dry_run:
        for entry in todo[:limit]:
            log.info("Würde vertonen: %s – %s", entry.id, entry.lesson.titel)
        return EXIT_OK
    client = make_client(cfg)
    done: list[str] = []
    for entry in todo[:limit]:
        try:
            produce(entry, cfg, args.kurs, args.audio_dir, client=client, neutral_assistant=curriculum.assistants.neutral)
            done.append(entry.id)
        except Exception as exc:
            # Meist Tageslimit des Free Tiers: abbrechen, der nächste Lauf macht weiter.
            log.warning("Hörfassung %s fehlgeschlagen: %s", entry.id, exc, exc_info=not isinstance(exc, LLMError))
            annotate("warning", f"Hörfassung {entry.id} fehlgeschlagen: {exc}"[:500])
            break
    log.info("Hörfassungen erzeugt: %d, noch offen: %d", len(done), len(todo) - len(done))
    write_step_summary(["### Hörfassungen", "", f"- erzeugt: {', '.join(done) or '–'}", f"- noch offen: {len(todo) - len(done)}"])
    return EXIT_OK if done else EXIT_LLM_FAILED


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)-7s %(message)s")
    for noisy in ("httpx", "httpx2", "httpcore", "httpcore2", "google_genai", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    load_dotenv(ROOT / ".env")
    try:
        return {"build": cmd_build, "news": cmd_news, "audio": cmd_audio}[args.command](args)
    except ConfigError as exc:
        log.error("Konfigurationsfehler: %s", exc)
        annotate("error", f"Konfigurationsfehler: {exc}")
        return EXIT_ERROR
    except LLMError as exc:
        log.error("Gemini fehlgeschlagen: %s", exc)
        annotate("error", f"Gemini fehlgeschlagen: {exc}")
        return EXIT_LLM_FAILED
    except Exception:
        log.exception("Unerwarteter Fehler")
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
