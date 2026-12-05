"""Validated Windows-role to Linux Xcursor naming and fallback resolution."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from .models import CursorRole, CursorSet, Diagnostic, DiagnosticSeverity


class MappingError(ValueError):
    """Raised when cursor mapping configuration is malformed or unsafe."""


@dataclass(frozen=True, slots=True)
class RoleMapping:
    """Canonical Xcursor name, aliases, and filename hints for one role."""

    canonical: str
    aliases: tuple[str, ...]
    filename_stems: tuple[str, ...]
    custom: bool = False


@dataclass(frozen=True, slots=True)
class MappingConfig:
    """Immutable, validated role-mapping configuration."""

    schema_version: int
    roles: Mapping[CursorRole, RoleMapping]

    def __post_init__(self) -> None:
        object.__setattr__(self, "roles", MappingProxyType(dict(self.roles)))


@dataclass(frozen=True, slots=True)
class RoleResolution:
    """Resolved source path and provenance for each available cursor role."""

    roles: Mapping[CursorRole, Path]
    sources: Mapping[CursorRole, str]
    diagnostics: tuple[Diagnostic, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "roles", MappingProxyType(dict(self.roles)))
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))


@dataclass(frozen=True, slots=True)
class AliasPlan:
    """Canonical output sources and alias-to-canonical relationships."""

    canonical_sources: Mapping[str, Path]
    aliases: Mapping[str, str]
    custom_names: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "canonical_sources", MappingProxyType(dict(self.canonical_sources)))
        object.__setattr__(self, "aliases", MappingProxyType(dict(self.aliases)))


_SAFE_CURSOR_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
_DEFAULT_MAPPING_PATH = Path(__file__).resolve().parents[1] / "cursor-map.json"


def _normalize_stem(value: str) -> str:
    return "".join(character for character in value.casefold() if character.isalnum())


def _require_string_list(value: object, context: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise MappingError(f"{context} must be a list of strings")
    return tuple(value)


def validate_mapping(config: MappingConfig) -> None:
    """Reject missing roles, name conflicts, unsafe names, and stem ambiguity."""

    expected = set(CursorRole)
    actual = set(config.roles)
    if actual != expected:
        missing = sorted(role.value for role in expected - actual)
        extra = sorted(role.value for role in actual - expected)
        details: list[str] = []
        if missing:
            details.append("missing roles: " + ", ".join(missing))
        if extra:
            details.append("unexpected roles: " + ", ".join(extra))
        raise MappingError("mapping must define every CursorRole; " + "; ".join(details))

    name_owners: dict[str, CursorRole] = {}
    stem_owners: dict[str, CursorRole] = {}
    for role, role_mapping in config.roles.items():
        names = (role_mapping.canonical, *role_mapping.aliases)
        if len(set(names)) != len(names):
            raise MappingError(f"role {role.value} contains duplicate canonical/alias names")
        for name in names:
            if not _SAFE_CURSOR_NAME.fullmatch(name) or name in {".", ".."}:
                raise MappingError(f"unsafe Xcursor filename for role {role.value}: {name!r}")
            normalized_name = name.casefold()
            owner = name_owners.get(normalized_name)
            if owner is not None and owner != role:
                raise MappingError(
                    f"Xcursor name conflict: {name!r} belongs to both {owner.value} and {role.value}"
                )
            name_owners[normalized_name] = role

        if not role_mapping.filename_stems:
            raise MappingError(f"role {role.value} must define at least one filename stem")
        local_stems: set[str] = set()
        for stem in role_mapping.filename_stems:
            if not stem or "/" in stem or "\\" in stem or "\x00" in stem:
                raise MappingError(f"unsafe filename stem for role {role.value}: {stem!r}")
            normalized_stem = _normalize_stem(stem)
            if not normalized_stem:
                raise MappingError(f"empty normalized filename stem for role {role.value}: {stem!r}")
            if normalized_stem in local_stems:
                raise MappingError(f"duplicate filename stem for role {role.value}: {stem!r}")
            local_stems.add(normalized_stem)
            owner = stem_owners.get(normalized_stem)
            if owner is not None and owner != role:
                raise MappingError(
                    f"filename stem conflict: {stem!r} belongs to both {owner.value} and {role.value}"
                )
            stem_owners[normalized_stem] = role


def load_mapping(path: str | os.PathLike[str] | None = None) -> MappingConfig:
    """Load and validate mapping JSON, defaulting to ``scripts/cursor-map.json``."""

    mapping_path = Path(path).expanduser() if path is not None else _DEFAULT_MAPPING_PATH
    try:
        raw = json.loads(mapping_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise MappingError(f"could not load cursor mapping {mapping_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise MappingError("mapping root must be a JSON object")
    if raw.get("schema_version") != 1:
        raise MappingError(f"unsupported cursor mapping schema_version: {raw.get('schema_version')!r}")
    raw_roles = raw.get("roles")
    if not isinstance(raw_roles, dict):
        raise MappingError("mapping roles must be a JSON object")

    roles: dict[CursorRole, RoleMapping] = {}
    for raw_role, raw_mapping in raw_roles.items():
        try:
            role = CursorRole(raw_role)
        except (TypeError, ValueError) as exc:
            raise MappingError(f"unknown cursor role in mapping: {raw_role!r}") from exc
        if not isinstance(raw_mapping, dict):
            raise MappingError(f"mapping for role {role.value} must be a JSON object")
        canonical = raw_mapping.get("canonical")
        custom = raw_mapping.get("custom", False)
        if not isinstance(canonical, str):
            raise MappingError(f"canonical name for role {role.value} must be a string")
        if not isinstance(custom, bool):
            raise MappingError(f"custom flag for role {role.value} must be boolean")
        roles[role] = RoleMapping(
            canonical=canonical,
            aliases=_require_string_list(raw_mapping.get("aliases"), f"aliases for {role.value}"),
            filename_stems=_require_string_list(
                raw_mapping.get("filename_stems"), f"filename_stems for {role.value}"
            ),
            custom=custom,
        )

    config = MappingConfig(schema_version=1, roles=roles)
    validate_mapping(config)
    return config


def _diagnostic(
    severity: DiagnosticSeverity,
    code: str,
    message: str,
    path: Path | None = None,
) -> Diagnostic:
    return Diagnostic(severity=severity, code=code, message=message, path=path)


def resolve_roles(
    cursor_set: CursorSet,
    config: MappingConfig,
    inf_roles: Mapping[object, Path] | None = None,
) -> RoleResolution:
    """Resolve roles with INF mappings first and filename stems as fallback."""

    diagnostics: list[Diagnostic] = []
    resolved: dict[CursorRole, Path] = {}
    sources: dict[CursorRole, str] = {}
    known_files = {path.resolve() for path in cursor_set.cursor_files}

    supplied_inf_roles = cursor_set.roles if inf_roles is None else inf_roles
    for raw_role, raw_path in supplied_inf_roles.items():
        if not isinstance(raw_role, CursorRole):
            diagnostics.append(
                _diagnostic(
                    DiagnosticSeverity.WARNING,
                    "UNKNOWN_INF_ROLE",
                    f"ignored unsupported INF role: {raw_role!r}",
                )
            )
            continue
        path = Path(raw_path).resolve()
        if path not in known_files:
            diagnostics.append(
                _diagnostic(
                    DiagnosticSeverity.ERROR,
                    "INF_SOURCE_NOT_DISCOVERED",
                    f"INF role {raw_role.value} references a file outside the discovered set",
                    path,
                )
            )
            continue
        resolved[raw_role] = path
        sources[raw_role] = "inf"

    stem_roles: dict[str, CursorRole] = {}
    for role, role_mapping in config.roles.items():
        for stem in role_mapping.filename_stems:
            stem_roles[_normalize_stem(stem)] = role

    candidates: dict[CursorRole, list[Path]] = {}
    for cursor_file in cursor_set.cursor_files:
        path = cursor_file.resolve()
        role = stem_roles.get(_normalize_stem(path.stem))
        if role is None:
            diagnostics.append(
                _diagnostic(
                    DiagnosticSeverity.WARNING,
                    "UNKNOWN_CURSOR_FILE",
                    "filename does not match a configured Windows cursor role",
                    path,
                )
            )
            continue
        candidates.setdefault(role, []).append(path)

    for role in CursorRole:
        role_candidates = sorted(
            set(candidates.get(role, [])), key=lambda path: (path.name.casefold(), path.name)
        )
        if role in resolved:
            ignored = [path for path in role_candidates if path != resolved[role]]
            if ignored:
                diagnostics.append(
                    _diagnostic(
                        DiagnosticSeverity.INFO,
                        "INF_PRECEDENCE",
                        f"INF assignment for {role.value} takes precedence over filename fallback(s): "
                        + ", ".join(path.name for path in ignored),
                        resolved[role],
                    )
                )
            continue
        if len(role_candidates) == 1:
            selected = role_candidates[0]
            resolved[role] = selected
            sources[role] = "filename"
            diagnostics.append(
                _diagnostic(
                    DiagnosticSeverity.WARNING,
                    "FILENAME_FALLBACK",
                    f"assigned role {role.value} from its filename because no INF assignment was available",
                    selected,
                )
            )
        elif len(role_candidates) > 1:
            diagnostics.append(
                _diagnostic(
                    DiagnosticSeverity.ERROR,
                    "AMBIGUOUS_FILENAME_ROLE",
                    f"multiple files match role {role.value}: "
                    + ", ".join(path.name for path in role_candidates),
                    cursor_set.root,
                )
            )

    for role in CursorRole:
        if role not in resolved:
            diagnostics.append(
                _diagnostic(
                    DiagnosticSeverity.WARNING,
                    "MISSING_ROLE",
                    f"no source cursor was resolved for role {role.value}",
                    cursor_set.root,
                )
            )

    return RoleResolution(roles=resolved, sources=sources, diagnostics=tuple(diagnostics))


def build_alias_plan(
    resolved_roles: Mapping[CursorRole, Path],
    config: MappingConfig,
) -> AliasPlan:
    """Build canonical outputs and alias links for currently resolved roles."""

    validate_mapping(config)
    canonical_sources: dict[str, Path] = {}
    aliases: dict[str, str] = {}
    custom_names: list[str] = []
    for role in CursorRole:
        if role not in resolved_roles:
            continue
        role_mapping = config.roles[role]
        canonical_sources[role_mapping.canonical] = Path(resolved_roles[role]).resolve()
        aliases.update({alias: role_mapping.canonical for alias in role_mapping.aliases})
        if role_mapping.custom:
            custom_names.append(role_mapping.canonical)
    return AliasPlan(
        canonical_sources=canonical_sources,
        aliases=aliases,
        custom_names=tuple(custom_names),
    )
