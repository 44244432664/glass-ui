#!/usr/bin/env python3
"""Command-line entry point for the Windows-to-Xcursor theme tool.

Commands are implemented incrementally according to TASK-BREAK-DOWN/TASKS.md.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from src.cursor_metadata import CursorInspectionError, CursorSetSummary, summarize_cursor_set
from src.dependencies import DependencyStatus, EnvironmentReport, collect_environment
from src.install import InstallError, install_theme
from src.models import CursorMetadata, DiagnosticSeverity, ExitCode
from src.pipeline import convert_batch, convert_set, resize_theme
from src.sizing import MAX_RESIZED_DIMENSION, RESIZE_FILTERS
from src.validation import validate_theme


DESCRIPTION = "Convert Windows .ani/.cur cursor sets into Linux Xcursor themes."
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = PROJECT_ROOT.parent / "cursors" / "windows"
DEFAULT_OUTPUT = PROJECT_ROOT.parent / "cursors" / "local"


def _add_output_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="output directory (default: tweaks/cursors/local)",
    )


def _not_implemented(args: argparse.Namespace) -> int:
    """Return a stable result for commands reserved for later tasks."""

    command = getattr(args, "command", "requested")
    print(
        f"error: the '{command}' command is not implemented yet",
        file=sys.stderr,
    )
    return ExitCode.NOT_IMPLEMENTED


def _format_dependency(dependency: DependencyStatus) -> str:
    """Render one dependency check for human-readable doctor output."""

    status = "OK" if dependency.available else "MISSING"
    requirement = "required" if dependency.required else "optional"
    details: list[str] = []
    if dependency.version:
        details.append(f"version {dependency.version}")
    if dependency.location:
        details.append(dependency.location)
    if dependency.detail:
        details.append(dependency.detail)
    suffix = f" — {'; '.join(details)}" if details else ""
    return f"  [{status}] {dependency.name} ({requirement}){suffix}"


def _print_environment_report(report: EnvironmentReport) -> None:
    """Print a complete dependency report to standard output."""

    print("Environment:")
    print(f"  Python executable: {report.python_executable}")
    print(f"  Python version: {report.python_version} ({report.python_implementation})")
    print(f"  Operating system: {report.operating_system}")
    print(f"  Machine: {report.machine or 'unknown'}")
    print(f"  Session: {report.session_type or 'unknown'}")
    print(f"  Desktop: {report.desktop or 'unknown'}")

    for title, dependencies in (
        ("Python packages", report.python_dependencies),
        ("Native libraries", report.native_dependencies),
        ("Optional tools", report.optional_tools),
    ):
        print(f"\n{title}:")
        for dependency in dependencies:
            print(_format_dependency(dependency))

    if report.ready:
        print("\nResult: READY — required conversion dependencies are available.")
    else:
        names = ", ".join(dependency.name for dependency in report.missing_required)
        print(f"\nResult: NOT READY — missing required dependencies: {names}.")


def _handle_doctor(_args: argparse.Namespace) -> int:
    """Run read-only dependency diagnostics."""

    report = collect_environment()
    _print_environment_report(report)
    return ExitCode.SUCCESS if report.ready else ExitCode.FAILURE


def _format_delay(delay_ms: float) -> str:
    return f"{delay_ms:.2f}".rstrip("0").rstrip(".")


def _print_cursor_metadata(metadata: CursorMetadata) -> None:
    """Print source-frame and playback metadata for one cursor."""

    print(
        f"\n{metadata.source_path.name} [{metadata.format.upper()}]: "
        f"source frames={metadata.frame_count}, playback steps={metadata.step_count}"
    )
    frames_by_index: dict[int, list] = {}
    for image in metadata.frames:
        index = image.sequence_index if image.sequence_index is not None else 0
        frames_by_index.setdefault(index, []).append(image)
    for source_index in sorted(frames_by_index):
        variants = ", ".join(
            f"{image.width}x{image.height} hotspot=({image.hotspot_x},{image.hotspot_y}) "
            f"nominal={image.nominal_size}"
            for image in sorted(frames_by_index[source_index], key=lambda item: item.image_index)
        )
        print(f"  source frame {source_index}: {variants}")
    print("  playback order: " + ", ".join(str(index) for index in metadata.playback_order))
    print("  delays (ms): " + ", ".join(_format_delay(delay) for delay in metadata.delays_ms))


def _print_cursor_set_summary(summary: CursorSetSummary) -> None:
    print(f"Cursor set: {summary.root}")
    print(f"Cursor files: {summary.cursor_count}")
    print(f"Source frames: {summary.total_source_frames}")
    print(f"Playback steps: {summary.total_playback_steps}")
    for metadata in summary.cursors:
        _print_cursor_metadata(metadata)


def _handle_inspect(args: argparse.Namespace) -> int:
    """Inspect source cursor metadata without writing files."""

    try:
        summary = summarize_cursor_set(args.input)
    except (CursorInspectionError, FileNotFoundError, NotADirectoryError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return ExitCode.FAILURE
    _print_cursor_set_summary(summary)
    return ExitCode.SUCCESS


def _handle_validate(args: argparse.Namespace) -> int:
    """Validate a generated theme without modifying it."""

    result = validate_theme(args.theme)
    for diagnostic in result.diagnostics:
        stream = sys.stderr if diagnostic.severity.value == "error" else sys.stdout
        print(diagnostic.format(), file=stream)
    if result.valid:
        print(f"Theme is valid: {result.theme}")
        print(f"Canonical cursors inspected: {len(result.cursors)}")
        return ExitCode.SUCCESS
    print(f"Theme validation failed: {result.theme}", file=sys.stderr)
    return ExitCode.FAILURE


def _handle_convert(args: argparse.Namespace) -> int:
    """Safely convert and publish one cursor set."""

    result = convert_set(
        args.input,
        args.name if args.name is not None else args.input.resolve().name,
        args.output,
        overwrite=args.overwrite,
    )
    for diagnostic in result.diagnostics:
        stream = sys.stderr if diagnostic.severity is DiagnosticSeverity.ERROR else sys.stdout
        print(diagnostic.format(), file=stream)
    if result.success:
        print(f"Theme converted and validated: {result.output}")
        print(f"Converted roles: {len(result.converted_roles)}")
    else:
        print(f"Theme conversion failed: {result.source}", file=sys.stderr)
    return result.exit_code


def _handle_batch(args: argparse.Namespace) -> int:
    """Convert all discovered cursor sets and print a complete batch summary."""

    result = convert_batch(args.input, args.output, overwrite=args.overwrite)
    for diagnostic in result.diagnostics:
        stream = sys.stderr if diagnostic.severity is DiagnosticSeverity.ERROR else sys.stdout
        print(diagnostic.format(), file=stream)
    for item in result.sets:
        if item.success:
            print(
                f"[SUCCESS] {item.display_name}: {item.source} -> "
                f"{item.conversion.output} ({item.source_count} sources)"
            )
        else:
            print(
                f"[FAILED] {item.display_name}: {item.source} "
                f"(planned ID: {item.theme_id})",
                file=sys.stderr,
            )
        for diagnostic in item.conversion.diagnostics:
            stream = (
                sys.stderr
                if diagnostic.severity is DiagnosticSeverity.ERROR
                else sys.stdout
            )
            print(diagnostic.format(), file=stream)

    print("Batch summary:")
    print(f"  Sets discovered: {result.set_count}")
    print(f"  Source cursors accounted: {result.source_count}")
    print(f"  Sets published: {result.success_count}")
    print(f"  Sets failed: {result.failure_count}")
    return result.exit_code


def _positive_scale(value: str) -> float:
    try:
        scale = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("scale must be a positive finite number") from exc
    if not math.isfinite(scale) or scale <= 0:
        raise argparse.ArgumentTypeError("scale must be a positive finite number")
    return scale


def _cursor_size(value: str) -> int:
    try:
        size = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("size must be an integer number of pixels") from exc
    if not 1 <= size <= MAX_RESIZED_DIMENSION:
        raise argparse.ArgumentTypeError(f"size must be from 1 to {MAX_RESIZED_DIMENSION} pixels")
    return size


def _handle_resize(args: argparse.Namespace) -> int:
    result = resize_theme(
        args.input, args.output, scale=args.scale, size=args.size,
        filter_name=args.filter, overwrite=args.overwrite,
    )
    for diagnostic in result.diagnostics:
        stream = sys.stderr if diagnostic.severity is DiagnosticSeverity.ERROR else sys.stdout
        print(diagnostic.format(), file=stream)
    if result.success:
        print(f"Theme resized and validated: {result.output}")
        print(f"Resized roles: {len(result.converted_roles)}")
    else:
        print(f"Theme resizing failed: {result.source}", file=sys.stderr)
    return result.exit_code


def _handle_install(args: argparse.Namespace) -> int:
    """Install a validated theme without changing desktop settings."""

    try:
        installed = install_theme(
            args.theme,
            args.destination,
            overwrite=args.overwrite,
        )
    except InstallError as exc:
        for diagnostic in exc.diagnostics:
            stream = (
                sys.stderr
                if diagnostic.severity is DiagnosticSeverity.ERROR
                else sys.stdout
            )
            print(diagnostic.format(), file=stream)
        location = f" [{exc.path}]" if exc.path is not None else ""
        print(f"error: {exc.code}: {exc}{location}", file=sys.stderr)
        return ExitCode.FAILURE
    print(f"Theme installed without activation: {installed}")
    return ExitCode.SUCCESS


def build_parser() -> argparse.ArgumentParser:
    """Build and return the application's argument parser.

    Constructing the parser is side-effect free, making it safe for tests and
    for future callers that want to embed the command-line interface.
    """

    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0-dev",
    )
    subparsers = parser.add_subparsers(
        dest="command",
        title="commands",
        required=True,
    )

    doctor = subparsers.add_parser(
        "doctor",
        help="report dependency and platform diagnostics",
        description="Report dependency and platform diagnostics.",
    )
    doctor.set_defaults(handler=_handle_doctor)

    inspect_command = subparsers.add_parser(
        "inspect",
        help="inspect a Windows cursor set",
        description="Inspect source cursor files and metadata without changing them.",
    )
    inspect_command.add_argument("input", type=Path, help="cursor set directory")
    inspect_command.set_defaults(handler=_handle_inspect)

    convert = subparsers.add_parser(
        "convert",
        help="convert one Windows cursor set",
        description="Convert one Windows cursor set into a Linux Xcursor theme.",
    )
    convert.add_argument("--input", type=Path, required=True, help="cursor set directory")
    convert.add_argument(
        "--name",
        help="display name (default: source folder name; does not rename the output folder)",
    )
    _add_output_argument(convert)
    convert.add_argument(
        "--overwrite",
        action="store_true",
        help="replace an existing destination only after staged validation",
    )
    convert.set_defaults(handler=_handle_convert)

    batch = subparsers.add_parser(
        "batch",
        help="convert all cursor sets under a directory",
        description=(
            "Convert Windows cursor sets to local themes, preserving source folder names."
        ),
    )
    batch.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="parent input directory (default: tweaks/cursors/windows)",
    )
    _add_output_argument(batch)
    batch.add_argument(
        "--overwrite",
        action="store_true",
        help="replace existing destinations only after each staged validation",
    )
    batch.set_defaults(handler=_handle_batch)

    resize = subparsers.add_parser(
        "resize",
        help="make an existing Linux cursor theme bigger or smaller",
        description="Resize every frame and hotspot in a generated Linux cursor theme.",
    )
    resize.add_argument("--input", type=Path, required=True, help="generated theme directory")
    dimensions = resize.add_mutually_exclusive_group(required=True)
    dimensions.add_argument(
        "--scale", type=_positive_scale, help="size multiplier (2 = double, 0.5 = half)",
    )
    dimensions.add_argument(
        "--size", type=_cursor_size,
        help="target largest nominal size in pixels per cursor (for example, 48 or 64)",
    )
    resize.add_argument(
        "--filter", choices=RESIZE_FILTERS, default="bilinear",
        help="bilinear for smooth artwork, nearest for crisp pixel art (default: bilinear)",
    )
    _add_output_argument(resize)
    resize.add_argument(
        "--overwrite", action="store_true",
        help="replace an existing theme, including resizing in place, after validation",
    )
    resize.set_defaults(handler=_handle_resize)

    validate = subparsers.add_parser(
        "validate",
        help="validate a generated Xcursor theme",
        description="Validate a generated Linux Xcursor theme.",
    )
    validate.add_argument("theme", type=Path, help="generated theme directory")
    validate.set_defaults(handler=_handle_validate)

    install = subparsers.add_parser(
        "install",
        help="install a validated theme for the current user",
        description="Install a validated theme without activating it.",
    )
    install.add_argument("theme", type=Path, help="generated theme directory")
    install.add_argument(
        "--destination",
        type=Path,
        help="user-local icon directory (default: $XDG_DATA_HOME/icons)",
    )
    install.add_argument(
        "--overwrite",
        action="store_true",
        help="replace an existing installation after validating the new copy",
    )
    install.set_defaults(handler=_handle_install)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, run the selected handler, and return an exit code."""

    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return int(args.handler(args))
    except KeyboardInterrupt:
        print("error: interrupted", file=sys.stderr)
        return int(ExitCode.INTERRUPTED)
    except Exception as exc:  # Defensive boundary; handlers should use diagnostics.
        print(f"error: unexpected failure: {exc}", file=sys.stderr)
        return int(ExitCode.INTERNAL_ERROR)


if __name__ == "__main__":
    raise SystemExit(main())
