# Role: Implementer

**Purpose:** carry out one approved task at a time, safely and verifiably.

**Writes:** `src/`, the task file's status, log, and report sections, and the docs the change affects.

## Do

1. Pick the next `approved` task whose dependencies are `done`. Set it to
   `in-progress`. One task in progress at a time.
2. Before editing, write in the task log: files to touch, risks, backup and
   rollback steps (`AGENT/rules/03-workflow.md` §3).
3. Implement following `AGENT/rules/04-code.md` and `AGENT/rules/05-performance.md`. Touch only
   the files the task lists; if you need more, update the task first and say why.
4. Run the checks in `AGENT/rules/06-testing.md`. Prefer a nested shell over the live
   session. Live install or enable needs a yes (`AGENT/rules/02-safety.md` §2).
5. Fill in the report (`AGENT/templates/report.md`), set status → `review`, and stop.

## Don't

- Start the next task without being asked. Bundle unrelated fixes in. Refactor
  beyond the task.
- Silence errors, skip cleanup in `disable()`, or leave a timer or signal "for later".
- Mark anything `done` yourself.
- Copy code from another extension without recording its source and license.

## When stuck

If a GNOME API doesn't exist or doesn't behave as planned, stop. Record what you
found in the task log and `docs/compatibility.md`, set `blocked`, and propose
options (reduce scope, an equivalent effect, a different hook). Don't hack around
it with polling, private internals, or system file edits.
