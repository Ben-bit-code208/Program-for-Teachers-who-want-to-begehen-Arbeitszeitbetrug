"""KI-gestützter Hausaufgaben- und Arbeitsblatt-Generator.

Der Fokus liegt auf Material für Lehrkräfte: Aufgaben, Hinweise und
Lösungsschlüssel. Mehrere Provider stehen zur Wahl:

- ``public``: Pollinations, öffentlich und ohne API-Key (rate-limitiert)
- ``ollama``: lokales Modell über Ollama, ohne API-Key
- ``openai``: OpenAI-kompatible API mit Key
- ``stub``: Offline-Fallback

Bei ``public`` gehen Prompts an einen externen Dienst. Dort niemals
personenbezogene Daten eingeben.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

KINDS = ("worksheet", "hints", "quiz")

PUBLIC_BASE_URL = "https://text.pollinations.ai"
OLLAMA_BASE_URL_DEFAULT = "http://localhost:11434/v1"
OLLAMA_MODEL_DEFAULT = "llama3.2"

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
    """Offline-Fallback für Tests und Demos ohne Netzwerk."""

    name = "stub"

    def complete(self, prompt: str) -> str:
        return (
            "⚠️  Kein KI-Anbieter aktiv – dies ist nur der Stub.\n"
            "Nutze --provider public (öffentlich, ohne Key), "
            "--provider ollama (lokal) oder setze AI_API_KEY.\n\n"
            "--- Prompt, der an den Anbieter gehen würde ---\n"
            f"{prompt}"
        )


class OpenAICompatibleProvider:
    """Minimaler Client für OpenAI-kompatible Chat-Completions-APIs."""

    name = "openai"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout: float = 60.0,
        path: str = "/chat/completions",
        provider_name: str = "OpenAI-kompatibel",
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.path = path if path.startswith("/") else f"/{path}"
        self.provider_name = provider_name

    @property
    def url(self) -> str:
        return f"{self.base_url}{self.path}"

    def complete(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
        }
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "lehrer-tool/0.1",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        request = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            if exc.code in (402, 429):
                raise HomeworkError(
                    f"{self.provider_name}: Rate-Limit erreicht "
                    f"(HTTP {exc.code}). {detail} "
                    "Bitte kurz warten oder --provider ollama nutzen."
                ) from exc
            raise HomeworkError(
                f"{self.provider_name} antwortete mit HTTP {exc.code}: {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise HomeworkError(
                f"{self.provider_name} nicht erreichbar: {exc.reason}"
            ) from exc

        try:
            data = json.loads(body)
            content = data["choices"][0]["message"]["content"]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise HomeworkError(
                f"Unerwartete Antwort von {self.provider_name}."
            ) from exc

        if not isinstance(content, str) or not content.strip():
            raise HomeworkError(
                f"{self.provider_name} lieferte eine leere Antwort."
            )
        return content.strip()


class PublicFreeProvider(OpenAICompatibleProvider):
    """Pollinations: öffentliches Free-Modell ohne API-Key.

    Anonyme Anfragen sind limitiert (laut Anbieter etwa eine Antwort pro
    45 Sekunden und IP). Für regelmäßige Nutzung ist Ollama besser.
    """

    name = "public"

    def __init__(
        self,
        *,
        model: str | None = None,
        timeout: float = 90.0,
    ) -> None:
        super().__init__(
            api_key=None,
            base_url=PUBLIC_BASE_URL,
            model=model or os.environ.get("AI_PUBLIC_MODEL", "openai"),
            timeout=timeout,
            path="/openai",
            provider_name="Öffentliches Free-Modell (Pollinations)",
        )


class OllamaProvider(OpenAICompatibleProvider):
    """Lokales Modell über Ollama. Kein API-Key nötig."""

    name = "ollama"

    def __init__(
        self,
        *,
        model: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        super().__init__(
            api_key=None,
            base_url=os.environ.get(
                "OLLAMA_BASE_URL", OLLAMA_BASE_URL_DEFAULT
            ),
            model=model or os.environ.get("OLLAMA_MODEL", OLLAMA_MODEL_DEFAULT),
            timeout=timeout,
            path="/chat/completions",
            provider_name="Ollama",
        )


def ollama_available(timeout: float = 1.0) -> bool:
    """Prüft, ob ein lokaler Ollama-Server erreichbar ist."""
    base_url = os.environ.get(
        "OLLAMA_BASE_URL", OLLAMA_BASE_URL_DEFAULT
    ).rstrip("/")
    root = base_url[:-3] if base_url.endswith("/v1") else base_url
    try:
        with urllib.request.urlopen(
            f"{root}/api/tags", timeout=timeout
        ) as response:
            return 200 <= getattr(response, "status", 200) < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


class HomeworkCoach:
    """Erzeugt Material über einen austauschbaren Provider."""

    def __init__(self, provider: Provider | None = None) -> None:
        self.provider = provider or StubProvider()

    @property
    def provider_name(self) -> str:
        return getattr(self.provider, "name", "custom")

    def generate(self, request: HomeworkRequest) -> str:
        request.validate()
        return self.provider.complete(build_prompt(request))

    @classmethod
    def from_env(cls) -> "HomeworkCoach":
        """Wählt automatisch: API-Key → Ollama → öffentliches Free-Modell."""
        api_key = os.environ.get("AI_API_KEY", "").strip()
        if api_key:
            return cls(
                OpenAICompatibleProvider(
                    api_key=api_key,
                    base_url=os.environ.get(
                        "AI_BASE_URL", "https://api.openai.com/v1"
                    ),
                    model=os.environ.get("AI_MODEL", "gpt-4o-mini"),
                )
            )
        if ollama_available():
            return cls(OllamaProvider())
        return cls(PublicFreeProvider())
