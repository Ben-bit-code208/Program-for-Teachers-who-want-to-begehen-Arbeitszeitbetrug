"""KI-gestützter Hausaufgaben- und Arbeitsblatt-Generator.

Der Fokus liegt auf Material für Lehrkräfte: Aufgaben, Hinweise und
Lösungsschlüssel. Der Anbieter ist austauschbar; ohne API-Key wird ein
lokaler Stub verwendet.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

KINDS = ("worksheet", "hints", "quiz")

SYSTEM_PROMPT = (
    "Du bist ein KI-Assistent für Lehrkräfte. Du erstellst "
    "Unterrichtsmaterial, Übungsaufgaben und Lösungshinweise. Arbeite "
    "altersgerecht, fachlich korrekt und ohne personenbezogene Daten. "
    "Erfinde keine Quellen oder Fakten."
)


class HomeworkError(RuntimeError):
    """Fehler bei der Erzeugung oder beim Aufruf des KI-Anbieters."""


@dataclass(frozen=True)
class HomeworkRequest:
    topic: str
    grade: int = 6
    kind: str = "worksheet"
    count: int = 5
    language: str = "de"

    def validate(self) -> None:
        if not self.topic.strip():
            raise HomeworkError("Das Thema darf nicht leer sein.")
        if self.kind not in KINDS:
            raise HomeworkError(
                f"Unbekannte Art {self.kind!r}. Erlaubt: {', '.join(KINDS)}."
            )
        if not 1 <= self.grade <= 13:
            raise HomeworkError("grade muss zwischen 1 und 13 liegen.")
        if not 1 <= self.count <= 20:
            raise HomeworkError("count muss zwischen 1 und 20 liegen.")
        if self.language not in {"de", "en"}:
            raise HomeworkError("language muss 'de' oder 'en' sein.")


def build_prompt(request: HomeworkRequest) -> str:
    request.validate()
    kind_text = {
        "worksheet": (
            "ein Arbeitsblatt mit Aufgaben und einem separaten "
            "Lösungsschlüssel"
        ),
        "hints": (
            "einen Lernpfad mit gestuften Hinweisen, aber keine "
            "komplette Musterlösung"
        ),
        "quiz": "ein kurzes Quiz mit Lösungen",
    }[request.kind]
    language = "Deutsch" if request.language == "de" else "Englisch"
    return (
        f'Erstelle {kind_text} zum Thema "{request.topic.strip()}" '
        f"für die Klassenstufe {request.grade}.\n"
        f"Sprache: {language}.\n"
        f"Anzahl der Aufgaben: {request.count}.\n\n"
        "Format:\n"
        "1. kurze Einordnung und Lernziel\n"
        "2. Aufgaben mit klarer Nummerierung\n"
        "3. Lösungen bzw. Hinweise separat am Ende\n\n"
        "Regeln:\n"
        "- Keine personenbezogenen Daten von Schülerinnen und Schülern.\n"
        "- Keine erfundenen Quellen.\n"
        "- Schwierigkeit an die Klassenstufe anpassen.\n"
    )


@runtime_checkable
class Provider(Protocol):
    def complete(self, prompt: str) -> str:
        """Schickt den Prompt an einen Anbieter und liefert Text zurück."""


class StubProvider:
    """Offline-Fallback, damit das Projekt ohne API-Key läuft."""

    def complete(self, prompt: str) -> str:
        return (
            "⚠️  Kein KI-Anbieter konfiguriert – dies ist nur der Stub.\n"
            "Setze AI_API_KEY (und optional AI_BASE_URL sowie AI_MODEL), "
            "um echte Inhalte zu erzeugen.\n\n"
            "--- Prompt, der an den Anbieter gehen würde ---\n"
            f"{prompt}"
        )


class OpenAICompatibleProvider:
    """Minimaler Client für OpenAI-kompatible Chat-Completions-APIs."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout: float = 60.0,
    ) -> None:
        if not api_key.strip():
            raise HomeworkError("AI_API_KEY fehlt.")
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def complete(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
        }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            raise HomeworkError(
                f"KI-Anbieter antwortete mit HTTP {exc.code}: {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise HomeworkError(
                f"KI-Anbieter nicht erreichbar: {exc.reason}"
            ) from exc

        try:
            data = json.loads(body)
            content = data["choices"][0]["message"]["content"]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise HomeworkError("Unerwartete Antwort vom KI-Anbieter.") from exc

        if not isinstance(content, str) or not content.strip():
            raise HomeworkError("Der KI-Anbieter lieferte eine leere Antwort.")
        return content.strip()


class HomeworkCoach:
    """Erzeugt Material über einen austauschbaren Provider."""

    def __init__(self, provider: Provider | None = None) -> None:
        self.provider = provider or StubProvider()

    def generate(self, request: HomeworkRequest) -> str:
        request.validate()
        return self.provider.complete(build_prompt(request))

    @classmethod
    def from_env(cls) -> "HomeworkCoach":
        api_key = os.environ.get("AI_API_KEY", "").strip()
        if not api_key:
            return cls()
        return cls(
            OpenAICompatibleProvider(
                api_key=api_key,
                base_url=os.environ.get(
                    "AI_BASE_URL", "https://api.openai.com/v1"
                ),
                model=os.environ.get("AI_MODEL", "gpt-4o-mini"),
            )
        )
