# Cursor + Marimo: how generation is powered

## Hard constraint

**Cursor cannot power Marimo’s “Generate with AI” button.**

That button (and Ctrl/Cmd-Shift-E) uses Marimo’s `edit_model`: an OpenAI-compatible
HTTP provider configured in Settings → AI / `marimo.toml`. Cursor does **not**
expose your Cursor subscription as an OpenAI-compatible `base_url` for other apps.

| Surface | Brain / billing | Cursor? |
| --- | --- | --- |
| **Generate with AI** | Your `edit_model` API key (OpenAI, Anthropic, Ollama, …) | No |
| **Agents panel (ACP)** | Cursor CLI / Cursor account | **Yes — preferred** |
| **marimo-pair** (IDE Agent chat) | Cursor Agent in Cursor | Yes |
| Chat Ask / Agent modes | Marimo-configured LLM | No |

`gh auth token` is only for Marimo’s **GitHub Copilot** provider. It is **not**
required for Cursor ACP. Cursor auth is `agent login` or `CURSOR_API_KEY`.

## Preferred: Agents panel + Cursor ACP

### Prerequisites

1. Cursor CLI (`agent`) installed and logged in: `agent status` / `agent login`
2. marimo ≥ 0.25.2 (includes Cursor in the Agents dropdown, port `3025`)
3. Node.js / `npx` (for `stdio-to-ws`)

### 1. Start the ACP bridge (Windows)

From `AgentCursor`:

```powershell
.\scripts\start_cursor_acp.ps1
```

Or manually:

```powershell
npx stdio-to-ws "cmd /c agent acp" --port 3025
```

Leave this terminal open.

### 2. Start the notebook

```powershell
python -m marimo edit .\apps\pb_load_all_marimo.py --no-token
```

### 3. Enable Agents in Marimo (one-time UI)

1. Open Settings → **Lab** → enable the **Agents** feature flag
2. Open the **Agents** icon in the sidebar
3. Select **Cursor**
4. Connect; complete Cursor login/auth if prompted

### 4. Prompt Cursor (same job as Generate with AI)

Ask for Altair charts against loaded frames, e.g. `fact_rows_long`, respecting
`hierarchy_level` and period buckets. See [`.cursor/rules/pb-altair.mdc`](../.cursor/rules/pb-altair.mdc).

## Optional: marimo-pair from Cursor IDE

Use when you prefer prompting from Cursor chat rather than Marimo’s Agents panel.
See README section “Pair Cursor Agent with marimo”. Do not hand-edit the live
notebook `.py` on disk while the session is running.

## Optional: Generate with AI (non-Cursor LLM)

Configure Settings → AI → provider + **`edit_model`**. Add custom rules preferring
Altair (see [`docs/marimo_ai_rules.txt`](marimo_ai_rules.txt)). This does **not**
use Cursor billing.
