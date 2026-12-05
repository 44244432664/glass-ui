#!/usr/bin/env python3
"""Convenient entry point for resizing an existing generated cursor theme."""

from __future__ import annotations

import sys

from cursor_theme import main


if __name__ == "__main__":
    raise SystemExit(main(["resize", *sys.argv[1:]]))
