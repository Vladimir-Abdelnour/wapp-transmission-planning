"""Paths and study parameters for the corrected DC-OPF / fixed-injection workflow."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PARENT = REPO_ROOT.parent

# Source network (PyPSA-Earth WAPP, written with PyPSA 0.24.0)
ELEC_NC = PARENT / "pypsa-earth-outputs" / "wapp-v3" / "networks" / "elec.nc"

OUTPUT_DIR = REPO_ROOT / "outputs" / "corrected"
SCENARIO_AB_OUTPUT_DIR = REPO_ROOT / "outputs" / "scenario_ab"
PROJECTS_YAML = REPO_ROOT / "data" / "projects" / "wapp_projects.yaml"
DEMAND_YAML = REPO_ROOT / "data" / "demand" / "national_peak_mw.yaml"
CUSTOM_POWERPLANTS_CSV = REPO_ROOT / "data" / "custom_powerplants.csv"
MASTER_PLAN_PDF = REPO_ROOT / "data" / "reference" / "ecowas_master_plan_volume_1.pdf"
NUM_PARALLEL_OSM_CHECK = REPO_ROOT / "data" / "reference" / "num_parallel_osm_check.csv"

# Preserved Scenario A networks (wapp-v3 export tree)
WAPP_V3_DIR = PARENT / "pypsa-earth-outputs" / "wapp-v3"
SCENARIO_A_NETWORKS = {
    "baseline": WAPP_V3_DIR / "final_wapp_network.nc",
    "ci_ghana": WAPP_V3_DIR / "wapp_with_ci-ghana.nc",
    "ghana_togo_benin": WAPP_V3_DIR / "wapp_with_ghana-togo-benin.nc",
    "nigeria_niger_benin_togo_burkina": WAPP_V3_DIR
    / "wapp_with_nigeria-niger-benin-togo-burkina.nc",
    "clsg": WAPP_V3_DIR / "wapp_with_ci-liberia-sierraleone-guinea.nc",
    "all_upgrades": WAPP_V3_DIR / "wapp_with_all_upgrades.nc",
}

PROJECT_CASES = [
    "baseline",
    "ci_ghana",
    "ghana_togo_benin",
    "nigeria_niger_benin_togo_burkina",
    "clsg",
    "all_upgrades",
]
SCENARIOS = ("a", "b")
STUDIES = ("lpf", "opf_free", "opf_con")

# Scenario A Table 1 reproduction targets (v2 notebook on main)
G8_TARGETS = {
    "utilization_mean_s_nom_max": 0.5025,
    "congestion_frac_gt85_s_nom_max": 0.1558,
    "utilization_max_s_nom_max": 0.90,
    "interconnected_load_mw": 28004.05,
}
G8_TOL = {
    "utilization_mean_s_nom_max": 0.01,
    "congestion_frac_gt85_s_nom_max": 0.01,
    "interconnected_load_mw": 50.0,
}

# Matrix noise floors (SCENARIO_AB_PLAN §6.1)
NOISE_FLOOR_OVERLOAD_MW = 1.0
NOISE_FLOOR_SHED_MW = 50.0

# WAPP countries in network (Gambia absent)
WAPP_COUNTRIES = [
    "BJ",
    "BF",
    "CI",
    "GH",
    "GN",
    "GW",
    "LR",
    "ML",
    "NE",
    "NG",
    "SN",
    "SL",
    "TG",
]

# Declared stack (must match requirements.txt / environment.yml)
DECLARED_PYPSA = "0.35.2"

# Peak snapshot (from audit / notebooks)
PEAK_SNAPSHOT = "2013-03-16 18:00:00"

# Demand correction (PAPER_VS_CODE_GAPS G-01)
REALLOCATE_DEMAND = True

# Objective / operations
VOLL_EUR_PER_MWH = 8000.0  # conventional; cite in methods
SECURITY_MARGIN_S_MAX_PU = 0.7  # OPF N-1 proxy on lines AND transformers (G-09)

# Utilization / overload diagnostics use thermal rating (manuscript "rated capacity", G-04).
# OPF still enforces s_max_pu · s_nom as the operational limit.
UTILIZATION_DENOM = "s_nom"  # "s_nom" | "s_max_pu_s_nom"

# Stage B: freeze real injections only; set loads to Stage-A served demand (G-02)
STAGE_B_EXCLUDE_LOAD_SHEDDING = True

# Binding constraints: duals are not written back under Kirchhoff; use loading (G-07)
BINDING_UTIL_THRESHOLD = 0.999

# Sub-threshold Stage-C Δshed is noise vs HiGHS feasibility (G-10)
MIN_REPORTABLE_SHED_DELTA_MW = 50.0

# Hydro: storage-state central case; opportunity_cost as sensitivity (G-11)
HYDRO_TREATMENT = "storage_state"  # storage_state | opportunity_cost | fixed_dispatch
HYDRO_SOC_INITIAL_FRAC = 0.5  # fraction of max energy; non-binding on one snapshot
HYDRO_OPPORTUNITY_COST = 25.0  # €/MWh if opportunity_cost treatment

# Solver
SOLVER_NAME = "highs"
SLACK_TOL_MW = 1.0  # Stage B: |slack| must be below this

# Capacity reconciliation targets (MW)
TARGET_GEN_PLUS_STORAGE_MW = 30415.0
TARGET_STORAGE_MW = 6314.0
TARGET_STORAGE_UNITS = 20
