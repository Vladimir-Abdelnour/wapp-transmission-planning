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
| Baseline (no project) | reference network | 14,715.8 | 1,111.7 | 0.0 | 21 | 0.207 | 0.767 | 0.310 |
| NG north 132 kV (183+120) | additional circuit on an existing corridor | 14,927.5 | 900.1 | 211.7 | 20 | 0.199 | 0.713 | 0.296 |
| NG east 132 kV (192+113) | additional circuit on an existing corridor | 14,771.4 | 1,056.2 | 55.6 | 19 | 0.209 | 0.763 | 0.309 |
| NG south 132 kV (193) | additional circuit on an existing corridor | 14,791.0 | 1,036.5 | 75.3 | 21 | 0.209 | 0.765 | 0.311 |
| NG Birnin Kebbi 132 kV (199) | additional circuit on an existing corridor | 14,815.5 | 1,012.1 | 99.7 | 21 | 0.209 | 0.709 | 0.299 |
| CI 90 kV (333) | additional circuit on an existing corridor | 14,753.2 | 1,074.3 | 37.4 | 21 | 0.209 | 0.716 | 0.303 |
| All OSM binding branches | additional circuit on an existing corridor | 15,195.4 | 632.1 | 479.6 | 19 | 0.208 | 0.699 | 0.296 |
| All nine binding branches | additional circuit on an existing corridor | 15,340.8 | 486.7 | 625.0 | 19 | 0.209 | 0.698 | 0.297 |

## PyPSA-Earth / GEGIS 2030 (`pypsa`)

| Scenario | Intervention | Served (MW) | Shed (MW) | Shed avoided (MW) | Lines at cap | Median loading | P90 loading | Mean loading |
|---|---|---|---|---|---|---|---|---|
| Baseline (no project) | reference network | 17,460.6 | 12,129.5 | 0.0 | 41 | 0.260 | 0.882 | 0.357 |
| NG north 132 kV (183+120) | additional circuit on an existing corridor | 17,627.5 | 11,962.6 | 166.9 | 38 | 0.247 | 0.877 | 0.350 |
| NG east 132 kV (192+113) | additional circuit on an existing corridor | 17,505.6 | 12,084.5 | 45.0 | 41 | 0.260 | 0.882 | 0.356 |
| NG south 132 kV (193) | additional circuit on an existing corridor | 17,524.6 | 12,065.5 | 64.0 | 41 | 0.260 | 0.882 | 0.357 |
| NG Birnin Kebbi 132 kV (199) | additional circuit on an existing corridor | 17,545.0 | 12,045.1 | 84.4 | 38 | 0.260 | 0.882 | 0.354 |
| CI 90 kV (333) | additional circuit on an existing corridor | 17,510.6 | 12,079.4 | 50.1 | 42 | 0.258 | 0.877 | 0.357 |
| All OSM binding branches | additional circuit on an existing corridor | 17,871.0 | 11,719.1 | 410.4 | 42 | 0.257 | 0.881 | 0.360 |
| All nine binding branches | additional circuit on an existing corridor | 17,989.2 | 11,600.9 | 528.6 | 39 | 0.247 | 0.856 | 0.348 |
