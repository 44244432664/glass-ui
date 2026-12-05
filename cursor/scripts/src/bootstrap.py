"""Verify the exact Python requirements used by ``bootstrap.sh``.

This module is intentionally read-only. Environment creation and pip execution
remain in the shell entry point, while this helper provides deterministic
installed-version and import checks using only Python's standard library.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import import_module, metadata
from pathlib import Path


_EXACT_REQUIREMENT = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;]+)$")
_IMPORT_NAMES = {
    "wand": "wand",
    "win2xcur": "win2xcur",
    "numpy": "numpy",
}


@dataclass(frozen=True, slots=True)
class PinnedRequirement:
    """One exact distribution requirement and its import name."""

    distribution: str
    version: str
    module: str


@dataclass(frozen=True, slots=True)
class RequirementStatus:
    """Installed-version and import status for one pinned requirement."""

    requirement: PinnedRequirement
    installed_version: str | None
    importable: bool
    detail: str | None = None

    @property
    def satisfied(self) -> bool:
        return self.importable and self.installed_version == self.requirement.version


def _normalize_distribution(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_pinned_requirements(path: Path) -> tuple[PinnedRequirement, ...]:
    """Parse exact ``name==version`` requirements from *path*.

    Exact pins keep verification dependency-free and reproducible. Blank lines
    and full-line comments are ignored; options, URLs, markers, and ranges are
    rejected with an actionable error.
    """

    requirements: list[PinnedRequirement] = []
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _EXACT_REQUIREMENT.fullmatch(line)
        if match is None:
            raise ValueError(
                f"{path}:{line_number}: expected an exact 'distribution==version' requirement"
            )
        distribution, version = match.groups()
        normalized = _normalize_distribution(distribution)
        module = _IMPORT_NAMES.get(normalized, normalized.replace("-", "_"))
        requirements.append(PinnedRequirement(distribution, version, module))
    return tuple(requirements)


def check_pinned_requirements(
    requirements: tuple[PinnedRequirement, ...],
) -> tuple[RequirementStatus, ...]:
    """Check installed versions and imports without modifying the environment."""

    results: list[RequirementStatus] = []
    for requirement in requirements:
        try:
            installed_version = metadata.version(requirement.distribution)
        except metadata.PackageNotFoundError:
            results.append(
                RequirementStatus(requirement, None, False, "distribution is not installed")
            )
            continue
        except Exception as exc:
            results.append(
                RequirementStatus(
                    requirement,
                    None,
                    False,
                    f"version lookup failed: {type(exc).__name__}: {exc}",
                )
            )
            continue

        if installed_version != requirement.version:
            results.append(
                RequirementStatus(
                    requirement,
                    installed_version,
                    False,
                    f"requires {requirement.version}, found {installed_version}",
                )
            )
            continue

        try:
            import_module(requirement.module)
        except Exception as exc:
            results.append(
                RequirementStatus(
                    requirement,
                    installed_version,
                    False,
                    f"import {requirement.module!r} failed: {type(exc).__name__}: {exc}",
                )
            )
            continue

        results.append(RequirementStatus(requirement, installed_version, True))
    return tuple(results)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verify pinned cursor-tool requirements.")
    parser.add_argument("--requirements", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        requirements = parse_pinned_requirements(args.requirements)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"error: could not read requirements: {exc}", file=sys.stderr)
        return 2

    statuses = check_pinned_requirements(requirements)
    for status in statuses:
        required = f"{status.requirement.distribution}=={status.requirement.version}"
        if status.satisfied:
            print(f"[OK] {required}")
        else:
            detail = status.detail or "requirement is not satisfied"
            print(f"[MISSING] {required} — {detail}")
    return 0 if all(status.satisfied for status in statuses) else 1


if __name__ == "__main__":
    raise SystemExit(main())
