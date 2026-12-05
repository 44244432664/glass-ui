# AGENTS.md — Glass UI for Ubuntu

Entry point for every coding agent (Codex, OpenCode, Claude Code, or a human acting
as one). It says what the project is, which files bind you, and in what order to
read them. Tools load this file automatically (see §8). The full rules live in
`AGENT/`.

## 1. Project in one paragraph

**Glass UI for Ubuntu**: a Caelestia-inspired "glass" look (frosted surfaces, capsule
dock/panel, rounded windows, short consistent animations) for **stock Ubuntu
GNOME Shell + Mutter**, built as user-space GNOME Shell extension(s) in GJS + St
CSS. The look changes; the way Ubuntu *works* does not. Performance, stability,
maintainability and rollback rank equal to visual quality.

- Target: Ubuntu 24.04 LTS, GNOME Shell 46, Wayland first (Xorg must not break).
- Reference hardware: Intel i5-8265U / UHD 620. **Unverified**: the auditor
  confirms the real environment before any implementation (see `AGENT/agents/auditor.md`).
- Source of intent: [`idea/ubuntu-caelestia-glass-ui-proposal.md`](idea/ubuntu-caelestia-glass-ui-proposal.md)
  (Vietnamese). It is a proposal, not a spec. Its numbers are starting points.

## 2. Precedence (highest wins)

1. The user's explicit instruction in the current conversation.
2. This file and `AGENT/rules/*`: **binding**.
3. Approved plans in `plan/` and task files in `tasks/`.
4. `docs/` (architecture, compatibility, decisions).
5. `idea/`: background and intent only.

If two sources conflict, follow the higher one and **say so** in your report.
If a rule blocks something the user clearly wants, ask; don't silently skip it
and don't silently break the rule.

## 3. Read order

| When | Read |
|---|---|
| Every session | this file, `AGENT/rules/01-scope.md`, `AGENT/rules/02-safety.md` |
| Before planning | `AGENT/rules/03-workflow.md`, `AGENT/agents/planner.md` |
| Before writing code | `AGENT/rules/04-code.md`, `AGENT/rules/05-performance.md` |
| Before claiming done | `AGENT/rules/06-testing.md`, `AGENT/agents/reviewer.md` |
| Your role | the matching file in `AGENT/agents/` |

Claude Code (via `CLAUDE.md`) and OpenCode (via `opencode.json`) already have all
six rule files in context. Other tools, such as Codex, must open them as listed above.

## 4. Folder map

| Folder | Holds | Who writes |
|---|---|---|
| `AGENT/` | **Source of truth** for rules, roles, templates | Change only with user approval |
| `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.claude/`, `.opencode/` | Tool wiring that points into `AGENT/` (§8) | Change only with user approval |
| `idea/` | Original proposal(s) | User only; agents never edit |
| `plan/` | Phase plans (`P-<nn>-<slug>.md`) | Planner; user approves |
| `tasks/` | Task cards (`T-<nnn>-<slug>.md`) | Planner creates; implementer updates status/log |
| `docs/` | Architecture, environment audit, compatibility, test plan, decisions | Any role, kept current |
| `src/` | All code: extension, scripts, tests | Implementer |
| `.venv/` | Python 3.12 venv for dev tooling only | Never commit; never use system pip |

Proposed `src/` layout (from the proposal, section 7; change it only through an approved plan):

```text
src/
├── extension/            # the GNOME Shell extension (one UUID, modular)
│   ├── metadata.json
│   ├── extension.js
│   ├── prefs.js
│   ├── stylesheet.css
│   ├── schemas/
│   └── lib/              # theme/ dock/ panel/ windows/ animations/ effects/ utils/
├── scripts/              # inspect-environment.sh, backup.sh, install.sh, rollback.sh, benchmark.sh
└── tests/
```

## 5. Roles and templates

| File | Role / use |
|---|---|
| `AGENT/agents/auditor.md` | Read-only environment audit (Phase 0, or after OS/GNOME updates) |
| `AGENT/agents/planner.md` | Writes plans and task cards; no code |
| `AGENT/agents/implementer.md` | One approved task at a time, in `src/` |
| `AGENT/agents/reviewer.md` | Gate from `review` to `done` |
| `AGENT/templates/plan.md`, `task.md`, `report.md` | Copy these; don't invent new formats |

One agent may play several roles, but a task's implementer doesn't sign off its own
task as reviewer. The user or a separate review pass does that.

## 6. Hard lines (summary; full text in `AGENT/rules/02-safety.md`)

- No `sudo`, no package installs, no edits under `/usr`, `/etc`, or any
  package-managed path. Never patch Mutter or replace the compositor.
- Do not change shortcuts, window buttons, dock behaviour, or workflow.
- Back up before touching the live session; every change must be revertible.
- Do not enable code in the user's live GNOME session without asking first.
- Never claim something works, looks right, or is fast unless you tested it.
  Say what you verified and what only the user can verify visually.

## 7. Project status

- Phase 0 (baseline & audit) has **not** started. `src/`, `plan/`, `tasks/`, `docs/` are empty.
- The folder is **not a git repository** yet. Proposing `git init` (with the user's
  OK) is the first task before any code is written.

## 8. How each tool finds these rules

| Tool | Auto-loads | Roles (subagents) |
|---|---|---|
| Codex | `AGENTS.md` (this file) | None. Read `AGENT/agents/<role>.md` when asked to act as that role |
| OpenCode | `AGENTS.md` + `AGENT/rules/*.md` (via `opencode.json` `instructions`) | `.opencode/agents/<role>.md` |
| Claude Code | `CLAUDE.md`, which imports this file and `AGENT/rules/*.md` | `.claude/agents/<role>.md` |
| Others that read `AGENTS.md` | `AGENTS.md` | None |

Maintenance rule: write content **only** in `AGENT/` and this file. The files in
`.claude/agents/` and `.opencode/agents/` are thin wrappers: tool-specific
frontmatter and a pointer to `AGENT/agents/<role>.md`. Adding a role means adding
all three files; adding a rule file means adding its `@import` line to `CLAUDE.md`
(OpenCode's glob picks it up by itself).
