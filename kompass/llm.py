"""Gemeinsame Gemini-Bausteine (aus daily-ai-briefing übernommen): Client, Retry, Fallback-Modell."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from .config import Config

log = logging.getLogger(__name__)


class LLMError(Exception):
    """Gemini hat nach allen Versuchen und dem Fallback-Modell kein gültiges Ergebnis geliefert."""


class InvalidResponse(Exception):
    pass


def make_client(cfg: Config) -> genai.Client:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise LLMError("GEMINI_API_KEY ist nicht gesetzt (GitHub-Secret bzw. lokale .env)")
    timeout_ms = cfg.models.request_timeout_seconds * 1000
    # v1beta: auch die Interactions-API (Sprachausgabe) läuft darüber.
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_ms, api_version="v1beta"))


def generation_config(cfg: Config, instruction: str, schema: type[BaseModel]) -> types.GenerateContentConfig:
    thinking = None
    if cfg.models.thinking_level:
        thinking = types.ThinkingConfig(thinking_level=cfg.models.thinking_level.upper())
    return types.GenerateContentConfig(
        system_instruction=instruction,
        response_mime_type="application/json",
        response_schema=schema,
        thinking_config=thinking,
    )


def _response_text(response: Any) -> str:
    try:
        text = response.text
    except Exception:
        text = None
    if not text:
        try:
            reason = response.candidates[0].finish_reason
        except (AttributeError, IndexError, TypeError):
            reason = None
        raise InvalidResponse(f"leere Antwort (finish_reason={reason})")
    return text


def _model_order(cfg: Config) -> list[str]:
    models = [cfg.models.primary]
    if cfg.models.fallback and cfg.models.fallback != cfg.models.primary:
        models.append(cfg.models.fallback)
    return models


def generate(
    client: Any,
    prompt: str,
    gen_config: types.GenerateContentConfig,
    cfg: Config,
    label: str,
    parse: Callable[[str], Any],
    *,
    attempts: int | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[Any, str]:
    """Ein Request mit Retry (429/5xx/ungültige Antwort) und anschließendem Fallback-Modell."""
    attempts = attempts or cfg.models.max_attempts
    delays = cfg.models.retry_backoff_seconds or [0]
    last_error = "unbekannt"
    for model in _model_order(cfg):
        for attempt in range(1, attempts + 1):
            started = time.monotonic()
            try:
                response = client.models.generate_content(model=model, contents=prompt, config=gen_config)
                result = parse(_response_text(response))
            except errors.APIError as exc:
                last_error = f"{model}: HTTP {exc.code} {exc.status or ''} {exc.message or ''}".strip()
                if exc.code != 429 and exc.code < 500:
                    log.error("%s: %s – nicht wiederholbar, wechsle Modell", label, last_error[:300])
                    break
            except Exception as exc:
                last_error = f"{model}: {type(exc).__name__}: {exc}"
            else:
                log.info("%s mit %s in %.1fs", label, model, time.monotonic() - started)
                return result, model
            log.warning("%s: %s Versuch %d/%d fehlgeschlagen: %s", label, model, attempt, attempts, last_error[:300])
            if attempt < attempts:
                sleep(delays[min(attempt - 1, len(delays) - 1)])
    raise LLMError(f"{label}: alle Modelle fehlgeschlagen – zuletzt {last_error[:300]}")


def as_data(payload: str) -> str:
    """Spitze Klammern escapen, damit Daten die Daten-Markierung im Prompt nicht "schließen" können."""
    return payload.replace("<", "\\u003c").replace(">", "\\u003e")
