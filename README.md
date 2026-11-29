# AgentCursor

## Prepare fact/dimension model pieces

Defaults point at the project folders `input_files/` (PB workbooks + macro inputs), `report_configs/`, and
`prepared_model/` (resolved from the script location, independent of cwd):

```bash
python3 scripts/prepare_model_pieces.py
```

PowerShell:

```powershell
python .\scripts\prepare_model_pieces.py
```

Override any path when needed:

```bash
python3 scripts/prepare_model_pieces.py \
  --output-files path/to/input_files \
  --report-configs path/to/report_configs \
  --output-dir path/to/prepared_model
```

Generated outputs include:

- `fact_rows_long.csv` (normalized long fact rows)
- `dim_table.csv`
- `dim_report_period.csv`
- `dim_category_member.csv`
- `bridge_category_closure.csv`
- `dim_measure_type.csv`
- `dim_data_scope.csv`
- `ref_dim_category_last_seen.csv`
- `ref_dim_period_bucket_last_seen.csv`
- `ref_dim_type_last_seen.csv`
- `_logs/measure_column_fallbacks.csv` (config `value_cols` rejected; inferred
  numeric columns used instead)
- `_logs/period_bucket_enforcement.csv` (period buckets forced to
  `current_year` when a table lacked both `current_year` and `previous_year`)

Notes:

- Python dependency: `openpyxl` (`pip3 install openpyxl`).
- Defaults resolve under the project root: `input_files/`, `report_configs/`,
  `prepared_model/`.

## Visualize prepared model outputs

Generate a static HTML dashboard from `prepared_model`:

```bash
python3 scripts/visualize_model_pieces.py \
  --model-dir prepared_model \
  --output-dir prepared_model/visualizations
```

PowerShell:

```powershell
python .\scripts\visualize_model_pieces.py `
  --model-dir .\prepared_model `
  --output-dir .\prepared_model\visualizations
```

Visualization outputs:

- `visualizations/index.html` (dashboard)
- `visualizations/dashboard_data.json` (aggregated chart data)

## Run marimo app (PB skeleton level)

Install dependencies:

```bash
python3 -m pip install --upgrade "marimo[mcp]" pandas plotly altair
```

**Starter (load all prepared CSVs):**

```powershell
python -m marimo edit .\apps\pb_load_all_marimo.py
```

**Skeleton charts only:**

```bash
marimo run apps/pb_skeleton_marimo.py
```

PowerShell:

```powershell
python -m marimo edit .\apps\pb_skeleton_marimo.py
# or app view:
python -m marimo run .\apps\pb_skeleton_marimo.py
```

Use `edit` for the full Marimo toolkit; `run` is the published app view.
The skeleton app is a top-down Balance of Payments explorer: start at
presentation totals (I.–VI.), then drill into child indicators with
current/previous year and Δ.

## Cursor powering Marimo generation

**Cursor cannot power the “Generate with AI” button** (that uses Marimo `edit_model` HTTP). To generate/edit cells with **Cursor**, use the Agents panel + Cursor ACP.

Full detail: [docs/CURSOR_MARIMO.md](docs/CURSOR_MARIMO.md) · agent cheat sheet: [AGENTS.md](AGENTS.md)

### Primary: Marimo Agents + Cursor ACP

1. Cursor CLI logged in (`agent status` / `agent login`).
2. Start the ACP bridge (leave it running):

```powershell
.\scripts\start_cursor_acp.ps1
```

3. Edit a notebook:

```powershell
python -m marimo edit .\apps\pb_load_all_marimo.py --no-token
```

4. In Marimo UI (one-time): Settings → **Lab** → enable **Agents** → sidebar **Agents** → select **Cursor** → Connect.

Prefer Altair charts and PB frame conventions (see `.cursor/rules/pb-altair.mdc`).

### Secondary: marimo-pair from Cursor IDE

[marimo-pair](https://docs.marimo.io/guides/generate_with_ai/marimo_pair/) lets the Cursor IDE Agent drive the live kernel.

One-time setup:

1. `python -m pip install -U "marimo[mcp]" pandas plotly altair`
2. `npx skills add marimo-team/marimo-pair -g --agent cursor -y` (skill also under `.cursor/skills/marimo-pair/`)
3. `jq` on PATH (Windows: `winget install --id jqlang.jq -e`); Git Bash for skill scripts

```powershell
python -m marimo edit .\apps\pb_load_all_marimo.py --mcp --no-token
```

In Cursor Agent chat:

```text
Using the marimo-pair skill, connect to my running marimo notebook at http://localhost:2718
```

While paired, **do not** hand-edit the live notebook `.py` on disk.

Optional MCP inspect: `.cursor/mcp.json` → `http://localhost:2718/mcp/server` (start marimo with `--mcp`).

### Optional: Generate with AI (non-Cursor LLM)

Configure Settings → AI → provider + **`edit_model`**. Paste rules from [docs/marimo_ai_rules.txt](docs/marimo_ai_rules.txt). This does not use Cursor billing. `gh auth token` is only for GitHub Copilot as a Marimo provider — not for Cursor ACP.
