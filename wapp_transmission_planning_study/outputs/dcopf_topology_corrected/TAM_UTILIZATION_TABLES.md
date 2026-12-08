# Case-study results

Headline quantities are interconnected-network demand, demand served, and shedding
avoided relative to the reference network. Shedding is instantaneous MW at the
snapshot, not annual unserved energy. Mean loading is the unweighted average of
`|p0| / s_nom` and is supporting context only. A line at 100% in this OPF is on
its thermal cap. The count of lines above 85% is a loading screen, not a proof
of binding congestion. Binding branches are those whose thermal-limit dual,
from the minimum-shedding solve, is nonzero. That dual is MW of shedding per MW
of rating.

An unchanged shedding total means the project did not add capacity across a
binding cut. It is not a ranking by the small differences in mean loading.

The PyPSA column is a demand-only sensitivity on the same GEM fleet. It has no
availability derating. Scenario definitions are in `SCENARIO_DEFINITIONS.md`.

## WAPP synchronized peak (~16 GW) (`wapp_peak`)

| Scenario | Intervention | Served (MW) | Shed (MW) | Shed avoided (MW) | Lines at cap | Median loading | P90 loading | Mean loading |
|---|---|---|---|---|---|---|---|---|
| Baseline (no project) | reference network | 14,715.8 | 1,111.7 | 0.0 | 20 | 0.206 | 0.692 | 0.293 |
| CI–Ghana | voltage upgrade of an existing circuit | 14,715.8 | 1,111.7 | 0.0 | 24 | 0.209 | 0.746 | 0.301 |
| Ghana–Togo–Benin | additional circuit on an existing corridor | 14,715.8 | 1,111.7 | 0.0 | 20 | 0.207 | 0.704 | 0.298 |
| Niger–Benin–Togo–Burkina Faso | mixed: upgrade plus new corridor | 14,715.8 | 1,111.7 | 0.0 | 22 | 0.197 | 0.680 | 0.288 |
| All upgrades | mixed: upgrade plus new corridor | 14,715.8 | 1,111.7 | 0.0 | 22 | 0.206 | 0.722 | 0.295 |

## PyPSA-Earth / GEGIS 2030 (`pypsa`)

| Scenario | Intervention | Served (MW) | Shed (MW) | Shed avoided (MW) | Lines at cap | Median loading | P90 loading | Mean loading |
|---|---|---|---|---|---|---|---|---|
| Baseline (no project) | reference network | 17,460.6 | 12,129.5 | 0.0 | 43 | 0.257 | 0.861 | 0.352 |
| CI–Ghana | voltage upgrade of an existing circuit | 17,460.6 | 12,129.5 | 0.0 | 41 | 0.247 | 0.860 | 0.349 |
| Ghana–Togo–Benin | additional circuit on an existing corridor | 17,460.5 | 12,129.6 | -0.1 | 43 | 0.247 | 0.863 | 0.340 |
| Niger–Benin–Togo–Burkina Faso | mixed: upgrade plus new corridor | 18,446.4 | 11,143.7 | 985.8 | 49 | 0.281 | 0.911 | 0.364 |
| All upgrades | mixed: upgrade plus new corridor | 18,422.7 | 11,167.4 | 962.1 | 50 | 0.289 | 0.912 | 0.366 |
