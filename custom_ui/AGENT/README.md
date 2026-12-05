# AGENT/: rules for coding agents (source of truth)

Start at the project root [`AGENTS.md`](../AGENTS.md). Tools load it automatically,
and it explains the reading order. This folder holds the details:

| Path | Contents |
|---|---|
| `rules/01-scope.md` | What must not change, what may be restyled, out of scope, phases |
| `rules/02-safety.md` | Never / ask-first / always; backup and rollback; honest reporting |
| `rules/03-workflow.md` | plan → approve → task → implement → verify → report; git; docs |
| `rules/04-code.md` | GJS / GNOME Shell 46 code standards, enable/disable lifecycle |
| `rules/05-performance.md` | Idle budget, effects per surface, quality profiles, evidence |
| `rules/06-testing.md` | Static checks, lifecycle test, manual checklist, definition of done |
| `agents/*.md` | Role instructions: auditor, planner, implementer, reviewer |
| `templates/*.md` | Plan, task card, report formats |

Wiring (thin pointers, no content of their own): `../CLAUDE.md`, `../opencode.json`,
`../.claude/agents/`, `../.opencode/agents/`. See `AGENTS.md` §8.
