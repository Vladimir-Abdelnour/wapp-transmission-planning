# Operating-case limits

`wapp_peak` scales Master Plan 2018 country peaks by 16.0/15.2 and keeps the inherited within-country bus shares. `pypsa` replaces that demand with the PyPSA-Earth / GEGIS snapshot and keeps the same GEM fleet. GEM units are not derated by technology, outage rate, hydro energy, or renewable availability. The PyPSA run is a demand-only sensitivity, not a 2030 operating plan.

Both runs are one hour. Shedding is reported in MW at that hour. It is not annual unserved energy.

`load_concentration.csv` in each package flags buses that carry at least 15% of their country's snapshot load. Those shares are inherited from the load builder. They are a check, not a corrected spatial forecast.

Synthetic ties added by the topology correction use representative impedances and thermal ratings. `synthetic_tie_rating_sensitivity.csv` repeats the baseline minimum-shedding solve at half and double those ratings. The ratings are not fitted to the flows.
