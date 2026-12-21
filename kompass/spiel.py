"""Spielelemente: Punkte, Level, Erfolge (kurs/spiel.yaml).

Der Spielstand liegt nur im Browser (localStorage). Hier stehen die Regeln; app.js wertet sie aus.
Erfolge hängen an Zählern. Bekannte Zähler: STATIC_COUNTERS sowie lektionen_<stufe> und mission_<tag>.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, model_validator

ID = re.compile(r"^[a-z][a-z0-9_]*$")
STATIC_COUNTERS = frozenset({
    "lektionen",      # erledigte Lektionen
    "module",         # vollständig erledigte Module
    "stufen",         # vollständig erledigte Stufen
    "quiz_richtig",   # richtig beantwortete Quizfragen (je Frage einmal gezählt)
    "quiz_perfekt",   # Lektionen mit komplett richtigem Quiz
    "uebungen",       # Übungen als "ausprobiert" gemeldet
    "prompts",        # selbst gemeldete Prompts (Übungen, Missionen, Schnell-Eintrag)
    "missionen",      # erledigte Praxis-Missionen
    "rueckmeldungen", # Rückmeldungen zu Übungen und Missionen
    "serie",          # aufeinanderfolgende aktive Tage (längste bisher)
    "tage",           # aktive Tage insgesamt
    "xp",
    "level",
})


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Punkte(_Strict):
    lektion: dict[str, int] = Field(description="Punkte je erledigter Lektion, nach Stufe")
    quiz_richtig: int = Field(10, ge=0)
    quiz_perfekt: int = Field(20, ge=0, description="Bonus für ein komplett richtiges Quiz")
    uebung: int = Field(15, ge=0, description="Übung ausprobiert + Rückmeldung")
    prompt_notiz: int = Field(2, ge=0, description="Schnell-Eintrag 'Prompt genutzt'")
    prompt_notiz_pro_tag: int = Field(5, ge=0, description="Wie oft der Schnell-Eintrag Punkte gibt (pro Tag)")
    tag: int = Field(10, ge=0, description="Bonus für den ersten Besuch mit Aktivität am Tag")


class Level(_Strict):
    ab: int = Field(ge=0, description="Benötigte Punkte")
    titel: str = Field(min_length=1, max_length=40)
    symbol: str = ""


class Erfolg(_Strict):
    id: str
    titel: str = Field(min_length=1, max_length=40)
    symbol: str = Field(min_length=1)
    text: str = Field(min_length=1, description="Was dafür zu tun ist")
    zaehler: str
    min: int = Field(ge=1)
    geheim: bool = Field(False, description="Bis zum Freischalten nur als ??? sichtbar")
    punkte: int = Field(0, ge=0, description="Bonuspunkte beim Freischalten")


class Spiel(_Strict):
    punkte: Punkte
    level: list[Level] = Field(min_length=2)
    erfolge: list[Erfolg] = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> Spiel:
        if self.level[0].ab != 0:
            raise ValueError("das erste Level muss bei 0 Punkten beginnen")
        starts = [lv.ab for lv in self.level]
        if starts != sorted(set(starts)):
            raise ValueError("Level müssen streng aufsteigend nach 'ab' sortiert sein")
        ids = [e.id for e in self.erfolge]
        bad = [i for i in ids if not ID.match(i)]
        if bad:
            raise ValueError(f"ungültige Erfolgs-IDs (a-z, 0-9, _): {bad}")
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"Erfolgs-IDs mehrfach vergeben: {dupes}")
        return self

    def check_against(self, stages: set[str], tags: set[str]) -> None:
        """Zähler und Stufen der Erfolge gegen Kurs und Missionen prüfen."""
        if set(self.punkte.lektion) != stages:
            raise ValueError(f"punkte.lektion braucht genau die Stufen {sorted(stages)}")
        known = set(STATIC_COUNTERS) | {f"lektionen_{s}" for s in stages} | {f"mission_{t}" for t in tags}
        for erfolg in self.erfolge:
            if erfolg.zaehler not in known:
                raise ValueError(f"Erfolg '{erfolg.id}': unbekannter Zähler '{erfolg.zaehler}' (bekannt: {sorted(known)})")
