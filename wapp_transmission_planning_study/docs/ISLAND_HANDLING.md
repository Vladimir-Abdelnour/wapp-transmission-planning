# Island handling policy

This document is the **policy** for satellite sub-networks (SN1–13). It is not mixed into PIDA ranking. Baseline layers 2–4 keep every satellite separate.

## Proven vs not proven

- **Proven:** nine satellites shed 775.4 MW under fixed DC PF, and all of them have `cross_SN0 = 0`. That is electrical isolation, not an SN0 thermal bottleneck.
- **Not proven:** that every island is a PyPSA-Earth / OpenStreetMap modelling error.
- **Forbidden claim:** “the 775 MW is fixed” without documented topology evidence and a full rerun under `config_topology_corrections.yaml`.

## Classes

| Class | SNs | Default (baseline) | Allowed correction (opt-in) |
|-------|-----|--------------------|-----------------------------|
| Zero-line orphans | 1, 3, 12 | Keep separate | Redistribute load to **connected in-country SN0 buses**, weighted by existing connected PyPSA load shares. Preserve national total. |
| Near-backbone pockets | 4, 10, 11 | Keep separate | Add a line **only** if `docs/TOPOLOGY_EVIDENCE.yaml` has a `source_url`. |
| Remote / local | 8, 9, 13 | Keep separate | No automatic tie. SN13 is ~442 km from SN0. |
| Self-sufficient | 2, 5, 6, 7 | Keep in the whole-system model | Exclude from backbone metrics only (already true of SN0 extraction). |

## Hard rules

- **Never** dump orphan load onto a single nearest SN0 bus.
- **Never** auto-fix islands to improve PIDA restoration or overload rankings.
- Topology changes require this policy plus YAML evidence; then **rerun all of layers 2–4**, do not patch individual scenarios.
- Flags live in config (`topology_corrections.*`) and default to **off**.

## Implementation

`src/topology.py` implements redistribution and evidenced ties. `scripts/run_topology_correction.py` refuses to invent corridors when the YAML has no sourced `ties`.
