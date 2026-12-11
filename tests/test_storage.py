import tempfile
import unittest
from pathlib import Path

from lehrer_tool.storage import read_json, write_json


class StorageTests(unittest.TestCase):
    def test_roundtrip_unicode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "data.json"
            data = {"name": "Änna", "wert": 3, "liste": [1, 2, 3]}
            write_json(path, data)
            self.assertEqual(read_json(path), data)

    def test_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            write_json(path, {"a": 1})
            write_json(path, {"b": 2})
            self.assertEqual(read_json(path), {"b": 2})


if __name__ == "__main__":
    unittest.main()
