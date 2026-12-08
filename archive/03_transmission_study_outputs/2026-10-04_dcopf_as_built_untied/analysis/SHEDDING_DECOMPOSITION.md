# Shedding decomposition — WAPP peak, baseline

The constrained min-shed DC OPF on the interconnected network sheds **877.0 MW**.
That quantity is load shedding on SN0 buses after the OPF on the **531-line**
SN0 graph (`src/min_shed.py`, `src/backbone.py`). It is not the island-audit total.

## SN0 OPF shedding

Whole-system `wapp_peak` load is **16,044.2 MW**. SN0 load inside the
OPF is **14,822.0 MW**. Unconstrained SN0 shedding is
**0.00 MW**.

Shed by country: NG 853.7 MW, CI 17.0 MW, TG 6.2 MW.

Largest SN0 buses:

- bus 63 (NG): 214.2 MW
- bus 313 (NG): 157.5 MW
- bus 97 (NG): 91.1 MW
- bus 309 (NG): 75.3 MW
- bus 61 (NG): 61.6 MW
- bus 316 (NG): 52.9 MW
- bus 324 (NG): 50.9 MW
- bus 476 (NG): 49.7 MW

Agadez buses 407 and 412 do not appear in the SN0 shed table. The documented Agadez pocket is 25.2 MW on SN13. The shed buses are on the interconnected network, not the NE Agadez satellite.

## Island shedding is a separate topology total

`wapp_transmission_planning_study/outputs/archive/2026-10-04_previous_runs/analysis_tam_review/problem_b_satellite_summary.csv` and
`wapp_transmission_planning_study/outputs/archive/2026-10-04_previous_runs/island_audit/ISLAND_AUDIT.md` record **775.4 MW** of shedding
on SN1–13 under fixed dispatch at Master Plan load. Every shedding satellite has
**zero** lines into SN0. Agadez (SN13) is **25.2 MW** of that island total
(`problem_i_shedding_delta.csv`).

Those satellites are excluded when `extract_backbone_network` builds the OPF subproblem.
The island total (775.4 MW at Master Plan load) and the SN0 OPF total
(877.0 MW at `wapp_peak`) are similar in magnitude. That similarity does not mean the SN0 OPF is dropping Agadez.

## Projects and the binding cutset

SN0 min-shed moves by 6.2 MW across `wapp_peak` scenarios. See `wapp_peak__project_congestion_summary.csv`.

At `wapp_peak`, Niger–Benin–Togo–Burkina Faso changes min-shed by
**-6.2 MW** and lines above 85% from
**38** to **37**.
