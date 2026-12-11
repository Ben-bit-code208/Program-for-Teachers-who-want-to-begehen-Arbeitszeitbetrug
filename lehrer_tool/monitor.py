"""Zustandslogik der Lärmampel.

Der Monitor bekommt einzelne Pegelwerte, glättet sie und entscheidet, ob
die Klasse im grünen, gelben oder roten Bereich ist. Gespeichert werden
nur aggregierte Statistiken, nie Roh-Audio.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class NoiseState(str, Enum):
    OK = "ok"
    WARNING = "warning"
    TOO_LOUD = "too_loud"


@dataclass(frozen=True)
class Alert:
    """Eine fällige Erinnerung an die Lehrkraft."""

    state: NoiseState
    level_db: float
    threshold_db: float
    message: str


@dataclass
class SessionStats:
    """Aggregierte Statistik einer Messsitzung."""

    started_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    samples: int = 0
    level_sum: float = 0.0
    peak_db: float | None = None
    loud_samples: int = 0
    loud_seconds: float = 0.0
    loud_events: int = 0

    @property
    def average_db(self) -> float | None:
        if self.samples == 0:
            return None
        return self.level_sum / self.samples

    def record(self, level_db: float, *, loud: bool, interval_s: float) -> None:
        self.samples += 1
        self.level_sum += level_db
        if self.peak_db is None or level_db > self.peak_db:
            self.peak_db = level_db
        if loud:
            self.loud_samples += 1
            self.loud_seconds += max(0.0, interval_s)

    def as_dict(self) -> dict[str, object]:
        return {
            "started_at": self.started_at.isoformat(),
            "samples": self.samples,
            "average_db": (
                None if self.average_db is None else round(self.average_db, 2)
            ),
            "peak_db": (
                None if self.peak_db is None else round(self.peak_db, 2)
            ),
            "loud_samples": self.loud_samples,
            "loud_seconds": round(self.loud_seconds, 2),
            "loud_events": self.loud_events,
        }

    def as_text(self) -> str:
        average = "–" if self.average_db is None else f"{self.average_db:.1f} dB"
        peak = "–" if self.peak_db is None else f"{self.peak_db:.1f} dB"
        return (
            f"Sitzung: {self.samples} Messungen, Ø {average}, "
            f"Spitze {peak}, {self.loud_seconds:.1f} s über Schwelle, "
            f"{self.loud_events} Ereignis(se)."
        )


@dataclass
class NoiseMonitor:
    """Glättet Pegel und erzeugt Warnungen mit Hysterese und Cooldown."""

    threshold_db: float = 65.0
    warning_margin_db: float = 5.0
    reset_margin_db: float = 3.0
    smoothing: float = 0.25
    cooldown_s: float = 5.0
    sample_interval_s: float = 0.0
    clock: Callable[[], float] = time.monotonic

    _smoothed_db: float | None = field(default=None, init=False)
    _state: NoiseState = field(default=NoiseState.OK, init=False)
    _last_alert_at: float | None = field(default=None, init=False)
    _stats: SessionStats = field(default_factory=SessionStats, init=False)

    def __post_init__(self) -> None:
        if self.threshold_db <= 0:
            raise ValueError("threshold_db muss größer als 0 sein.")
        if self.warning_margin_db < 0:
            raise ValueError("warning_margin_db darf nicht negativ sein.")
        if self.reset_margin_db < 0:
            raise ValueError("reset_margin_db darf nicht negativ sein.")
        if not 0.0 < self.smoothing <= 1.0:
            raise ValueError("smoothing muss im Bereich (0, 1] liegen.")
        if self.cooldown_s < 0:
            raise ValueError("cooldown_s darf nicht negativ sein.")
        if self.sample_interval_s < 0:
            raise ValueError("sample_interval_s darf nicht negativ sein.")

    @property
    def state(self) -> NoiseState:
        return self._state

    @property
    def smoothed_db(self) -> float | None:
        return self._smoothed_db

    @property
    def stats(self) -> SessionStats:
        return self._stats

    def _classify(self, level_db: float) -> NoiseState:
        # Einmal "zu laut" bleibt "zu laut", bis der Pegel deutlich
        # darunter liegt. Das verhindert Flackern an der Schwelle.
        if (
            self._state is NoiseState.TOO_LOUD
            and level_db > self.threshold_db - self.reset_margin_db
        ):
            return NoiseState.TOO_LOUD
        if level_db >= self.threshold_db:
            return NoiseState.TOO_LOUD
        if level_db >= self.threshold_db - self.warning_margin_db:
            return NoiseState.WARNING
        return NoiseState.OK

    def update(self, level_db: float, *, now: float | None = None) -> Alert | None:
        """Verarbeitet einen Pegelwert und gibt ggf. eine Warnung zurück."""
        if math.isnan(level_db) or math.isinf(level_db):
            raise ValueError("level_db muss eine endliche Zahl sein.")

        timestamp = self.clock() if now is None else now

        if self._smoothed_db is None:
            self._smoothed_db = level_db
        else:
            self._smoothed_db = (
                self.smoothing * level_db
                + (1.0 - self.smoothing) * self._smoothed_db
            )

        smoothed = self._smoothed_db
        previous_state = self._state
        self._state = self._classify(smoothed)

        self._stats.record(
            smoothed,
            loud=smoothed >= self.threshold_db,
            interval_s=self.sample_interval_s,
        )

        if (
            self._state is NoiseState.TOO_LOUD
            and previous_state is not NoiseState.TOO_LOUD
        ):
            self._stats.loud_events += 1

        if self._state is NoiseState.TOO_LOUD:
            cooldown_elapsed = (
                self._last_alert_at is None
                or timestamp - self._last_alert_at >= self.cooldown_s
            )
            if cooldown_elapsed:
                self._last_alert_at = timestamp
                return Alert(
                    state=self._state,
                    level_db=smoothed,
                    threshold_db=self.threshold_db,
                    message=(
                        f"Zu laut: {smoothed:.1f} dB "
                        f"(Schwelle {self.threshold_db:.1f} dB). "
                        "Bitte etwas leiser."
                    ),
                )
        return None
