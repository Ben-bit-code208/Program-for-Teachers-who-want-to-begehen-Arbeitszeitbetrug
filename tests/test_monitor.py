import unittest

from lehrer_tool.monitor import NoiseMonitor, NoiseState


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class MonitorTests(unittest.TestCase):
    def make(
        self, **overrides: object
    ) -> tuple[NoiseMonitor, FakeClock]:
        clock = FakeClock()
        options: dict[str, object] = {
            "threshold_db": 60.0,
            "warning_margin_db": 5.0,
            "reset_margin_db": 3.0,
            "smoothing": 1.0,
            "cooldown_s": 5.0,
            "clock": clock,
        }
        options.update(overrides)
        return NoiseMonitor(**options), clock  # type: ignore[arg-type]

    def test_first_measurement_sets_smoothed(self) -> None:
        monitor, _ = self.make()
        monitor.update(50.0)
        self.assertEqual(monitor.smoothed_db, 50.0)
        self.assertEqual(monitor.state, NoiseState.OK)

    def test_smoothing(self) -> None:
        monitor, _ = self.make(smoothing=0.5)
        monitor.update(40.0)
        monitor.update(60.0)
        self.assertAlmostEqual(monitor.smoothed_db or 0.0, 50.0)

    def test_warning(self) -> None:
        monitor, _ = self.make()
        alert = monitor.update(56.0)
        self.assertEqual(monitor.state, NoiseState.WARNING)
        self.assertIsNone(alert)

    def test_loud_alert_and_cooldown(self) -> None:
        monitor, clock = self.make()
        alert = monitor.update(70.0)
        self.assertEqual(monitor.state, NoiseState.TOO_LOUD)
        self.assertIsNotNone(alert)
        self.assertEqual(monitor.stats.loud_events, 1)

        self.assertIsNone(monitor.update(70.0))
        clock.advance(5.0)
        self.assertIsNotNone(monitor.update(70.0))
        self.assertEqual(monitor.stats.loud_events, 1)

    def test_hysteresis(self) -> None:
        monitor, _ = self.make()
        monitor.update(70.0)
        monitor.update(58.0)
        self.assertEqual(monitor.state, NoiseState.TOO_LOUD)

        monitor.update(56.0)
        self.assertEqual(monitor.state, NoiseState.WARNING)

        monitor.update(54.0)
        self.assertEqual(monitor.state, NoiseState.OK)

    def test_stats(self) -> None:
        monitor, _ = self.make(sample_interval_s=0.5)
        monitor.update(50.0)
        monitor.update(70.0)
        monitor.update(60.0)

        self.assertEqual(monitor.stats.samples, 3)
        self.assertAlmostEqual(monitor.stats.average_db or 0.0, 60.0)
        self.assertEqual(monitor.stats.peak_db, 70.0)
        self.assertAlmostEqual(monitor.stats.loud_seconds, 1.0)
        self.assertEqual(monitor.stats.loud_events, 1)

    def test_invalid_level(self) -> None:
        monitor, _ = self.make()
        with self.assertRaises(ValueError):
            monitor.update(float("nan"))

    def test_validation(self) -> None:
        with self.assertRaises(ValueError):
            NoiseMonitor(threshold_db=0)
        with self.assertRaises(ValueError):
            NoiseMonitor(smoothing=0)
        with self.assertRaises(ValueError):
            NoiseMonitor(cooldown_s=-1)


if __name__ == "__main__":
    unittest.main()
