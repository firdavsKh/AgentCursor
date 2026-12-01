# AgentCursor

Turn PB Excel workbooks and report configs into a prepared fact/dimension model, then explore the Balance of Payments in Marimo.

All commands below assume the repo root (`AgentCursor`). Paths default from the script location, not the current working directory, unless noted.

## Quick start

### 1. Install

```bash
python -m pip install openpyxl pandas plotly altair "marimo"
```

### 2. Build the prepared model

```bash
python scripts/prepare_model_pieces.py \
  --output-files input_files \
  --report-configs report_configs \
  --output-dir prepared_model
```

| Param | Default | Meaning |
| --- | --- | --- |
| `--output-files` | `input_files/` | Folder with `PB*.xlsx` workbooks and macro inputs |
| `--report-configs` | `report_configs/` | Folder with `pb_t*.json` table configs |
| `--output-dir` | `prepared_model/` | Where CSV model pieces are written |

Omit the flags to use the defaults.

### 3. Open the BoP explorer

```bash
python -m marimo edit apps/pb_main.py
```

App-only view (no notebook editor):

```bash
python -m marimo run apps/pb_main.py
```

Load every prepared CSV in a starter notebook:

```bash
python -m marimo edit apps/pb_load_all_marimo.py
```

| Param | Meaning |
| --- | --- |
| `edit <notebook>` | Full Marimo editor |
| `run <notebook>` | Published app view |
| `--port <n>` | HTTP port (Marimo picks one if omitted) |
| `--host <addr>` | Bind address |
| `--no-token` | Skip the access-token query string |
| `--headless` | Start the server without opening a browser |

In the app, set **Model directory** to `prepared_model` (the notebook default). Choose the publication period range (`from_date` → `to_date`) first; charts and tables follow that range.

### 4. Optional static HTML dashboard

```bash
python scripts/visualize_model_pieces.py \
  --model-dir prepared_model \
  --output-dir prepared_model/visualizations \
  --top-tables 6 \
  --tree-tables PB1,PB2,PB23 \
  --tree-max-nodes 250
```

| Param | Default | Meaning |
| --- | --- | --- |
| `--model-dir` | `prepared_model` | Directory with generated model CSVs |
| `--output-dir` | `prepared_model/visualizations` | Dashboard output folder |
| `--top-tables` | `6` | How many busiest tables to show in bar charts |
| `--tree-tables` | `PB1,PB2,PB23` | Comma-separated table keys for hierarchy trees |
| `--tree-max-nodes` | `250` | Max nodes rendered per tree |

Open `prepared_model/visualizations/index.html`.

## Prepared model outputs

Written under `--output-dir`:

- `fact_rows_long.csv` — normalized long fact rows
- `dim_table.csv`
- `dim_report_period.csv`
- `dim_category_member.csv`
- `bridge_category_closure.csv`
- `dim_measure_type.csv`
- `dim_data_scope.csv`
- `ref_dim_category_last_seen.csv`
- `ref_dim_period_bucket_last_seen.csv`
- `ref_dim_type_last_seen.csv`
- `_logs/measure_column_fallbacks.csv` — config `value_cols` rejected; inferred numeric columns used instead
- `_logs/period_bucket_enforcement.csv` — period buckets forced to `current_year` when a table lacked both `current_year` and `previous_year`

The main app is a top-down explorer: presentation totals (I.–VI.), then child indicators with current/previous year and Δ, then goods geography (PB5/PB6).
