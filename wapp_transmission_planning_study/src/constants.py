"""Shared labels and validation anchors for the backbone study."""

from __future__ import annotations

TX_ORDER = [
    "baseline",
    "ci_ghana",
    "ghana_togo_benin",
    "nigeria_niger_benin_togo_burkina",
    "all_upgrades",
]

PROJECT_LABELS = {
    "baseline": "Baseline (no project)",
    "ci_ghana": "CI–Ghana",
    "ghana_togo_benin": "Ghana–Togo–Benin",
    "nigeria_niger_benin_togo_burkina": "North Core (NG–NE–BJ/TG–BF)",
    "all_upgrades": "All upgrades",
}

# Congestion-component shedding buses from archived VOLL OPF decomposition
# (OPF_DECOMPOSITION.md). Used as an audit checklist, not as a hard constraint.
SN0_OPF_SHED_BUSES = [
    "280",
    "104",
    "97",
    "340",
    "127",
    "493",
    "313",
    "308",
    "324",
    "113",
    "505",
    "382",
]

# Island handling classes (docs/ISLAND_HANDLING.md). SN ids as strings.
ISLAND_CLASSES = {
    "zero_line_orphans": ["1", "3", "12"],
    "near_backbone_pockets": ["4", "10", "11"],
    "remote_local": ["8", "9", "13"],
    "self_sufficient": ["2", "5", "6", "7"],
}

# Archived primary-case DC PF anchors (wapp_dc_pf_study, storage_state hydro).
ARCHIVE_PRIMARY = {
    "case_id": "gen_gem__load_masterplan__tx_baseline",
    "total_demand_mw": 15242.0,
    "unmet_whole_system_mw": 775.4,
    "sn0_unmet_mw": 0.0,
    "line_loading_mean": 0.325,
    "n_lines_gt_100pct": 36,
}

PRIMARY_GEN = "gem"
PRIMARY_LOAD = "masterplan"
