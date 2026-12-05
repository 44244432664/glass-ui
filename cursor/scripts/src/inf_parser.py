"""Safe, data-only parsing of Windows cursor-theme INF files."""

from __future__ import annotations

import codecs
import csv
import ntpath
import os
import re
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from types import MappingProxyType
from typing import Mapping

from .models import CursorRole


class InfError(ValueError):
    """Base class for actionable INF parsing failures."""


class InfEncodingError(InfError):
    """Raised when an INF cannot be decoded safely."""


class InfParseError(InfError):
    """Raised when decoded INF structure is invalid or ambiguous."""


class InfVariableError(InfParseError):
    """Raised for missing or cyclic `%variable%` substitutions."""


class InfPathError(InfParseError):
    """Raised when a cursor reference is unsafe or invalid."""


@dataclass(frozen=True, slots=True)
class ParsedInf:
    """Theme name, variables, and normalized cursor roles from one INF."""

    source_path: Path
    scheme_name: str
    variables: Mapping[str, str]
    roles: Mapping[CursorRole, Path]
    used_strings_fallback: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "variables", MappingProxyType(dict(self.variables)))
        object.__setattr__(self, "roles", MappingProxyType(dict(self.roles)))


_VARIABLE_PATTERN = re.compile(r"%([^%]+)%")
_CURSOR_EXTENSIONS = frozenset({".ani", ".cur"})

_REGISTRY_ROLES = {
    "appstarting": CursorRole.WORKING,
    "arrow": CursorRole.NORMAL,
    "crosshair": CursorRole.PRECISION,
    "precisionhair": CursorRole.PRECISION,
    "hand": CursorRole.LINK,
    "help": CursorRole.HELP,
    "ibeam": CursorRole.TEXT,
    "no": CursorRole.UNAVAILABLE,
    "nwpen": CursorRole.HANDWRITING,
    "sizeall": CursorRole.MOVE,
    "sizenesw": CursorRole.DIAGONAL_2,
    "sizens": CursorRole.VERTICAL,
    "sizenwse": CursorRole.DIAGONAL_1,
    "sizewe": CursorRole.HORIZONTAL,
    "uparrow": CursorRole.ALTERNATE,
    "wait": CursorRole.BUSY,
    "pin": CursorRole.PIN,
    "person": CursorRole.PERSON,
}

_STRING_ROLES = {
    "pointer": CursorRole.NORMAL,
    "help": CursorRole.HELP,
    "working": CursorRole.WORKING,
    "busy": CursorRole.BUSY,
    "precision": CursorRole.PRECISION,
    "text": CursorRole.TEXT,
    "hand": CursorRole.HANDWRITING,
    "unavailable": CursorRole.UNAVAILABLE,
    "vert": CursorRole.VERTICAL,
    "horz": CursorRole.HORIZONTAL,
    "dgn1": CursorRole.DIAGONAL_1,
    "dgn2": CursorRole.DIAGONAL_2,
    "move": CursorRole.MOVE,
    "alternate": CursorRole.ALTERNATE,
    "link": CursorRole.LINK,
    "pin": CursorRole.PIN,
    "person": CursorRole.PERSON,
}


def _decode_utf16_without_bom(data: bytes) -> str | None:
    if len(data) < 4:
        return None
    even_nuls = data[0::2].count(0)
    odd_nuls = data[1::2].count(0)
    pairs = len(data) // 2
    try:
        if odd_nuls / pairs > 0.3:
            return data.decode("utf-16-le")
        if even_nuls / pairs > 0.3:
            return data.decode("utf-16-be")
    except UnicodeDecodeError as exc:
        raise InfEncodingError(f"invalid UTF-16 INF data: {exc}") from exc
    return None


def read_inf_text(path: str | os.PathLike[str]) -> str:
    """Decode an INF using supported Windows and Unicode encodings.

    Supported inputs are UTF-8 (with or without BOM), UTF-16 LE/BE (BOM or
    detectable NUL layout), GB18030, and Windows-1252. Decoding is strict and
    never replaces invalid bytes silently.
    """

    inf_path = Path(path).expanduser()
    if not inf_path.exists():
        raise FileNotFoundError(
            f"INF file not found: {inf_path}; use filename-based role fallback when no INF exists"
        )
    if not inf_path.is_file():
        raise InfParseError(f"INF path is not a regular file: {inf_path}")
    data = inf_path.read_bytes()

    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError as exc:
            raise InfEncodingError(f"invalid BOM-marked UTF-16 INF {inf_path}: {exc}") from exc
    if data.startswith(codecs.BOM_UTF8):
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise InfEncodingError(f"invalid BOM-marked UTF-8 INF {inf_path}: {exc}") from exc

    utf16_text = _decode_utf16_without_bom(data)
    if utf16_text is not None:
        return utf16_text

    errors: list[str] = []
    for encoding in ("utf-8", "gb18030", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError as exc:
            errors.append(f"{encoding}: {exc}")
    raise InfEncodingError(
        f"unsupported or invalid INF encoding for {inf_path}; tried UTF-8, UTF-16, "
        f"GB18030, and Windows-1252. Use filename-based role fallback. "
        + " | ".join(errors)
    )


def _unquote(value: str) -> str:
    stripped = value.strip()
    if len(stripped) >= 2 and stripped[0] == stripped[-1] == '"':
        return stripped[1:-1]
    return stripped


def resolve_inf_variables(
    value: str,
    variables: Mapping[str, str],
    *,
    allow_system_tokens: bool = False,
) -> str:
    """Resolve case-insensitive `%name%` substitutions recursively.

    Numeric Windows directory IDs such as `%10%` may be retained internally by
    setting ``allow_system_tokens``. Missing variables and cycles are errors.
    """

    normalized = {key.casefold(): _unquote(item) for key, item in variables.items()}

    def expand(text: str, stack: tuple[str, ...]) -> str:
        def replace(match: re.Match[str]) -> str:
            original_name = match.group(1)
            key = original_name.casefold()
            if allow_system_tokens and original_name.isdecimal():
                return match.group(0)
            if key not in normalized:
                raise InfVariableError(f"undefined INF variable: %{original_name}%")
            if key in stack:
                chain = " -> ".join((*stack, key))
                raise InfVariableError(f"cyclic INF variable reference: {chain}")
            return expand(normalized[key], (*stack, key))

        return _VARIABLE_PATTERN.sub(replace, text)

    return expand(_unquote(value), ())


def resolve_source_path(
    input_folder: str | os.PathLike[str],
    reference: str,
) -> Path:
    """Resolve a Windows relative path safely inside *input_folder*.

    Components are matched case-insensitively to reflect Windows behavior.
    Absolute paths, parent traversal, symlinks, ambiguous case-only duplicates,
    missing files, and non-file targets are rejected.
    """

    root = Path(input_folder).expanduser()
    if not root.exists() or not root.is_dir():
        raise InfPathError(f"cursor input folder is missing or not a directory: {root}")
    root = root.resolve()

    cleaned = _unquote(reference)
    if not cleaned:
        raise InfPathError("cursor source reference is empty")
    windows_path = PureWindowsPath(cleaned)
    if windows_path.is_absolute() or windows_path.drive or windows_path.root:
        raise InfPathError(f"absolute cursor source path is not allowed: {reference}")

    current = root
    for component in windows_path.parts:
        if component in ("", "."):
            continue
        if component == "..":
            raise InfPathError(f"cursor source path escapes the input folder: {reference}")
        if not current.is_dir():
            raise FileNotFoundError(f"cursor source path does not exist: {reference}")
        matches = [child for child in current.iterdir() if child.name.casefold() == component.casefold()]
        if not matches:
            raise FileNotFoundError(f"cursor source file not found in {root}: {reference}")
        if len(matches) > 1:
            raise InfPathError(f"ambiguous case-insensitive cursor source path: {reference}")
        current = matches[0]
        if current.is_symlink():
            raise InfPathError(f"symlink cursor source is not allowed: {current}")

    resolved = current.resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise InfPathError(f"cursor source path escapes the input folder: {reference}") from exc
    if not resolved.is_file():
        raise InfPathError(f"cursor source path is not a regular file: {resolved}")
    return resolved


def _parse_sections(text: str, source: Path) -> dict[str, tuple[str, list[tuple[int, str]]]]:
    sections: dict[str, tuple[str, list[tuple[int, str]]]] = {}
    current_key: str | None = None
    for line_number, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") or line.endswith("]"):
            if not (line.startswith("[") and line.endswith("]") and len(line) > 2):
                raise InfParseError(f"{source}:{line_number}: malformed section header: {line}")
            section_name = line[1:-1].strip()
            current_key = section_name.casefold()
            if current_key in sections:
                raise InfParseError(f"{source}:{line_number}: duplicate section: {section_name}")
            sections[current_key] = (section_name, [])
            continue
        if current_key is None:
            raise InfParseError(f"{source}:{line_number}: content appears before any section")
        sections[current_key][1].append((line_number, line))
    if not sections:
        raise InfParseError(f"{source}: no INF sections found")
    return sections


def _parse_assignments(
    section: tuple[str, list[tuple[int, str]]] | None,
    source: Path,
) -> dict[str, str]:
    if section is None:
        return {}
    section_name, lines = section
    assignments: dict[str, str] = {}
    for line_number, line in lines:
        if "=" not in line:
            raise InfParseError(
                f"{source}:{line_number}: expected key=value in [{section_name}]"
            )
        key, value = line.split("=", 1)
        normalized = key.strip().casefold()
        if not normalized:
            raise InfParseError(f"{source}:{line_number}: empty assignment key")
        if normalized in assignments:
            raise InfParseError(
                f"{source}:{line_number}: duplicate assignment in [{section_name}]: {key.strip()}"
            )
        assignments[normalized] = _unquote(value)
    return assignments


def _registry_sections(
    sections: Mapping[str, tuple[str, list[tuple[int, str]]]],
    defaults: Mapping[str, str],
) -> tuple[tuple[str, list[tuple[int, str]]], ...]:
    add_reg = defaults.get("addreg")
    if add_reg:
        names = [name.strip().casefold() for name in add_reg.split(",") if name.strip()]
        missing = [name for name in names if name not in sections]
        if missing:
            raise InfParseError(f"AddReg references missing section(s): {', '.join(missing)}")
        return tuple(sections[name] for name in names)
    if "wreg" in sections:
        return (sections["wreg"],)
    return ()


def _record_role_reference(
    references: dict[CursorRole, str],
    role: CursorRole,
    reference: str,
    context: str,
) -> None:
    existing = references.get(role)
    if existing is not None and existing.casefold() != reference.casefold():
        raise InfParseError(
            f"conflicting duplicate assignment for role {role.value}: "
            f"{existing!r} versus {reference!r} ({context})"
        )
    references[role] = reference


def _parse_registry_roles(
    registry_sections: tuple[tuple[str, list[tuple[int, str]]], ...],
    variables: Mapping[str, str],
    source: Path,
) -> dict[CursorRole, str]:
    references: dict[CursorRole, str] = {}
    for section_name, lines in registry_sections:
        for line_number, line in lines:
            try:
                fields = next(csv.reader([line], skipinitialspace=True, strict=True))
            except csv.Error as exc:
                raise InfParseError(
                    f"{source}:{line_number}: malformed registry CSV in [{section_name}]: {exc}"
                ) from exc
            if len(fields) < 5:
                raise InfParseError(
                    f"{source}:{line_number}: registry entry has fewer than five fields"
                )
            registry_path = fields[1].strip().replace("/", "\\").casefold()
            if registry_path != "control panel\\cursors":
                continue
            role = _REGISTRY_ROLES.get(fields[2].strip().casefold())
            if role is None:
                continue
            expanded = resolve_inf_variables(
                fields[-1], variables, allow_system_tokens=True
            )
            basename = ntpath.basename(expanded)
            if not basename or _VARIABLE_PATTERN.search(basename):
                raise InfVariableError(
                    f"{source}:{line_number}: cursor filename did not resolve: {fields[-1]}"
                )
            _record_role_reference(
                references, role, basename, f"{section_name}:{line_number}"
            )
    return references


def parse_inf(path: str | os.PathLike[str]) -> ParsedInf:
    """Parse a Windows cursor INF without executing any of its instructions."""

    source = Path(path).expanduser()
    text = read_inf_text(source)
    source = source.resolve()
    sections = _parse_sections(text, source)
    variables = _parse_assignments(sections.get("strings"), source)
    defaults = _parse_assignments(sections.get("defaultinstall"), source)

    references = _parse_registry_roles(
        _registry_sections(sections, defaults), variables, source
    )
    used_strings_fallback = False
    for variable_name, role in _STRING_ROLES.items():
        if role in references or variable_name not in variables:
            continue
        reference = resolve_inf_variables(variables[variable_name], variables)
        _record_role_reference(references, role, reference, f"Strings:{variable_name}")
        used_strings_fallback = True

    if not references:
        raise InfParseError(
            f"{source}: no supported cursor role assignments found; "
            "use filename-based role fallback"
        )

    resolved_roles: dict[CursorRole, Path] = {}
    for role, reference in references.items():
        resolved = resolve_source_path(source.parent, reference)
        if resolved.suffix.casefold() not in _CURSOR_EXTENSIONS:
            raise InfPathError(f"role {role.value} does not reference an .ani/.cur file: {resolved}")
        resolved_roles[role] = resolved

    scheme_name = source.parent.name
    if "scheme_name" in variables:
        scheme_name = resolve_inf_variables(variables["scheme_name"], variables).strip()
    if not scheme_name:
        raise InfParseError(f"{source}: cursor scheme name is empty")

    return ParsedInf(
        source_path=source,
        scheme_name=scheme_name,
        variables=variables,
        roles=resolved_roles,
        used_strings_fallback=used_strings_fallback,
    )
