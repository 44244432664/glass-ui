# ADR-001: Restyle the existing Ubuntu Dock instead of replacing it

- Status: accepted (user, 2026-12-03)
- Phase: 1

## Context
Ubuntu Dock v90 (Dash to Dock based) is the user's only dock: bottom, autohide +
intellihide, multi-monitor. Rule 01 §1 protects every dock behaviour. With
`transparency-mode` DEFAULT and `apply-custom-theme` false, it takes its background
from theme CSS.

## Options
1. **Style Ubuntu Dock from our extension (CSS first).** Chosen.
2. Fork Dash to Dock and disable Ubuntu Dock: full control, but we would maintain a dock
   and merge upstream fixes forever.
3. Write our own dock: large scope, high behaviour risk.

## Decision
Option 1. The dock module only contributes CSS through ThemeManager. It does not call
Ubuntu Dock code and does not change its gsettings. All selectors live in
`lib/compat/selectors.js`.

## Consequences
- Ubuntu keeps shipping dock fixes; dock behaviour cannot regress through us.
- Visual control is limited to what CSS can reach. Anything needing actor changes gets its own ADR.
- Ubuntu Dock copies the top border to the left side inline, so our border must be uniform.
- If Ubuntu Dock is disabled or its classes change, the compat health check turns our
  dock module off and the dock looks stock.
