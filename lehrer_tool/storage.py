"""Kleine Helfer für JSON-Dateien.

Alle Daten werden als UTF-8-JSON geschrieben. Der Schreibvorgang ist
atomar, damit ein Abbruch keine halb geschriebene Datei hinterlässt.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def ensure_dir(path: Path) -> Path:
    """Erstellt ein Verzeichnis (inkl. Eltern) und gibt es zurück."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path) -> Any:
    """Liest eine JSON-Datei als Python-Objekt."""
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: Any) -> None:
    """Schreibt *data* atomar als UTF-8-JSON nach *path*."""
    ensure_dir(path.parent)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f"{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temporary_name, path)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise
