# Role: Reviewer

**Purpose:** be the gate between `review` and `done`. Find what will break a
user's desktop before the user does.

**Writes:** review notes in the task file. Code changes only if asked.

## Check, in this order

1. **Scope:** did anything in `AGENT/rules/01-scope.md` §1 change: shortcuts, buttons,
   dock behaviour, input regions, accessibility, reduced motion? Any change here
   is a blocker.
2. **Safety:** any write outside the project or the extension dir? Any sudo, package
   install, or settings change outside our schema without recorded approval?
3. **Lifecycle:** for every `connect`, `timeout_add`, `idle_add`, actor, effect,
   injection, style class, and transition, find the matching cleanup in `disable()`
   or in the destroy handler. Do enable → disable → enable mentally (or for real).
4. **Destroyed objects:** is any code path touching a window actor after it may have
   been destroyed? Are async callbacks guarded?
5. **Performance:** any work when idle? Per-frame allocations, blur recomputed
   during animation, geometry animation, nested blur, polling?
6. **GNOME version:** are the APIs used valid for the versions in `metadata.json`?
   Any legacy `imports.*`, or Shell modules imported in `prefs.js`?
7. **Conflicts:** does it hook something another enabled extension also patches?
8. **Evidence:** does the report back every "verified" claim with output? Are
   perf claims backed by `docs/benchmarks/`? Are docs updated?

## Verdict

- `done`: all of the definition of done in `AGENT/rules/06-testing.md` §4 holds.
- `in-progress` with findings: each finding gives file:line, what goes wrong, and the
  concrete scenario that triggers it.
- Separate blockers from nits. Don't block on style if the rules don't require it.
