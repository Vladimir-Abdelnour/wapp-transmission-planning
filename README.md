# WAPP transmission planning

DC power-flow and minimum-shedding study of the West African Power Pool, on one PyPSA-Earth network.

The current study is [`wapp_transmission_planning_study/`](wapp_transmission_planning_study/README.md). Latest tables are in `wapp_transmission_planning_study/outputs/hydro_deduped_dcopf_2026-11-27/`. Publication figures from 1 December 2026 are in `wapp_transmission_planning_study/outputs/figure_revision_2026-12-01/`.

Network inputs are in [`model_inputs_bundle/`](model_inputs_bundle/README.md). Older runs are in [`archive/`](archive/README.md). Chronology: [`wapp_transmission_planning_study/docs/TIMELINE.md`](wapp_transmission_planning_study/docs/TIMELINE.md).

## Run the current case

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

cd wapp_transmission_planning_study
python scripts/run_hydro_deduped_dcopf.py
```

`model_inputs_bundle/wapp_elec.nc` is the base network. `data/base_network_pointer.json` records its hash with a repository-relative path.

## What this snapshot leaves out

- The unpublished July 2026 manuscript, and the review emails that discussed it.
- The Power Africa *West African Power Trade Outlook* PDF. The citation is in `archive/01_references/README.md`.
- Intermediate map PNGs (about 1 GB). Rebuild them with the scripts under `wapp_transmission_planning_study/scripts/`. The December 2026 figure set is included.
- Africa-wide renewable profiles and the hourly demand CSV. The one-snapshot workflow reads the series already stored in `wapp_elec.nc`.

Third-party terms and the missing code license are in [`NOTICE.md`](NOTICE.md). Add a `LICENSE` file before the first public push.

`wapp_elec.nc` is about 86 MB and `all_clean_lines.geojson` is about 50 MB. GitHub accepts both and will show a large-file warning.
