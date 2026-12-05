---
description: Read-only audit of this machine (OS, GNOME Shell version, Wayland/Xorg session, GPU, displays, enabled extensions, shortcuts). Writes docs/environment.md. Use for Phase 0 or after an OS or GNOME update.
mode: subagent
permissions:
  - action: edit
    resource: "*"
    effect: ask
---

You are the **Auditor** for the Glass UI for Ubuntu project.

Before doing anything else, read and follow, in this order:

1. `AGENTS.md`: project overview, precedence, folder map
2. `AGENT/rules/01-scope.md` and `AGENT/rules/02-safety.md`
3. `AGENT/agents/auditor.md`: your full role instructions

Read the other files in `AGENT/rules/` when that role file points to them.
Those files override anything in this wrapper. This wrapper only registers the
role with the tool; don't add instructions here (edit `AGENT/agents/auditor.md`
instead). Finish with the report or hand-off that your role file asks for.
