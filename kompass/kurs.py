"""Kursinhalte laden und prüfen: kurs/kurs.yaml (Module, Reihenfolge), kurs/lektionen/*.yaml, kurs/glossar.yaml."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from markupsafe import Markup, escape
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .config import ConfigError, load_yaml

LESSON_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_SPACE = re.compile(r"\s+")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Question(_Strict):
    frage: str = Field(min_length=1)
    antworten: list[str] = Field(min_length=2, max_length=5)
    richtig: int = Field(ge=1, description="Nummer der richtigen Antwort, ab 1 gezählt")
    erklaerung: str = Field(min_length=1)

    @model_validator(mode="after")
    def _answer_exists(self) -> Question:
        if self.richtig > len(self.antworten):
            raise ValueError(f"richtig={self.richtig}, aber nur {len(self.antworten)} Antworten")
        return self


class Exercise(_Strict):
    titel: str = "Probieren Sie es aus"
    schritte: list[str] = Field(min_length=1)
    frage: str = ""


class Lesson(_Strict):
    titel: str = Field(min_length=1, max_length=80)
    kurz: str = Field(min_length=1, max_length=160)
    dauer: int = Field(ge=1, le=30, description="Minuten")
    text: str = Field(min_length=1)
    merksatz: str = Field(min_length=1)
    uebung: Exercise | None = None
    quiz: list[Question] = Field(default_factory=list, max_length=5)


class Module(_Strict):
    titel: str = Field(min_length=1)
    symbol: str = ""
    lektionen: list[str] = Field(min_length=1)


class Term(_Strict):
    begriff: str = Field(min_length=1)
    erklaerung: str = Field(min_length=1)


class Course(_Strict):
    titel: str = Field(min_length=1)
    untertitel: str = ""
    module: list[Module] = Field(min_length=1)

    @field_validator("module")
    @classmethod
    def _unique_ids(cls, value: list[Module]) -> list[Module]:
        ids = [i for m in value for i in m.lektionen]
        bad = [i for i in ids if not LESSON_ID.match(i)]
        if bad:
            raise ValueError(f"ungültige Lektions-IDs (nur a-z, 0-9, -): {bad}")
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"Lektionen mehrfach eingeplant: {dupes}")
        return value


@dataclass(frozen=True)
class Entry:
    """Eine Lektion mit ihrer Position im Kurs."""

    id: str
    lesson: Lesson
    module_index: int
    module: Module
    number: int
    content_hash: str


@dataclass(frozen=True)
class Curriculum:
    course: Course
    entries: list[Entry]
    glossary: list[Term]

    def by_id(self, lesson_id: str) -> Entry:
        for entry in self.entries:
            if entry.id == lesson_id:
                return entry
        raise KeyError(lesson_id)


def content_hash(lesson: Lesson) -> str:
    """Ändert sich, sobald sich Inhalte ändern, die in die Hörfassung einfließen."""
    relevant = lesson.model_dump(include={"titel", "text", "merksatz", "uebung"})
    raw = json.dumps(relevant, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:10]


def _validated(model: type[BaseModel], path: Path) -> BaseModel:
    raw = load_yaml(path)
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"{path}: {exc}") from exc


def load_curriculum(root: Path) -> Curriculum:
    course = _validated(Course, root / "kurs.yaml")
    assert isinstance(course, Course)
    entries: list[Entry] = []
    for module_index, module in enumerate(course.module, start=1):
        for lesson_id in module.lektionen:
            path = root / "lektionen" / f"{lesson_id}.yaml"
            if not path.is_file():
                raise ConfigError(f"{root / 'kurs.yaml'}: Lektion '{lesson_id}' fehlt ({path})")
            lesson = _validated(Lesson, path)
            assert isinstance(lesson, Lesson)
            entries.append(Entry(lesson_id, lesson, module_index, module, len(entries) + 1, content_hash(lesson)))
    glossary: list[Term] = []
    if (root / "glossar.yaml").is_file():
        raw = load_yaml(root / "glossar.yaml") or []
        try:
            glossary = [Term.model_validate(t) for t in raw]
        except (ValidationError, TypeError) as exc:
            raise ConfigError(f"{root / 'glossar.yaml'}: {exc}") from exc
        glossary.sort(key=lambda t: t.begriff.casefold())
    return Curriculum(course, entries, glossary)


def unplanned(root: Path, curriculum: Curriculum) -> list[str]:
    """Lektionsdateien, die (noch) in keinem Modul stehen – Entwürfe."""
    planned = {e.id for e in curriculum.entries}
    return sorted(p.stem for p in (root / "lektionen").glob("*.yaml") if p.stem not in planned)


def _inline(text: str) -> Markup:
    escaped = str(escape(text))
    return Markup(_SPACE.sub(" ", _BOLD.sub(r"<strong>\1</strong>", escaped)).strip())


def render_text(text: str) -> Markup:
    """Mini-Markdown: Absätze, '## ' Zwischenüberschrift, '- ' Liste, **fett**. Alles andere wird escaped."""
    html: list[str] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [line.strip() for line in block.strip().splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0].startswith("## "):
            html.append(f"<h2>{_inline(lines[0][3:])}</h2>")
            lines = lines[1:]
            if not lines:
                continue
        if all(line.startswith("- ") for line in lines):
            items = "".join(f"<li>{_inline(line[2:])}</li>" for line in lines)
            html.append(f"<ul>{items}</ul>")
        else:
            html.append(f"<p>{_inline(' '.join(lines))}</p>")
    return Markup("\n".join(html))


def plain_text(text: str) -> str:
    """Für Vorlesen und Hörfassung: ohne Markdown-Zeichen."""
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("## "):
            line = line[3:].rstrip(".:") + "."
        elif line.startswith("- "):
            line = line[2:]
        lines.append(line.replace("**", ""))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
