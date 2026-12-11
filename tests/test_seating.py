import tempfile
import unittest
from pathlib import Path

from lehrer_tool.seating import SeatingError, SeatingPlan


class SeatingTests(unittest.TestCase):
    def test_assign_and_render(self) -> None:
        plan = SeatingPlan("test", 2, 3)
        plan.assign("Anna", 0, 0)
        plan.assign("Ben", 1, 2)

        self.assertEqual(plan.student_at(0, 0), "Anna")
        self.assertEqual(plan.student_at(1, 2), "Ben")
        self.assertIn("Anna", plan.render())
        self.assertIn("Ben", plan.render())

    def test_duplicate_student(self) -> None:
        plan = SeatingPlan("test", 2, 2)
        plan.assign("Anna", 0, 0)
        with self.assertRaises(SeatingError):
            plan.assign("Anna", 1, 1)

    def test_occupied_seat(self) -> None:
        plan = SeatingPlan("test", 2, 2)
        plan.assign("Anna", 0, 0)
        with self.assertRaises(SeatingError):
            plan.assign("Ben", 0, 0)

    def test_out_of_range(self) -> None:
        plan = SeatingPlan("test", 2, 2)
        with self.assertRaises(SeatingError):
            plan.assign("Anna", 2, 0)
        with self.assertRaises(SeatingError):
            plan.assign("Ben", 0, -1)

    def test_move_and_remove(self) -> None:
        plan = SeatingPlan("test", 2, 2)
        plan.assign("Anna", 0, 0)

        self.assertEqual(plan.move("Anna", 1, 1), (0, 0))
        self.assertEqual(plan.student_at(1, 1), "Anna")
        self.assertIsNone(plan.student_at(0, 0))

        plan.remove("Anna")
        self.assertEqual(plan.students(), [])

    def test_roundtrip(self) -> None:
        plan = SeatingPlan("test", 2, 2)
        plan.assign("Änna", 0, 0)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan.json"
            plan.save(path)
            loaded = SeatingPlan.load(path)

        self.assertEqual(loaded.name, "test")
        self.assertEqual(loaded.rows, 2)
        self.assertEqual(loaded.cols, 2)
        self.assertEqual(loaded.student_at(0, 0), "Änna")

    def test_invalid_size(self) -> None:
        with self.assertRaises(SeatingError):
            SeatingPlan("test", 0, 2)
        with self.assertRaises(SeatingError):
            SeatingPlan("", 2, 2)

    def test_invalid_data(self) -> None:
        with self.assertRaises(SeatingError):
            SeatingPlan.from_dict({"name": "x", "rows": 2})
        with self.assertRaises(SeatingError):
            SeatingPlan.from_dict(
                {
                    "name": "x",
                    "rows": 2,
                    "cols": 2,
                    "seats": {"0,0": "Anna", "kaputt": "Ben"},
                }
            )


if __name__ == "__main__":
    unittest.main()
