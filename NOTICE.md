# Notice

The study code and the documentation written for this repository are released under the MIT License. See [LICENSE](LICENSE).

That license does not replace the terms of the upstream datasets. Keep those attributions with any reuse of the data:

- **PyPSA-Earth.** `model_inputs_bundle/wapp_elec.nc` is a West African Power Pool extract of a PyPSA-Earth network. https://github.com/pypsa-meets-earth/pypsa-earth
- **OpenStreetMap.** Line and substation geometry in the network, and in `all_clean_lines.geojson` and `all_clean_substations.geojson`, is derived from OpenStreetMap and is available under the Open Database License. © OpenStreetMap contributors. https://www.openstreetmap.org/copyright
- **Global Energy Monitor.** `model_inputs_bundle/custom_powerplants.csv` is a West African extract of the Global Integrated Power Tracker, February 2025 update. GEM publishes that tracker under CC BY 4.0. https://globalenergymonitor.org/
- **ECOWAS/WAPP Master Plan.** National peaks in `national_peak_mw.yaml` are taken from the 2018 Revised Master Plan, Volume 1, Table 1. https://www.ecowapp.org/sites/default/files/volume_1.pdf
- **Natural Earth.** Country boundaries and relief under `wapp_transmission_planning_study/data/basemap/` are Natural Earth, which is in the public domain. https://www.naturalearthdata.com/
- **Power Africa Senior Advisors Group.** Interconnector comparisons cite *West African Power Trade Outlook*. Cite that report when using its transfer capacities.

Africa-wide renewable profiles are already embedded in `wapp_elec.nc` for the single hour solved here, so the full profile files are not part of this repository. Figures other than the 1 December 2026 set can be redrawn with the scripts in `wapp_transmission_planning_study/scripts/`.
