# Third-party data

Study code in this repository does not yet have a license. Add a `LICENSE` file before making the repository public. Until then, no license is granted to reuse the code.

Data and upstream models have their own terms:

- **PyPSA-Earth.** `model_inputs_bundle/wapp_elec.nc` is a WAPP extract of a PyPSA-Earth network. PyPSA-Earth: https://github.com/pypsa-meets-earth/pypsa-earth
- **OpenStreetMap.** Line and substation geometry in the network and in `all_clean_lines.geojson` / `all_clean_substations.geojson` is derived from OpenStreetMap and is under the Open Database License. © OpenStreetMap contributors. https://www.openstreetmap.org/copyright
- **Global Energy Monitor.** `model_inputs_bundle/custom_powerplants.csv` is a West-Africa extract of the Global Integrated Power Tracker (February 2025). GEM data is published under CC BY 4.0. https://globalenergymonitor.org/
- **ECOWAS/WAPP Master Plan.** National peaks in `national_peak_mw.yaml` are taken from the 2018 Revised Master Plan, Volume 1, Table 1. https://www.ecowapp.org/sites/default/files/volume_1.pdf
- **Natural Earth.** Map boundaries and relief under `wapp_transmission_planning_study/data/basemap/` are Natural Earth, public domain. https://www.naturalearthdata.com/
- **Power Africa Senior Advisors Group.** Interconnector comparisons cite *West African Power Trade Outlook*. The report is not redistributed here. Cite the report title when using its figures.

Not included, on purpose: the unpublished July 2026 manuscript, private review correspondence, renewable-profile NetCDFs, and the full set of intermediate map rasters.
