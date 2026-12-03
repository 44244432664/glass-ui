# ADR-003: Licence undecided; private repo; tracked reuse

- Status: accepted (user, 2026-12-03). Licence itself is **open**.
- Phase: all

## Context
The best reference code (Blur My Shell, Rounded Window Corners Reborn, Burn My Windows,
Dash to Dock) is GPL. The user wants a private, personal-use project for now.

## Decision
- The repo stays private: no remote, no push.
- Adapting GPL code is allowed for personal use, but every copied or adapted piece is
  recorded in `docs/third-party.md` (source, version/commit, licence, files).
- Prefer reading reference code for patterns and writing our own when the code is small.

## Consequences
- If the project is ever published, it must be under a GPL-compatible licence
  (likely GPL-3.0-or-later) if it contains any GPL-derived code. `docs/third-party.md` is the list to check.
- Revisit this ADR before any publishing.
