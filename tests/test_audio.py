import math
import unittest

from lehrer_tool.audio import LevelMeter, dbfs, rms


class AudioTests(unittest.TestCase):
    def test_rms_empty(self) -> None:
        self.assertEqual(rms([]), 0.0)

    def test_rms_square_wave(self) -> None:
        self.assertAlmostEqual(rms([1.0, -1.0, 1.0, -1.0]), 1.0)

    def test_dbfs_full_scale(self) -> None:
        self.assertAlmostEqual(dbfs([1.0, -1.0]), 0.0, places=6)

    def test_dbfs_half_scale(self) -> None:
        self.assertAlmostEqual(
            dbfs([0.5, -0.5]), 20.0 * math.log10(0.5), places=6
        )

    def test_dbfs_silence(self) -> None:
        self.assertLess(dbfs([0.0, 0.0]), -200.0)

    def test_calibration_offset(self) -> None:
        meter = LevelMeter(calibration_db=10.0)
        self.assertAlmostEqual(meter.level_db([1.0]), 10.0, places=6)


if __name__ == "__main__":
    unittest.main()
