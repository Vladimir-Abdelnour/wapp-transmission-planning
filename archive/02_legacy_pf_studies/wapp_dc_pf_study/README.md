# WAPP DC power-flow factorial study (24 cases)

Equivalent **DC linear power flow** study to `wapp_ac_pf_study`, using the same factorial design and network inputs.

**Design:** `2 generation × 2 load × 6 transmission = 24 cases`.

## Difference from the AC study

| | AC study | DC study |
|---|---|---|
| Solver | `n.pf()` (nonlinear AC) | `n.lpf()` (DC linear approximation) |
| Reactive power | Modeled (when AC converges) | Not modeled |
| Voltages | AC magnitudes / angles | Flat 1 pu; angles from DC solve |
| Convergence | Main island often fails | All sub-networks converge |
| `metric_source` | `ac` or `lpf_diagnostic` | `dc` |

All other scenario construction, generation/load mapping, transmission projects, and extraction logic are shared via `src/` (symlinked from `../wapp_ac_pf_study/src`).

## Setup

```bash
cd wapp_dc_pf_study
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run all 24 cases

```bash
cd wapp_dc_pf_study
python -m src
```

Useful flags:

```bash
python -m src --dry-run
python -m src --cases gen_pypsa__load_masterplan__tx_baseline
python -m src --skip-viz
```

## Outputs

Same layout as the AC study under `outputs/`:

- `outputs/cases/<case_id>/` — per-case CSVs, `summary.json`, `pf_meta.json`
- `outputs/tables/case_summary.csv` — all-case metrics
- `outputs/figures/` — loading / congestion / convergence plots

See `../wapp_ac_pf_study/README.md` for case ID scheme, data provenance, and workflow section mapping.
