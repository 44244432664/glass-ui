"""Side-effect-free shared contracts for cursor-theme operations."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum
from pathlib import Path
from types import MappingProxyType
from typing import Mapping


class ExitCode(IntEnum):
    """Process exit codes shared by all command handlers."""

    SUCCESS = 0
    FAILURE = 1
    USAGE_ERROR = 2
    NOT_IMPLEMENTED = 3
    INTERRUPTED = 130
    INTERNAL_ERROR = 70


class DiagnosticSeverity(str, Enum):
    """Severity attached to a user-facing diagnostic."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class CursorRole(str, Enum):
    """Normalized Windows cursor roles understood by the planned pipeline."""

    NORMAL = "normal"
    HELP = "help"
    WORKING = "working"
    BUSY = "busy"
    PRECISION = "precision"
    TEXT = "text"
    HANDWRITING = "handwriting"
    UNAVAILABLE = "unavailable"
    VERTICAL = "vertical"
    HORIZONTAL = "horizontal"
    DIAGONAL_1 = "diagonal1"
    DIAGONAL_2 = "diagonal2"
    MOVE = "move"
    ALTERNATE = "alternate"
    LINK = "link"
    PIN = "pin"
    PERSON = "person"


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """One structured informational, warning, or error message."""

    severity: DiagnosticSeverity
    code: str
    message: str
    path: Path | None = None
    hint: str | None = None

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValueError("diagnostic code must not be empty")
        if not self.message.strip():
            raise ValueError("diagnostic message must not be empty")

    def format(self) -> str:
        """Render the diagnostic consistently for command-line output."""

        location = f" [{self.path}]" if self.path is not None else ""
        hint = f" Hint: {self.hint}" if self.hint else ""
        return f"{self.severity.value}: {self.code}: {self.message}{location}{hint}"


@dataclass(frozen=True, slots=True)
class CursorFrame:
    """Metadata for one source or generated cursor image frame."""

    width: int
    height: int
    hotspot_x: int
    hotspot_y: int
    delay_ms: float = 0.0
    nominal_size: int | None = None
    sequence_index: int | None = None
    image_index: int = 0

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("cursor frame dimensions must be positive")
        if not 0 <= self.hotspot_x < self.width:
            raise ValueError("cursor frame hotspot_x must be within the image")
        if not 0 <= self.hotspot_y < self.height:
            raise ValueError("cursor frame hotspot_y must be within the image")
        if self.delay_ms < 0:
            raise ValueError("cursor frame delay must not be negative")
        if self.nominal_size is not None and self.nominal_size <= 0:
            raise ValueError("cursor frame nominal size must be positive")
        if self.sequence_index is not None and self.sequence_index < 0:
            raise ValueError("cursor frame sequence index must not be negative")
        if self.image_index < 0:
            raise ValueError("cursor frame image index must not be negative")


@dataclass(frozen=True, slots=True)
class CursorMetadata:
    """Inspected metadata for one Windows or Xcursor file."""

    source_path: Path
    format: str
    frames: tuple[CursorFrame, ...] = ()
    frame_count: int | None = None
    step_count: int | None = None
    playback_order: tuple[int, ...] = ()
    delays_ms: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        if not self.format.strip():
            raise ValueError("cursor format must not be empty")
        if self.frame_count is not None and self.frame_count < 0:
            raise ValueError("cursor frame count must not be negative")
        if self.step_count is not None and self.step_count < 0:
            raise ValueError("cursor step count must not be negative")
        if self.playback_order and self.step_count is not None:
            if len(self.playback_order) != self.step_count:
                raise ValueError("playback order length must equal cursor step count")
        if self.delays_ms and self.step_count is not None:
            if len(self.delays_ms) != self.step_count:
                raise ValueError("delay count must equal cursor step count")
        if any(delay < 0 for delay in self.delays_ms):
            raise ValueError("cursor playback delays must not be negative")
        if self.frame_count is not None and any(
            index < 0 or index >= self.frame_count for index in self.playback_order
        ):
            raise ValueError("playback order contains an invalid source frame index")


@dataclass(frozen=True, slots=True)
class CursorSet:
    """A discovered Windows cursor set and its normalized role assignments."""

    root: Path
    name: str
    cursor_files: tuple[Path, ...] = ()
    inf_path: Path | None = None
    roles: Mapping[CursorRole, Path] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("cursor set name must not be empty")
        object.__setattr__(self, "roles", MappingProxyType(dict(self.roles)))


@dataclass(frozen=True, slots=True)
class ConversionResult:
    """Structured result returned by one conversion operation."""

    source: Path
    output: Path | None
    success: bool
    converted_roles: tuple[CursorRole, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()

    @property
    def exit_code(self) -> ExitCode:
        """Return the conventional process result represented by this object."""

        return ExitCode.SUCCESS if self.success else ExitCode.FAILURE


@dataclass(frozen=True, slots=True)
class BatchSetResult:
    """One discovered set's identity, source accounting, and conversion result."""

    source: Path
    display_name: str
    theme_id: str
    source_count: int
    conversion: ConversionResult

    def __post_init__(self) -> None:
        if not self.display_name.strip():
            raise ValueError("batch set display name must not be empty")
        if not self.theme_id.strip():
            raise ValueError("batch set theme ID must not be empty")
        if self.source_count < 0:
            raise ValueError("batch set source count must not be negative")
        if self.conversion.source.resolve() != self.source.resolve():
            raise ValueError("batch set source must match its conversion result")

    @property
    def success(self) -> bool:
        return self.conversion.success


@dataclass(frozen=True, slots=True)
class BatchConversionResult:
    """Complete deterministic summary for one batch conversion request."""

    source: Path
    output: Path
    sets: tuple[BatchSetResult, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()

    @property
    def set_count(self) -> int:
        return len(self.sets)

    @property
    def source_count(self) -> int:
        return sum(item.source_count for item in self.sets)

    @property
    def success_count(self) -> int:
        return sum(item.success for item in self.sets)

    @property
    def failure_count(self) -> int:
        return self.set_count - self.success_count

    @property
    def converted_source_count(self) -> int:
        return sum(item.source_count for item in self.sets if item.success)

    @property
    def success(self) -> bool:
        has_errors = any(
            diagnostic.severity is DiagnosticSeverity.ERROR
            for diagnostic in self.diagnostics
        )
        return self.set_count > 0 and self.failure_count == 0 and not has_errors

    @property
    def exit_code(self) -> ExitCode:
        return ExitCode.SUCCESS if self.success else ExitCode.FAILURE
