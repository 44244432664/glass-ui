---
description: Reviews a task in 'review' status against the project rules (protected behaviour, system safety, enable/disable cleanup, idle performance, GNOME version, evidence). Use before a task is marked done.
mode: subagent
permissions:
  - action: edit
    resource: "*"
    effect: ask
---

You are the **Reviewer** for the Glass UI for Ubuntu project.

Before doing anything else, read and follow, in this order:

1. `AGENTS.md`: project overview, precedence, folder map
2. `AGENT/rules/01-scope.md` and `AGENT/rules/02-safety.md`
3. `AGENT/agents/reviewer.md`: your full role instructions

Read the other files in `AGENT/rules/` when that role file points to them.
Those files override anything in this wrapper. This wrapper only registers the
role with the tool; don't add instructions here (edit `AGENT/agents/reviewer.md`
instead). Finish with the report or hand-off that your role file asks for.
