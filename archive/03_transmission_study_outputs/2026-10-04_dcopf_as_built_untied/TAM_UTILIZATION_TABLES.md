# Utilization and congestion tables

Mean utilization is the average of `|p0| / s_nom` (a fraction of thermal rating). Individual lines on the maps are coloured by that fraction; they are not annotated with decimals.

## WAPP synchronized peak (~16 GW) (`wapp_peak`)

| Scenario | Mean util. (p.u.) | Mean util. (%) | Max loading | Lines >85% | % lines >85% | Lines >100% | SN0 min-shed (MW) | SN0 load (MW) | Total load (MW) | SN0 lines |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline (no project) | 0.318 | 31.8 | 1.000 | 38 | 7.2 | 0 | 877.0 | 14,822 | 16,044 | 531 |
| CI–Ghana | 0.317 | 31.7 | 1.000 | 37 | 7.0 | 0 | 877.0 | 14,822 | 16,044 | 531 |
| Ghana–Togo–Benin | 0.325 | 32.5 | 1.000 | 36 | 6.8 | 0 | 877.0 | 14,822 | 16,044 | 531 |
| Niger–Benin–Togo–Burkina Faso | 0.312 | 31.2 | 1.000 | 37 | 6.9 | 0 | 870.8 | 14,822 | 16,044 | 533 |
| CLSG | 0.317 | 31.7 | 1.000 | 38 | 7.2 | 0 | 877.0 | 14,822 | 16,044 | 531 |
| All upgrades | 0.308 | 30.8 | 1.000 | 37 | 6.9 | 0 | 870.8 | 14,822 | 16,044 | 533 |

## PyPSA-Earth / GEGIS 2030 (`pypsa`)

| Scenario | Mean util. (p.u.) | Mean util. (%) | Max loading | Lines >85% | % lines >85% | Lines >100% | SN0 min-shed (MW) | SN0 load (MW) | Total load (MW) | SN0 lines |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline (no project) | 0.427 | 42.7 | 1.000 | 98 | 18.5 | 0 | 11,358.4 | 28,004 | 29,782 | 531 |
| CI–Ghana | 0.426 | 42.6 | 1.000 | 97 | 18.3 | 0 | 11,358.4 | 28,004 | 29,782 | 531 |
| Ghana–Togo–Benin | 0.417 | 41.7 | 1.000 | 98 | 18.5 | 0 | 11,358.5 | 28,004 | 29,782 | 531 |
| Niger–Benin–Togo–Burkina Faso | 0.419 | 41.9 | 1.000 | 106 | 19.9 | 0 | 10,307.6 | 28,004 | 29,782 | 533 |
| CLSG | 0.424 | 42.4 | 1.000 | 95 | 17.9 | 0 | 11,358.4 | 28,004 | 29,782 | 531 |
| All upgrades | 0.418 | 41.8 | 1.000 | 100 | 18.8 | 0 | 10,314.8 | 28,004 | 29,782 | 533 |
