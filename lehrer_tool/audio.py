"""Pegelmessung ohne Audioaufnahme.

Der Mikrofon-Stream wird nur im Arbeitsspeicher ausgewertet. Es gibt
bewusst keine Funktion, die Samples auf die Festplatte schreibt.
"""

from __future__ import annotations

import math
import random
import sys
import time
from array import array
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

# Sehr leiser Wert, damit log10(0) nicht auftritt.
SILENCE_FLOOR = 1e-12


class MicrophoneUnavailable(RuntimeError):
    """Das Mikrofon oder die Bibliothek sounddevice ist nicht verfügbar."""


def rms(samples: Sequence[float]) -> float:
    """Effektivwert (Root Mean Square) einer Sample-Folge."""
    if not samples:
        return 0.0
    total = sum(float(sample) * float(sample) for sample in samples)
    return math.sqrt(total / len(samples))


def dbfs(samples: Sequence[float]) -> float:
    """Pegel in dBFS (0 dBFS = Vollausschlag, negative Werte = leiser)."""
    value = max(rms(samples), SILENCE_FLOOR)
    return 20.0 * math.log10(value)


@dataclass(frozen=True)
class LevelMeter:
    """Rechnet Roh-Samples in einen Anzeigepegel um.

    ``calibration_db`` ist ein optionaler Offset, wenn der Pegel mit einem
    Referenz-Schallpegelmesser abgeglichen wurde. Ohne Kalibrierung sind
    die Werte relative dBFS-Werte.
    """

    calibration_db: float = 0.0

    def level_db(self, samples: Sequence[float]) -> float:
        return dbfs(samples) + self.calibration_db


class MicrophoneSource:
    """Liefert fortlaufend Pegelwerte vom Standard-Mikrofon.

    Es werden nur Blöcke gelesen und sofort ausgewertet. Der Block selbst
    wird nicht gespeichert oder weitergegeben.
    """

    def __init__(
        self,
        *,
        samplerate: int = 48_000,
        block_size: int = 1_024,
        device: int | str | None = None,
        calibration_db: float = 0.0,
    ) -> None:
        if samplerate <= 0:
            raise ValueError("samplerate muss größer als 0 sein.")
        if block_size <= 0:
            raise ValueError("block_size muss größer als 0 sein.")
        self.samplerate = samplerate
        self.block_size = block_size
        self.device = device
        self.meter = LevelMeter(calibration_db=calibration_db)

    @property
    def interval_s(self) -> float:
        """Nominale Dauer eines Messblocks in Sekunden."""
        return self.block_size / self.samplerate

    def levels(self) -> Iterator[float]:
        """Generator mit Pegelwerten in dB."""
        try:
            import sounddevice as sd
        except ImportError as exc:  # pragma: no cover - hängt von der Umgebung ab
            raise MicrophoneUnavailable(
                "sounddevice ist nicht installiert. "
                "Installiere die Mikrofon-Unterstützung mit: "
                "pip install -e '.[mic]'"
            ) from exc

        try:
            with sd.RawInputStream(
                samplerate=self.samplerate,
                blocksize=self.block_size,
                device=self.device,
                channels=1,
                dtype="float32",
            ) as stream:
                while True:
                    data, _overflowed = stream.read(self.block_size)
                    samples = array("f")
                    samples.frombytes(data)
                    if sys.byteorder == "big":
                        samples.byteswap()
                    yield self.meter.level_db(samples)
        except Exception as exc:  # PortAudio wirft eigene Fehlertypen
            raise MicrophoneUnavailable(
                f"Mikrofon konnte nicht geöffnet werden: {exc}"
            ) from exc


def simulate_levels(
    *,
    seed: int | None = None,
    base_db: float = 52.0,
    amplitude_db: float = 18.0,
    interval_s: float = 0.1,
) -> Iterator[float]:
    """Erzeugt plausible Pegelwerte für Demos und Tests ohne Mikrofon."""
    rng = random.Random(seed)
    phase = 0.0
    while True:
        phase += 0.09
        wave = 0.5 + 0.5 * math.sin(phase)
        jitter = rng.uniform(-3.0, 3.0)
        yield base_db + amplitude_db * wave + jitter
        if interval_s > 0:
            time.sleep(interval_s)
