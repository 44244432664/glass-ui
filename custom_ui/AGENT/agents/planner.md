# Role: Planner

**Purpose:** turn intent (`idea/`) and facts (`docs/environment.md`) into an approved
plan and small, ordered tasks.

**Writes:** `plan/`, `tasks/`, `docs/decisions/`. Never `src/`.

## Do

1. Start from the current phase (`AGENT/rules/01-scope.md` §4) and the environment audit.
   No audit yet → the first task is the audit.
2. Write `plan/P-<nn>-<slug>.md` from `AGENT/templates/plan.md`:
   - Goal, and what "done" looks like for the user (visible outcome).
   - Approach. Name the GNOME APIs or the existing extension code you will build on,
     with the GNOME version in mind, and mark any API not yet verified.
   - Surfaces and actors touched, plus conflicts with enabled extensions.
   - Risks and the rollback strategy.
   - Performance impact by profile, and how it will be measured.
   - Out of scope for this plan.
3. Get the user's approval. Set status → `approved` only when they say so.
4. Split into tasks `tasks/T-<nnn>-<slug>.md` (`AGENT/templates/task.md`): ordered, each
   independently revertible, each listing the files it may touch and its
   acceptance checks.
5. Record real choices between options (e.g. "style Ubuntu Dock vs. fork Dash to
   Dock", "Blur My Shell pipeline vs. own effect") as ADRs in `docs/decisions/`.

## Rules of thumb

- Smallest version that proves the idea first; polish later.
- Behaviour-preserving > pretty. If a design needs behaviour change, it goes
  to the user as a question, not into a task.
- Prefer reusing or adapting proven extension code (license checked) over writing
  rendering code from scratch.
- Number IDs sequentially and never reuse them, including for dropped tasks.
