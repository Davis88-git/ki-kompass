"""Kursinhalte laden und prüfen.

kurs/kurs.yaml         Module, Reihenfolge, Interessen
kurs/lektionen/*.yaml  eine Datei je Lektion
kurs/assistenten.yaml  App-Anleitungen je KI-Assistent (ChatGPT, Gemini, …)
kurs/glossar.yaml      Begriffe A–Z

Personalisierung: Lektionstexte sind für alle gleich (daraus entsteht die Hörfassung). Nur Übungen enthalten
Platzhalter aus dem Profil, die im Browser gefüllt werden: {assistent} immer, alle anderen nur innerhalb von
[[…]] – ist ein Feld leer, entfällt der ganze Abschnitt.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from markupsafe import Markup, escape
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .config import ConfigError, load_yaml
from .spiel import Spiel

LESSON_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
KEY = re.compile(r"^[a-z][a-z0-9_]*$")
PROFILE_FIELDS = ("assistent", "alter", "beruf", "hobbys", "familie")
ALWAYS_FILLED = {"assistent"}
_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
_OPTIONAL = re.compile(r"\[\[(.+?)\]\]", re.S)
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_SPACE = re.compile(r"\s+")


def fill(template: str, values: dict[str, str]) -> str:
    """Platzhalter füllen (gleiche Logik wie fill() in templates/app.js)."""
    def optional(match: re.Match) -> str:
        inner = match.group(1)
        return inner if all(values.get(n, "").strip() for n in _PLACEHOLDER.findall(inner)) else ""

    text = _OPTIONAL.sub(optional, template)
    text = _PLACEHOLDER.sub(lambda m: values.get(m.group(1), "").strip(), text)
    return _SPACE.sub(" ", text).strip()


def check_placeholders(template: str) -> None:
    unknown = sorted(set(_PLACEHOLDER.findall(template)) - set(PROFILE_FIELDS))
    if unknown:
        raise ValueError(f"unbekannte Platzhalter {unknown} (erlaubt: {', '.join(PROFILE_FIELDS)})")
    rest = _OPTIONAL.sub("", template)
    outside = set(_PLACEHOLDER.findall(rest)) - ALWAYS_FILLED
    if outside:
        raise ValueError(f"Platzhalter {sorted(outside)} können leer sein und gehören in [[…]]: {template!r}")
    if "[[" in rest or "]]" in rest:
        raise ValueError(f"unvollständige [[…]]-Klammer: {template!r}")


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

    @model_validator(mode="after")
    def _placeholders(self) -> Exercise:
        for text in (self.titel, *self.schritte, self.frage):
            check_placeholders(text)
        return self


class Lesson(_Strict):
    titel: str = Field(min_length=1, max_length=80)
    kurz: str = Field(min_length=1, max_length=160)
    dauer: int = Field(ge=1, le=30, description="Minuten")
    interesse: str | None = Field(None, description="Nur bei passendem Profil-Interesse eingeblendet")
    anleitung: str | None = Field(None, description="Schlüssel aus assistenten.yaml → anleitungen")
    text: str = Field(min_length=1)
    merksatz: str = Field(min_length=1)
    uebung: Exercise | None = None
    quiz: list[Question] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def _no_placeholders_in_text(self) -> Lesson:
        for name, value in (("titel", self.titel), ("kurz", self.kurz), ("text", self.text), ("merksatz", self.merksatz)):
            if _PLACEHOLDER.search(value) or "[[" in value:
                raise ValueError(f"{name}: Platzhalter nur in der Übung erlaubt (Text ist für alle gleich)")
        return self


class Stufe(_Strict):
    """Kursstufe (Einsteiger, Fortgeschritten, Experte …)."""

    titel: str = Field(min_length=1)
    symbol: str = ""
    beschreibung: str = ""
    zielgruppe: str = Field("", description="Ersetzt 'audience' aus config.yaml im Hörfassungs-Prompt")
    sprache: str = Field("", description="Hinweis zu Sprachniveau und Fachbegriffen im Hörfassungs-Prompt")


class Module(_Strict):
    titel: str = Field(min_length=1)
    symbol: str = ""
    stufe: str | None = Field(None, description="Schlüssel aus kurs.yaml → stufen; Standard: die erste Stufe")
    lektionen: list[str] = Field(min_length=1)


class Term(_Strict):
    begriff: str = Field(min_length=1)
    erklaerung: str = Field(min_length=1)


class Course(_Strict):
    titel: str = Field(min_length=1)
    untertitel: str = ""
    stufen: dict[str, Stufe] = Field(
        default_factory=lambda: {"einsteiger": Stufe(titel="Einsteiger", symbol="🌱")},
        min_length=1,
        description="Reihenfolge = Schwierigkeit; Module müssen danach sortiert sein",
    )
    interessen: dict[str, str] = Field(default_factory=dict, description="Schlüssel → Bezeichnung im Profil")
    module: list[Module] = Field(min_length=1)

    @field_validator("interessen", "stufen")
    @classmethod
    def _keys(cls, value: dict) -> dict:
        bad = [k for k in value if not KEY.match(k)]
        if bad:
            raise ValueError(f"ungültige Schlüssel (a-z, 0-9, _): {bad}")
        return value

    @model_validator(mode="after")
    def _module_levels(self) -> Course:
        order = list(self.stufen)
        last = 0
        for module in self.module:
            if module.stufe is None:
                module.stufe = order[0]
            if module.stufe not in self.stufen:
                raise ValueError(f"Modul '{module.titel}': Stufe '{module.stufe}' fehlt in stufen")
            position = order.index(module.stufe)
            if position < last:
                raise ValueError(f"Modul '{module.titel}': Module müssen nach Stufe sortiert sein ({', '.join(order)})")
            last = position
        return self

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


class Mission(_Strict):
    """Praxis-Aufgabe außerhalb der Lektionen (kurs/missionen.yaml); Rückmeldung per Selbstauskunft."""

    id: str
    titel: str = Field(min_length=1, max_length=60)
    stufe: str
    symbol: str = "🎯"
    aufgabe: str = Field(min_length=1)
    schritte: list[str] = Field(default_factory=list)
    prompt: str = Field("", description="Optional: kopierbarer Prompt (Platzhalter wie in Übungen)")
    ergebnis: str = Field(min_length=1, description="Leitfrage für die Rückmeldung")
    xp: int = Field(ge=1)
    prompts: int = Field(0, ge=0, description="Wie viele Prompts diese Mission zum Prompt-Zähler beiträgt")
    tags: list[str] = Field(default_factory=list, description="Zähler mission_<tag> für Erfolge")

    @model_validator(mode="after")
    def _valid(self) -> Mission:
        if not KEY.match(self.id):
            raise ValueError(f"ungültige Missions-ID '{self.id}' (a-z, 0-9, _)")
        bad = [t for t in self.tags if not KEY.match(t)]
        if bad:
            raise ValueError(f"{self.id}: ungültige Tags {bad}")
        for text in (self.aufgabe, *self.schritte, self.prompt):
            check_placeholders(text)
        return self


class Assistant(_Strict):
    name: str = Field(min_length=1, max_length=30, description="Wird für {assistent} eingesetzt")
    auswahl: str = Field("", max_length=40, description="Bezeichnung in der Auswahl, falls anders als name")
    anbieter: str = ""
    hinweis: str = ""
    anleitungen: dict[str, list[str]]


class Assistants(_Strict):
    standard: str
    neutral: str = Field("Ihre KI-App", description="{assistent} in der Hörfassung")
    anleitungen: dict[str, str] = Field(min_length=1, description="Schlüssel → Überschrift")
    assistenten: dict[str, Assistant] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete(self) -> Assistants:
        bad = [k for k in self.assistenten if not KEY.match(k)]
        if bad:
            raise ValueError(f"ungültige Assistenten-Schlüssel (a-z, 0-9, _): {bad}")
        if self.standard not in self.assistenten:
            raise ValueError(f"standard '{self.standard}' fehlt in assistenten")
        for key, assistant in self.assistenten.items():
            missing = sorted(set(self.anleitungen) - set(assistant.anleitungen))
            extra = sorted(set(assistant.anleitungen) - set(self.anleitungen))
            if missing or extra:
                raise ValueError(f"{key}: Anleitungen fehlen {missing} bzw. unbekannt {extra}")
            empty = [a for a, steps in assistant.anleitungen.items() if not steps]
            if empty:
                raise ValueError(f"{key}: leere Anleitungen {empty}")
        return self


@dataclass(frozen=True)
class Entry:
    """Eine Lektion mit ihrer Position im Kurs."""

    id: str
    lesson: Lesson
    module_index: int
    module: Module
    number: int
    content_hash: str
    stufe: str = ""
    level: Stufe | None = None

@dataclass(frozen=True)
class Curriculum:
    course: Course
    entries: list[Entry]
    glossary: list[Term]
    assistants: Assistants
    game: Spiel | None = None
    missions: tuple[Mission, ...] = ()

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
    assistants = _validated(Assistants, root / "assistenten.yaml")
    assert isinstance(course, Course) and isinstance(assistants, Assistants)
    entries: list[Entry] = []
    for module_index, module in enumerate(course.module, start=1):
        for lesson_id in module.lektionen:
            path = root / "lektionen" / f"{lesson_id}.yaml"
            if not path.is_file():
                raise ConfigError(f"{root / 'kurs.yaml'}: Lektion '{lesson_id}' fehlt ({path})")
            lesson = _validated(Lesson, path)
            assert isinstance(lesson, Lesson)
            if lesson.interesse and lesson.interesse not in course.interessen:
                raise ConfigError(f"{path}: interesse '{lesson.interesse}' fehlt in kurs.yaml → interessen")
            if lesson.anleitung and lesson.anleitung not in assistants.anleitungen:
                raise ConfigError(f"{path}: anleitung '{lesson.anleitung}' fehlt in assistenten.yaml → anleitungen")
            entries.append(Entry(lesson_id, lesson, module_index, module, len(entries) + 1, content_hash(lesson),
                                 module.stufe or "", course.stufen.get(module.stufe or "")))
    glossary: list[Term] = []
    if (root / "glossar.yaml").is_file():
        raw = load_yaml(root / "glossar.yaml") or []
        try:
            glossary = [Term.model_validate(t) for t in raw]
        except (ValidationError, TypeError) as exc:
            raise ConfigError(f"{root / 'glossar.yaml'}: {exc}") from exc
        glossary.sort(key=lambda t: t.begriff.casefold())
    game, missions = _load_game(root, course)
    return Curriculum(course, entries, glossary, assistants, game, missions)


def _load_game(root: Path, course: Course) -> tuple[Spiel | None, tuple[Mission, ...]]:
    missions: list[Mission] = []
    path = root / "missionen.yaml"
    if path.is_file():
        try:
            missions = [Mission.model_validate(m) for m in (load_yaml(path) or [])]
        except (ValidationError, TypeError) as exc:
            raise ConfigError(f"{path}: {exc}") from exc
        ids = [m.id for m in missions]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ConfigError(f"{path}: Missions-IDs mehrfach vergeben: {dupes}")
        unknown = sorted({m.stufe for m in missions} - set(course.stufen))
        if unknown:
            raise ConfigError(f"{path}: unbekannte Stufen {unknown}")
    game = None
    path = root / "spiel.yaml"
    if path.is_file():
        game = _validated(Spiel, path)
        assert isinstance(game, Spiel)
        try:
            game.check_against(set(course.stufen), {t for m in missions for t in m.tags})
        except ValueError as exc:
            raise ConfigError(f"{path}: {exc}") from exc
    return game, tuple(missions)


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
