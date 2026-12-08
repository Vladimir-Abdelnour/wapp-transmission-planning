# Study outputs — where things live

**Latest:** `outputs/hydro_deduped_dcopf_2026-11-27/` (27 Nov 2026, each hydro plant counted once). Tables and `RESULTS_FOR_TAM.xlsx` are in this snapshot. Delivery zips are not.

**Previous map packages (6 Nov 2026):** `outputs/dcopf_topology_corrected/` (topology-corrected dual-load DC OPF) and `outputs/dcopf_binding_relief/` (binding-cut scenarios without PIDA projects). Not overwritten by later runs.

**Chronology:** `docs/TIMELINE.md`.

**Archive (repo root):** [`archive/README.md`](../../archive/README.md). That file is the index for every older run, including:

- Tam Problems A–J memos
- Layers 1–4 and island audit
- September 2026 masterplan DCOPF
- October 2026 as-built (untied) DCOPF — 14.82 GW in the OPF, ~1.22 GW on satellites
- `wapp_ac_pf_study` / `wapp_dc_pf_study` / `wapp_tam_review_research`

Path constants: `src/output_layout.py`.

## Regenerate the current package

```bash
cd wapp_transmission_planning_study
source ../.venv/bin/activate
python scripts/run_hydro_deduped_dcopf.py
```

Layer 1–4 scripts still write under `outputs/layer*` if re-run (`config.yaml`). Those folders are not kept as live results.