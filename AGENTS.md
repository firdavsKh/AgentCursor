# Agent notes (AgentCursor)

## Cursor inside Marimo (preferred for “generate cells with Cursor”)

Cursor does **not** power the Marimo **Generate with AI** button (`edit_model` HTTP only).

Use **Marimo Agents panel + Cursor ACP** instead:

1. `.\scripts\start_cursor_acp.ps1` (keeps port **3025** open)
2. `python -m marimo edit .\apps\pb_load_all_marimo.py --no-token`
3. Marimo Settings → Lab → enable **Agents** → sidebar **Agents** → **Cursor** → Connect

Chart conventions: `.cursor/rules/pb-altair.mdc` (Altair + prepared_model semantics).

Full write-up: `docs/CURSOR_MARIMO.md`.

## marimo-pair (from Cursor IDE chat)

Skill: `marimo-pair`. Connect to `http://localhost:2718` while the notebook UI is open.
Do not hand-edit the live notebook `.py` on disk.

## Generate with AI (optional, non-Cursor)

Configure a provider + `edit_model` in Marimo Settings. Optional rules text:
`docs/marimo_ai_rules.txt`.
