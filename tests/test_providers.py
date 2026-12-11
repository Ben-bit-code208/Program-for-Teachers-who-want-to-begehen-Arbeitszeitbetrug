import io
import json
import os
import unittest
import urllib.error
from unittest import mock

from lehrer_tool.homework import (
    HomeworkCoach,
    HomeworkError,
    OllamaProvider,
    OpenAICompatibleProvider,
    PublicFreeProvider,
    ollama_available,
)


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def completion_body(text: str = "Hallo") -> bytes:
    return json.dumps(
        {"choices": [{"message": {"content": text}}]}
    ).encode("utf-8")


class ProviderTests(unittest.TestCase):
    def capture_request(self, provider: object, text: str = "Hallo"):
        captured = {}

        def fake_urlopen(request, timeout):
            captured["request"] = request
            captured["timeout"] = timeout
            return FakeResponse(completion_body(text))

        with mock.patch("urllib.request.urlopen", fake_urlopen):
            result = provider.complete("Testprompt")  # type: ignore[attr-defined]
        return result, captured

    def test_openai_compatible_without_key(self) -> None:
        provider = OpenAICompatibleProvider(
            base_url="http://localhost:11434/v1",
            model="llama3.2",
        )
        result, captured = self.capture_request(provider)

        self.assertEqual(result, "Hallo")
        request = captured["request"]
        self.assertEqual(
            request.full_url,
            "http://localhost:11434/v1/chat/completions",
        )
        self.assertIsNone(request.get_header("Authorization"))
        payload = json.loads(request.data)
        self.assertEqual(payload["model"], "llama3.2")

    def test_openai_compatible_with_key(self) -> None:
        provider = OpenAICompatibleProvider(
            api_key="secret",
            base_url="https://api.example.com/v1",
            model="test-model",
        )
        _, captured = self.capture_request(provider)

        request = captured["request"]
        self.assertEqual(
            request.get_header("Authorization"), "Bearer secret"
        )

    def test_public_provider_url_and_no_key(self) -> None:
        provider = PublicFreeProvider(model="openai")
        result, captured = self.capture_request(provider, "Öffentlich")

        self.assertEqual(result, "Öffentlich")
        request = captured["request"]
        self.assertEqual(
            request.full_url, "https://text.pollinations.ai/openai"
        )
        self.assertIsNone(request.get_header("Authorization"))

    def test_ollama_provider_url_and_no_key(self) -> None:
        provider = OllamaProvider(model="qwen2.5")
        _, captured = self.capture_request(provider)

        request = captured["request"]
        self.assertEqual(
            request.full_url,
            "http://localhost:11434/v1/chat/completions",
        )
        self.assertIsNone(request.get_header("Authorization"))

    def test_rate_limit_message(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.invalid",
            429,
            "Too Many Requests",
            hdrs=None,
            fp=io.BytesIO(b"slow down"),
        )
        provider = PublicFreeProvider()
        with mock.patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaises(HomeworkError) as context:
                provider.complete("Test")
        self.assertIn("Rate-Limit", str(context.exception))


class OllamaAvailabilityTests(unittest.TestCase):
    def test_available(self) -> None:
        with mock.patch(
            "urllib.request.urlopen",
            return_value=FakeResponse(b"{}"),
        ):
            self.assertTrue(ollama_available())

    def test_not_available(self) -> None:
        with mock.patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("connection refused"),
        ):
            self.assertFalse(ollama_available())


class FromEnvTests(unittest.TestCase):
    def test_api_key_wins(self) -> None:
        with mock.patch.dict(
            os.environ, {"AI_API_KEY": "secret"}, clear=True
        ):
            coach = HomeworkCoach.from_env()
        self.assertEqual(coach.provider_name, "openai")

    def test_ollama_before_public(self) -> None:
        with (
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch(
                "lehrer_tool.homework.ollama_available",
                return_value=True,
            ),
        ):
            coach = HomeworkCoach.from_env()
        self.assertEqual(coach.provider_name, "ollama")

    def test_public_without_key_and_ollama(self) -> None:
        with (
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch(
                "lehrer_tool.homework.ollama_available",
                return_value=False,
            ),
        ):
            coach = HomeworkCoach.from_env()
        self.assertEqual(coach.provider_name, "public")


if __name__ == "__main__":
    unittest.main()
