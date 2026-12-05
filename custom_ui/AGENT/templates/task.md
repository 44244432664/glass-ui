---
id: T-<nnn>
title: <short title>
plan: P-<nn>
status: approved         # draft | approved | in-progress | review | done | blocked | dropped
depends_on: []
---

# T-<nnn>: <title>

## What
One paragraph: the change and why.

## Files allowed to change
- `src/extension/lib/...`

## Acceptance
- [ ] <observable behaviour>
- [ ] Lifecycle test passes (enable → use → disable → enable)
- [ ] No change to protected behaviour (`AGENT/rules/01-scope.md` §1)
- [ ] <perf check, if relevant>

## Rollback
Exact steps to undo (command / revert / disable).

## Log
<!-- implementer appends: date, what was done, decisions, problems -->

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
