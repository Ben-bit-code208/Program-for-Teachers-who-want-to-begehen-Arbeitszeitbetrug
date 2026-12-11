import unittest

from lehrer_tool.homework import (
    HomeworkCoach,
    HomeworkError,
    HomeworkRequest,
    StubProvider,
    build_prompt,
)


class RecordingProvider:
    def __init__(self) -> None:
        self.prompt = ""

    def complete(self, prompt: str) -> str:
        self.prompt = prompt
        return "OK"


class HomeworkTests(unittest.TestCase):
    def test_prompt_contains_request(self) -> None:
        request = HomeworkRequest(
            "Bruchrechnung", grade=6, kind="worksheet", count=4
        )
        prompt = build_prompt(request)

        self.assertIn("Bruchrechnung", prompt)
        self.assertIn("6", prompt)
        self.assertIn("4", prompt)
        self.assertIn("Lösung", prompt)

    def test_coach_uses_provider(self) -> None:
        provider = RecordingProvider()
        coach = HomeworkCoach(provider)
        text = coach.generate(
            HomeworkRequest("Photosynthese", grade=7, kind="hints")
        )

        self.assertEqual(text, "OK")
        self.assertIn("Photosynthese", provider.prompt)
        self.assertIn("Hinweise", provider.prompt)

    def test_stub(self) -> None:
        coach = HomeworkCoach(StubProvider())
        text = coach.generate(HomeworkRequest("Test", grade=5, count=1))
        self.assertIn("Stub", text)

    def test_invalid_requests(self) -> None:
        with self.assertRaises(HomeworkError):
            HomeworkRequest("   ").validate()
        with self.assertRaises(HomeworkError):
            HomeworkRequest("x", kind="nope").validate()
        with self.assertRaises(HomeworkError):
            HomeworkRequest("x", grade=0).validate()
        with self.assertRaises(HomeworkError):
            HomeworkRequest("x", count=0).validate()
        with self.assertRaises(HomeworkError):
            HomeworkRequest("x", language="fr").validate()

    def test_defaults(self) -> None:
        request = HomeworkRequest("Test")
        self.assertEqual(request.kind, "worksheet")
        self.assertEqual(request.grade, 6)
        self.assertEqual(request.count, 5)
        self.assertEqual(request.language, "de")


if __name__ == "__main__":
    unittest.main()
