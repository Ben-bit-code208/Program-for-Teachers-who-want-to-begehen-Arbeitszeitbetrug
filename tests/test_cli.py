import contextlib
import io
import tempfile
import unittest

from lehrer_tool.cli import main


class CliTests(unittest.TestCase):
    def run_cli(self, *args: str) -> tuple[int, str]:
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(output),
        ):
            code = main(list(args))
        return code, output.getvalue()

    def test_seating_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, output = self.run_cli(
                "--data-dir",
                tmp,
                "seating",
                "new",
                "--rows",
                "2",
                "--cols",
                "2",
            )
            self.assertEqual(code, 0)
            self.assertIn("Sitzplan", output)

            code, output = self.run_cli(
                "--data-dir", tmp, "seating", "add", "Anna", "1", "1"
            )
            self.assertEqual(code, 0)
            self.assertIn("Anna", output)

            code, output = self.run_cli(
                "--data-dir", tmp, "seating", "show"
            )
            self.assertEqual(code, 0)
            self.assertIn("Anna", output)

    def test_plan_option_after_subcommand(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, _ = self.run_cli(
                "--data-dir",
                tmp,
                "seating",
                "new",
                "--plan",
                "5a",
                "--rows",
                "2",
                "--cols",
                "2",
            )
            self.assertEqual(code, 0)

            code, output = self.run_cli(
                "--data-dir", tmp, "seating", "show", "--plan", "5a"
            )
            self.assertEqual(code, 0)
            self.assertIn("S1", output)

    def test_homework_stub(self) -> None:
        code, output = self.run_cli(
            "homework", "--topic", "Test", "--provider", "stub"
        )
        self.assertEqual(code, 0)
        self.assertIn("Stub", output)

    def test_missing_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, output = self.run_cli(
                "--data-dir", tmp, "seating", "show"
            )
            self.assertEqual(code, 2)
            self.assertIn("Kein Sitzplan", output)

    def test_doctor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, output = self.run_cli(
                "--data-dir", tmp, "doctor"
            )
            self.assertEqual(code, 0)
            self.assertIn("Datenordner", output)


if __name__ == "__main__":
    unittest.main()
