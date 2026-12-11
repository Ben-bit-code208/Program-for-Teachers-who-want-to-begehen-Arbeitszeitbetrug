"""Sitzplan-Speicher.

Ein Sitzplan ist ein einfaches Raster. Intern sind Zeilen und Spalten
0-basiert; die CLI zeigt sie 1-basiert an. Gespeichert wird nur ein
Anzeigename, keine weiteren personenbezogenen Daten.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .storage import read_json, write_json


class SeatingError(ValueError):
    """Ungültige Sitzplan-Operation."""


@dataclass
class SeatingPlan:
    name: str
    rows: int
    cols: int
    seats: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise SeatingError("Der Sitzplan braucht einen Namen.")
        if self.rows <= 0 or self.cols <= 0:
            raise SeatingError("Zeilen und Spalten müssen größer als 0 sein.")

    @staticmethod
    def _key(row: int, col: int) -> str:
        return f"{row},{col}"

    def _validate_position(self, row: int, col: int) -> None:
        if not isinstance(row, int) or not isinstance(col, int):
            raise SeatingError("Zeile und Spalte müssen ganze Zahlen sein.")
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            raise SeatingError(
                f"Position ({row + 1}, {col + 1}) liegt außerhalb des "
                f"{self.rows}×{self.cols}-Rasters."
            )

    def student_at(self, row: int, col: int) -> str | None:
        self._validate_position(row, col)
        return self.seats.get(self._key(row, col))

    def students(self) -> list[str]:
        return list(self.seats.values())

    def find(self, student: str) -> tuple[int, int]:
        for key, name in self.seats.items():
            if name == student:
                row_text, col_text = key.split(",", 1)
                return int(row_text), int(col_text)
        raise SeatingError(f"{student!r} ist nicht im Sitzplan.")

    def assign(self, student: str, row: int, col: int) -> None:
        name = student.strip()
        if not name:
            raise SeatingError("Der Schülername darf nicht leer sein.")
        if name in self.students():
            raise SeatingError(f"{name!r} ist bereits im Sitzplan.")
        self._validate_position(row, col)
        key = self._key(row, col)
        if key in self.seats:
            raise SeatingError(
                f"Platz ({row + 1}, {col + 1}) ist bereits von "
                f"{self.seats[key]!r} belegt."
            )
        self.seats[key] = name

    def move(self, student: str, row: int, col: int) -> tuple[int, int]:
        old_row, old_col = self.find(student)
        old_key = self._key(old_row, old_col)
        new_key = self._key(row, col)
        if new_key == old_key:
            return old_row, old_col
        self._validate_position(row, col)
        if new_key in self.seats:
            raise SeatingError(
                f"Platz ({row + 1}, {col + 1}) ist bereits von "
                f"{self.seats[new_key]!r} belegt."
            )
        del self.seats[old_key]
        self.seats[new_key] = student
        return old_row, old_col

    def remove(self, student: str) -> tuple[int, int]:
        row, col = self.find(student)
        del self.seats[self._key(row, col)]
        return row, col

    @property
    def is_full(self) -> bool:
        return len(self.seats) >= self.rows * self.cols

    def render(self) -> str:
        names = list(self.seats.values())
        longest = max((len(name) for name in names), default=0)
        width = max(longest + 2, 6)
        header = "    " + "".join(
            f"{'S' + str(col + 1):<{width}}" for col in range(self.cols)
        )
        lines = [header.rstrip()]
        for row in range(self.rows):
            cells = []
            for col in range(self.cols):
                name = self.seats.get(self._key(row, col), "·")
                cells.append(f"{name:<{width}}")
            lines.append(f"{row + 1:>3} " + "".join(cells).rstrip())
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "rows": self.rows,
            "cols": self.cols,
            "seats": dict(sorted(self.seats.items())),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SeatingPlan":
        try:
            name = str(data["name"])
            rows = int(data["rows"])
            cols = int(data["cols"])
            raw_seats = dict(data.get("seats", {}))
        except (KeyError, TypeError, ValueError) as exc:
            raise SeatingError("Ungültiges Sitzplan-Format.") from exc

        plan = cls(name=name, rows=rows, cols=cols)
        for key, student in raw_seats.items():
            try:
                row_text, col_text = str(key).split(",", 1)
                row, col = int(row_text), int(col_text)
            except (TypeError, ValueError) as exc:
                raise SeatingError(f"Ungültiger Sitzplatz-Schlüssel: {key!r}") from exc
            plan.assign(str(student), row, col)
        return plan

    def save(self, path: Path) -> None:
        write_json(path, self.to_dict())

    @classmethod
    def load(cls, path: Path) -> "SeatingPlan":
        return cls.from_dict(read_json(path))
