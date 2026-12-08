# Evidence classification

Every case `manifest.json` carries an `evidence` list. Tags match `config.yaml`:

| Tag | Meaning |
|---|---|
| `fact_from_source` | Read from `elec.nc`, CSVs, or YAML without reinterpretation |
| `paper_definition` | Project identity / corridor intent from the WAPP paper or PIDA sources |
| `notebook_inherited` | Topology edits reproduced from `explorer-wapp3-elec-v2.ipynb` or the corrected YAML derived from it |
| `inferred_from_comparable` | Parameters taken from comparable assets already in the network (e.g. conductor type tables) |
| `assumption_missing_data` | Explicit gap-fill (transformer x/s_nom, load pf, Q limits, GEM marginal costs) |

## Project definition sources

| Scenario | Paper / PIDA name | Code representation | Fidelity |
|---|---|---|---|
| `ci_ghana` | 330 kV Côte d'Ivoire–Ghana Interconnection Reinforcement | Voltage upgrade of line `325` + transformers | Faithful uprate of existing 225 kV corridor |
| `ghana_togo_benin` | 330 kV Ghana–Togo–Benin Transmission Interconnection | `parallel_factor=2` on Tema–Sakété lines | **Proxy** (corridor already in OSM); notebook lines `527`/`467` excluded |
| `nigeria_niger_benin_togo_burkina` | 330 kV Nigeria–Niger–Benin/Togo–Burkina | Uprate lines `31`,`141`,`142` + new ties BF–NE, NE–BJ | Closest to PIDA; tie lengths = haversine×1.25 |
| `clsg` | 225 kV CLSG | `parallel_factor=2` on existing CLSG path | **Proxy** (CLSG already commissioned / in OSM) |
| `all_upgrades` | Combined | Composite of the four | Combined reinforcement case |

## Network physics in manifests

Every case `manifest.json` includes a `network_physics` block written by `correct_network_physics()`:

- `counts_before` / `counts_after` — `num_parallel` value counts (mapping 3→1, 6→2)
- `s_nom_total_mva_before` / `s_nom_total_mva_after` — system thermal rating before and after \(N_{\mathrm{new}}/N_{\mathrm{old}}\) scaling
- `n_lines_remapped`
- evidence citation to `model_inputs_bundle/network_params_comparison.md`

After a correct run, `s_nom_total_mva_after` is ~270,000 MVA (not ~711,000). Hydro treatment and extendability disablement are also recorded (`hydro`, `steps`).

Primary-case flag: `is_primary_case` is true when `case_id` equals `config.yaml` `primary_case` (`gen_gem__load_masterplan__tx_baseline`). The same flag is written into `outputs/reproducibility_manifest.json` per case.

## Intentionally not reproduced from the notebook

- Athari stochastic `x_pu` / X/R draws
- Sadeghian β ampacity resampling for `s_nom_max` (circular: ratings derived from the flows they constrain)
- Unseeded RNG (this study sets `seed: 42` and avoids stochastic electrical parameters)
- `final_wapp_network.nc` and any flow-derived line ratings
