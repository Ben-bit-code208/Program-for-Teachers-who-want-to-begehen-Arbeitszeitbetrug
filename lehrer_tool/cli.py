"""Kommandozeile für das Lehrkräfte-Tool."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from . import __version__
from .audio import MicrophoneSource, MicrophoneUnavailable, simulate_levels
from .homework import (
    KINDS,
    HomeworkCoach,
    HomeworkError,
    HomeworkRequest,
    OllamaProvider,
    OpenAICompatibleProvider,
    PublicFreeProvider,
    ollama_available,
)
from .monitor import NoiseMonitor, NoiseState
from .seating import SeatingError, SeatingPlan
from .storage import ensure_dir, write_json

DEFAULT_DATA_DIR = Path(os.environ.get("LEHRER_TOOL_DATA", "data"))


def _safe_name(name: str) -> str:
    cleaned = "".join(
        character
        for character in name
        if character.isalnum() or character in "-_"
    ).strip("-_")
    if not cleaned:
        raise SeatingError(
            "Der Name darf nur Buchstaben, Zahlen, '-' und '_' enthalten."
        )
    return cleaned


def _seating_path(data_dir: Path, plan_name: str) -> Path:
    return ensure_dir(data_dir / "seating") / f"{_safe_name(plan_name)}.json"


def _load_plan(data_dir: Path, plan_name: str) -> SeatingPlan:
    path = _seating_path(data_dir, plan_name)
    if not path.exists():
        raise SeatingError(
            f"Kein Sitzplan {plan_name!r} unter {path}. "
            "Lege ihn mit 'seating new' an."
        )
    return SeatingPlan.load(path)


def _render_status(monitor: NoiseMonitor, raw_level: float) -> None:
    smoothed = monitor.smoothed_db or 0.0
    ratio = max(
        0.0,
        min(1.0, smoothed / max(monitor.threshold_db * 1.5, 1.0)),
    )
    width = 28
    filled = int(round(ratio * width))
    bar = "█" * filled + "░" * (width - filled)
    label, colour = {
        NoiseState.OK: ("OK", "\033[32m"),
        NoiseState.WARNING: ("ACHTUNG", "\033[33m"),
        NoiseState.TOO_LOUD: ("ZU LAUT", "\033[31m"),
    }[monitor.state]
    sys.stdout.write(
        f"\r{colour}[{bar}] {smoothed:5.1f} dB  {label:8s}"
        f"\033[0m  (Roh: {raw_level:5.1f} dB)"
    )
    sys.stdout.flush()


def cmd_monitor(args: argparse.Namespace) -> int:
    data_dir = ensure_dir(args.data_dir)
    interval = args.interval
    if interval is None:
        interval = (
            0.1
            if args.simulate
            else args.block_size / args.samplerate
        )

    monitor = NoiseMonitor(
        threshold_db=args.threshold,
        warning_margin_db=args.warning_margin,
        reset_margin_db=args.reset_margin,
        smoothing=args.smoothing,
        cooldown_s=args.cooldown,
        sample_interval_s=interval,
    )

    source_name = "Simulation" if args.simulate else "Mikrofon"
    print("🎵 Lärmampel – es werden keine Audiodaten gespeichert, nur Pegel.")
    print(
        f"   Schwelle: {args.threshold:.1f} dB | Quelle: {source_name} | "
        f"Intervall: {interval:.2f} s"
    )
    print("   Beenden mit Ctrl+C.\n")

    if args.simulate:
        levels = simulate_levels(
            seed=args.seed,
            base_db=args.simulate_base,
            amplitude_db=args.simulate_amplitude,
            interval_s=interval,
        )
    else:
        levels = MicrophoneSource(
            samplerate=args.samplerate,
            block_size=args.block_size,
            device=args.device,
            calibration_db=args.calibration_db,
        ).levels()

    started = time.monotonic()
    last_status = 0.0
    try:
        for level in levels:
            alert = monitor.update(level)
            now = time.monotonic()

            if sys.stdout.isatty():
                _render_status(monitor, level)
            elif now - last_status >= 1.0:
                last_status = now
                smoothed = monitor.smoothed_db or 0.0
                print(f"{monitor.state.value:9s} {smoothed:6.1f} dB")

            if alert is not None:
                if sys.stdout.isatty():
                    sys.stdout.write("\n")
                print(f"🔔 {alert.message}")

            if args.duration and now - started >= args.duration:
                break
    except KeyboardInterrupt:
        pass
    except MicrophoneUnavailable as exc:
        print(f"\n❌ {exc}", file=sys.stderr)
        return 2
    finally:
        if sys.stdout.isatty():
            sys.stdout.write("\n")

    print()
    print(monitor.stats.as_text())

    if args.save_session:
        sessions_dir = ensure_dir(data_dir / "sessions")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = sessions_dir / f"session-{stamp}.json"
        write_json(
            path,
            {
                "threshold_db": args.threshold,
                "source": "simulation" if args.simulate else "microphone",
                **monitor.stats.as_dict(),
            },
        )
        print(f"📄 Statistik gespeichert: {path}")
    return 0


def cmd_seating(args: argparse.Namespace) -> int:
    try:
        path = _seating_path(args.data_dir, args.plan)

        if args.seating_cmd == "new":
            plan = SeatingPlan(
                name=args.plan,
                rows=args.rows,
                cols=args.cols,
            )
            plan.save(path)
            print(f"Sitzplan {args.plan!r} angelegt: {path}\n")
            print(plan.render())
            return 0

        plan = _load_plan(args.data_dir, args.plan)

        if args.seating_cmd == "show":
            print(plan.render())
        elif args.seating_cmd == "add":
            plan.assign(args.student, args.row - 1, args.col - 1)
            plan.save(path)
            print(
                f"✅ {args.student} sitzt jetzt auf "
                f"({args.row}, {args.col}).\n"
            )
            print(plan.render())
        elif args.seating_cmd == "move":
            old_row, old_col = plan.move(
                args.student, args.row - 1, args.col - 1
            )
            plan.save(path)
            print(
                f"✅ {args.student}: "
                f"({old_row + 1}, {old_col + 1}) → "
                f"({args.row}, {args.col}).\n"
            )
            print(plan.render())
        elif args.seating_cmd == "remove":
            plan.remove(args.student)
            plan.save(path)
            print(f"✅ {args.student} entfernt.\n")
            print(plan.render())
        elif args.seating_cmd == "list":
            for row in range(plan.rows):
                for col in range(plan.cols):
                    name = plan.student_at(row, col)
                    if name:
                        print(f"({row + 1:>2}, {col + 1:>2})  {name}")
        return 0
    except SeatingError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 2


def cmd_homework(args: argparse.Namespace) -> int:
    try:
        request = HomeworkRequest(
            topic=args.topic,
            grade=args.grade,
            kind=args.kind,
            count=args.count,
            language=args.language,
        )

        if args.provider == "stub":
            coach = HomeworkCoach()
        elif args.provider == "public":
            coach = HomeworkCoach(PublicFreeProvider())
        elif args.provider == "ollama":
            if not ollama_available():
                raise HomeworkError(
                    "Ollama ist nicht erreichbar. Starte Ollama und lade "
                    "ein Modell, z. B.: ollama pull llama3.2"
                )
            coach = HomeworkCoach(OllamaProvider())
        elif args.provider == "openai":
            api_key = os.environ.get("AI_API_KEY", "").strip()
            if not api_key:
                raise HomeworkError(
                    "AI_API_KEY ist nicht gesetzt. "
                    "Nutze --provider public oder --provider ollama."
                )
            coach = HomeworkCoach(
                OpenAICompatibleProvider(
                    api_key=api_key,
                    base_url=os.environ.get(
                        "AI_BASE_URL", "https://api.openai.com/v1"
                    ),
                    model=os.environ.get("AI_MODEL", "gpt-4o-mini"),
                )
            )
        else:
            coach = HomeworkCoach.from_env()

        if coach.provider_name == "public":
            print(
                "ℹ️  Öffentliches Free-Modell (Pollinations, ca. 1 Anfrage "
                "pro 45 s). Der Prompt geht an einen externen Dienst – "
                "keine personenbezogenen Daten eingeben.",
                file=sys.stderr,
            )

        print(coach.generate(request))
        return 0
    except HomeworkError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 2


def cmd_doctor(args: argparse.Namespace) -> int:
    print(f"Python: {sys.version.split()[0]}")
    print(f"Projekt: {Path.cwd()}")
    print(f"Version: {__version__}")

    try:
        data_dir = ensure_dir(args.data_dir)
        probe = data_dir / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        print(f"Datenordner: {data_dir} (beschreibbar)")
    except OSError as exc:
        print(f"Datenordner: FEHLER – {exc}")

    try:
        import sounddevice  # noqa: F401
    except ImportError:
        print(
            "Mikrofon: sounddevice fehlt – "
            "installiere mit: pip install -e '.[mic]'"
        )
    else:
        print("Mikrofon: sounddevice installiert")

    if os.environ.get("AI_API_KEY"):
        print("KI-Anbieter: AI_API_KEY gesetzt")
    elif ollama_available():
        print("KI-Anbieter: Ollama lokal erreichbar")
    else:
        print(
            "KI-Anbieter: öffentliches Free-Modell (Pollinations, ohne Key, "
            "ca. 1 Anfrage/45 s)"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--data-dir",
        type=Path,
        default=argparse.SUPPRESS,
        help="Ordner für Sitzpläne und Statistiken (Default: ./data)",
    )

    parser = argparse.ArgumentParser(
        prog="lehrer-tool",
        description=(
            "Lärmampel, Sitzplan-Speicher und KI-Hausaufgaben-Generator "
            "für Lehrkräfte. Es werden keine Audiodaten gespeichert."
        ),
        parents=[common],
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    monitor = subparsers.add_parser(
        "monitor",
        parents=[common],
        help="Lärmampel starten",
        description="Misst den Pegel und warnt bei zu lauter Klasse.",
    )
    monitor.add_argument(
        "--threshold",
        type=float,
        default=65.0,
        help="Schwelle in dB (Default: 65)",
    )
    monitor.add_argument(
        "--warning-margin",
        type=float,
        default=5.0,
        help="Vorwarnung unterhalb der Schwelle (Default: 5)",
    )
    monitor.add_argument(
        "--reset-margin",
        type=float,
        default=3.0,
        help="Hysterese zum Zurückschalten (Default: 3)",
    )
    monitor.add_argument(
        "--smoothing",
        type=float,
        default=0.25,
        help="Glättung im Bereich (0, 1] (Default: 0.25)",
    )
    monitor.add_argument(
        "--cooldown",
        type=float,
        default=5.0,
        help="Sekunden zwischen Erinnerungen (Default: 5)",
    )
    monitor.add_argument(
        "--calibration-db",
        type=float,
        default=0.0,
        help="Kalibrier-Offset in dB (Default: 0)",
    )
    monitor.add_argument("--samplerate", type=int, default=48_000)
    monitor.add_argument("--block-size", type=int, default=1_024)
    monitor.add_argument(
        "--device",
        default=None,
        help="Mikrofon-Gerät (Index oder Name)",
    )
    monitor.add_argument(
        "--simulate",
        action="store_true",
        help="Ohne Mikrofon mit simulierten Pegeln testen",
    )
    monitor.add_argument("--simulate-base", type=float, default=52.0)
    monitor.add_argument("--simulate-amplitude", type=float, default=18.0)
    monitor.add_argument("--seed", type=int, default=None)
    monitor.add_argument(
        "--interval",
        type=float,
        default=None,
        help="Sekunden pro Messung (Default: automatisch)",
    )
    monitor.add_argument(
        "--duration",
        type=float,
        default=0.0,
        help="Nach N Sekunden stoppen (0 = unendlich)",
    )
    monitor.add_argument(
        "--save-session",
        action="store_true",
        help="Aggregierte Statistik als JSON speichern",
    )
    monitor.set_defaults(func=cmd_monitor)

    seating_common = argparse.ArgumentParser(add_help=False)
    seating_common.add_argument(
        "--plan",
        default=argparse.SUPPRESS,
        help="Name des Sitzplans (Default: default)",
    )

    seating = subparsers.add_parser(
        "seating",
        parents=[common, seating_common],
        help="Sitzpläne verwalten",
        description="Sitzpläne als JSON speichern und anzeigen.",
    )
    seating.set_defaults(func=cmd_seating)
    seating_sub = seating.add_subparsers(
        dest="seating_cmd", required=True
    )

    seating_subparsers = (common, seating_common)

    new_plan = seating_sub.add_parser(
        "new",
        parents=list(seating_subparsers),
        help="Neuen Sitzplan anlegen",
    )
    new_plan.add_argument("--rows", type=int, default=4)
    new_plan.add_argument("--cols", type=int, default=6)

    seating_sub.add_parser(
        "show",
        parents=list(seating_subparsers),
        help="Sitzplan anzeigen",
    )
    seating_sub.add_parser(
        "list",
        parents=list(seating_subparsers),
        help="Schüler:innen mit Position auflisten",
    )

    add = seating_sub.add_parser(
        "add",
        parents=list(seating_subparsers),
        help="Schüler:in auf einen Platz setzen",
    )
    add.add_argument("student")
    add.add_argument("row", type=int)
    add.add_argument("col", type=int)

    move = seating_sub.add_parser(
        "move",
        parents=list(seating_subparsers),
        help="Schüler:in versetzen",
    )
    move.add_argument("student")
    move.add_argument("row", type=int)
    move.add_argument("col", type=int)

    remove = seating_sub.add_parser(
        "remove",
        parents=list(seating_subparsers),
        help="Schüler:in entfernen",
    )
    remove.add_argument("student")

    homework = subparsers.add_parser(
        "homework",
        parents=[common],
        help="KI-Hausaufgaben/Arbeitsblätter erzeugen",
        description=(
            "Erzeugt Aufgaben, Hinweise oder Quizze. Ohne API-Key wird "
            "standardmäßig ein öffentliches Free-Modell genutzt; mit "
            "--provider ollama läuft es lokal."
        ),
    )
    homework.add_argument("--topic", required=True, help="Thema")
    homework.add_argument("--grade", type=int, default=6, help="Klassenstufe")
    homework.add_argument(
        "--kind",
        choices=KINDS,
        default="worksheet",
        help="Art des Materials (Default: worksheet)",
    )
    homework.add_argument(
        "--count",
        type=int,
        default=5,
        help="Anzahl der Aufgaben (Default: 5)",
    )
    homework.add_argument(
        "--language",
        choices=("de", "en"),
        default="de",
        help="Sprache (Default: de)",
    )
    homework.add_argument(
        "--provider",
        choices=("auto", "stub", "public", "ollama", "openai"),
        default="auto",
        help=(
            "Anbieter (Default: auto → Ollama, sonst öffentliches "
            "Free-Modell)"
        ),
    )
    homework.set_defaults(func=cmd_homework)

    doctor = subparsers.add_parser(
        "doctor",
        parents=[common],
        help="Umgebung und Datenordner prüfen",
    )
    doctor.set_defaults(func=cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Subparser nutzen in Python 3.12 einen eigenen Namespace. Deshalb
    # werden globale Defaults erst hier gesetzt, damit eine Option vor
    # oder nach dem Unterbefehl funktioniert.
    if not hasattr(args, "data_dir"):
        args.data_dir = DEFAULT_DATA_DIR
    if args.command == "seating" and not hasattr(args, "plan"):
        args.plan = "default"

    return int(args.func(args))
