from __future__ import annotations

from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


class ConfigError(Exception):
    pass


class _Strict(BaseModel):
    # Tippfehler in config.yaml sollen auffallen statt still ignoriert zu werden.
    model_config = ConfigDict(extra="forbid")


class Site(_Strict):
    title: str = "KI-Kompass"
    short_name: str = "KI-Kompass"
    description: str = "Künstliche Intelligenz verstehen und nutzen – in Ihrem Tempo"
    timezone: str = "Europe/Berlin"
    help_text: str = "Marco fragen"
    help_link: str = ""

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unbekannte Zeitzone: {value}") from exc
        return value

    @field_validator("help_link")
    @classmethod
    def _safe_link(cls, value: str) -> str:
        value = value.strip()
        if value and urlsplit(value).scheme not in ("https", "mailto", "sms", "tel"):
            raise ValueError("help_link muss mit https:, mailto:, sms: oder tel: beginnen")
        return value


class Models(_Strict):
    primary: str = Field(min_length=1)
    fallback: str | None = None
    thinking_level: Literal["minimal", "low", "medium", "high"] | None = None
    request_timeout_seconds: int = Field(300, ge=10, le=900)
    max_attempts: int = Field(3, ge=1, le=5)
    retry_backoff_seconds: list[int] = Field(default_factory=lambda: [20, 60])


class Fetch(_Strict):
    timeout_seconds: int = Field(20, ge=1, le=120)
    max_workers: int = Field(8, ge=1, le=32)
    user_agent: str = Field("Mozilla/5.0 (compatible; KIKompass/1.0)", min_length=1)


class Feed(_Strict):
    url: str
    name: str | None = None
    enabled: bool = True
    max_items: int | None = Field(None, ge=1, le=200)

    @field_validator("url")
    @classmethod
    def _http_url(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError(f"ungültige Feed-URL: {value}")
        return value


class News(_Strict):
    enabled: bool = True
    audience: str = "Einsteiger ohne Vorkenntnisse"
    items_per_week: int = Field(3, ge=1, le=6)
    keep_weeks: int = Field(12, ge=1, le=104)
    lookback_hours: int = Field(170, ge=24, le=400)
    overlap_hours: int = Field(6, ge=0, le=48)
    max_items_per_feed: int = Field(40, ge=1, le=200)
    max_candidates: int = Field(200, ge=1, le=300)
    snippet_chars: int = Field(300, ge=100, le=2000)
    seen_retention_days: int = Field(30, ge=7, le=365)
    fetch: Fetch = Field(default_factory=Fetch)
    topics: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    feeds: list[Feed] = Field(default_factory=list)

    @property
    def enabled_feeds(self) -> list[Feed]:
        return [f for f in self.feeds if f.enabled]


class Host(_Strict):
    name: str = Field(min_length=1, max_length=30)
    voice: str = Field(min_length=1)
    style: str = ""


class Audio(_Strict):
    enabled: bool = True
    max_lessons_per_run: int = Field(4, ge=1, le=30)
    max_minutes: int = Field(8, ge=2, le=20)
    words_per_minute: int = Field(130, ge=90, le=200)
    tts_model: str = "gemini-3.8-flash-tts"
    tts_fallback: str | None = "gemini-3.8-flash-lite-tts"
    max_words_per_request: int = Field(650, ge=100, le=1500)
    request_timeout_seconds: int = Field(180, ge=30, le=600)
    time_budget_seconds: int = Field(600, ge=60, le=1800)
    bitrate_kbps: Literal[32, 40, 48, 56, 64, 80, 96] = 40
    hosts: list[Host] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def _distinct_hosts(self) -> Audio:
        if self.hosts[0].name.casefold() == self.hosts[1].name.casefold():
            raise ValueError("audio.hosts brauchen zwei verschiedene Namen")
        return self


class Config(_Strict):
    site: Site = Field(default_factory=Site)
    audience: str = Field(min_length=1)
    models: Models
    news: News = Field(default_factory=lambda: News(enabled=False))
    audio: Audio

    @model_validator(mode="after")
    def _consistent(self) -> Config:
        if self.news.enabled and not self.news.enabled_feeds:
            raise ValueError("news.enabled: mindestens ein Feed muss aktiviert sein")
        return self


def load_yaml(path: Path) -> object:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"{path}: {exc}") from exc


def load_config(path: Path) -> Config:
    raw = load_yaml(path)
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: YAML-Mapping erwartet")
    try:
        return Config.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"{path}: {exc}") from exc
