# Rule 03 — Workflow

## 1. The loop

```
idea/  ──►  plan/P-nn  ──(user approves)──►  tasks/T-nnn  ──►  src/  ──►  verify  ──►  report
                                                    ▲                               │
                                                    └──────── findings / regressions ┘
```

1. **Plan.** Planner writes `plan/P-<nn>-<slug>.md` from `AGENT/templates/plan.md`
   (one per roadmap phase, or per large feature). Status `draft`.
2. **Approve.** The user approves the plan (status → `approved`). No code before that.
   Small fixes inside an approved plan don't need a new plan.
3. **Break down.** Planner creates task cards `tasks/T-<nnn>-<slug>.md` from
   `AGENT/templates/task.md`. One task = one reviewable, revertible change, ideally ≤ ~300
   changed lines and one module.
4. **Implement.** Implementer takes **one** task at a time: status `in-progress`,
   works only on the files it lists, and appends to its log.
5. **Verify.** Run everything in `AGENT/rules/06-testing.md` that applies. Write a manual
   checklist for what only the user can check.
6. **Report.** Fill in the report section of the task (`AGENT/templates/report.md`).
   Status → `review`. The reviewer, or the user, moves it to `done` or back.

## 2. Status values

`draft` → `approved` → `in-progress` → `review` → `done`
Also: `blocked` (say on what) and `dropped` (say why).

## 3. Before editing code, state

- Which task you are on, and the files you will touch.
- Risks: what could break in the shell, and for which users/setups.
- Backup and rollback steps (see `AGENT/rules/02-safety.md`).

If the change turns out bigger than the task, stop, update the task (or split it),
and say so. Don't let scope creep in silently.

## 4. Git (once the repo exists)

- Never commit on the default branch directly once there's history worth protecting;
  branch per phase or task: `phase-1/dock-capsule`, `fix/T-014-hover-hitbox`.
- One task ≈ one commit (or a few small ones). Message: `T-014: dock hover without hitbox shift`.
- Commit only when the user asks, or when an approved plan says the agent may commit.
- Don't push, open PRs, or rewrite history without being asked.

## 5. Docs stay current

Update these in the same change that makes them wrong:

| File | Contents |
|---|---|
| `docs/environment.md` | Audit output: OS, GNOME, session, GPU, displays, scaling, enabled extensions |
| `docs/architecture.md` | Modules, ownership, lifecycle, how tokens flow |
| `docs/compatibility.md` | Per-app / per-toolkit / per-GNOME-version findings and known limits |
| `docs/test-plan.md` | Manual + automated test list, benchmark scenarios |
| `docs/benchmarks/` | Dated benchmark results (baseline vs. change) |
| `docs/decisions/ADR-<nnn>-<slug>.md` | Decisions with alternatives and trade-offs |
| `docs/third-party.md` | Any reused code: source, version, license |

## 6. Language

Write rules, plans, tasks, code, and comments in **English**. User-facing
explanations may follow the user's language. The original proposal is in Vietnamese;
quote it as needed.
