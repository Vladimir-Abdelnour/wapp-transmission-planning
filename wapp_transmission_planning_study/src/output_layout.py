"""Where study outputs and the repo archive live after the 6 Nov 2026 cleanup."""

from __future__ import annotations

from pathlib import Path

from .config import STUDY_ROOT

REPO_ROOT = STUDY_ROOT.parent
ARCHIVE_ROOT = REPO_ROOT / "archive"

OUTPUTS_DIR = STUDY_ROOT / "outputs"
# Current Tam-facing DC OPF (topology-corrected, 6 Nov 2026).
DCOPF_CASE_STUDIES_DIR = OUTPUTS_DIR / "dcopf_topology_corrected"

LEGACY_PF_STUDIES = ARCHIVE_ROOT / "02_legacy_pf_studies"
LEGACY_AC_PF_STUDY = LEGACY_PF_STUDIES / "wapp_ac_pf_study"
LEGACY_DC_PF_STUDY = LEGACY_PF_STUDIES / "wapp_dc_pf_study"
TAM_RESEARCH_DIR = LEGACY_PF_STUDIES / "wapp_tam_review_research"

TX_ARCHIVE = ARCHIVE_ROOT / "03_transmission_study_outputs"
ARCHIVE_LAYERS = TX_ARCHIVE / "2026-08_layers_1-4_and_island_audit"
TAM_REVIEW_DIR = TX_ARCHIVE / "2026-08_tam_review_problems_a_j"
ISLAND_AUDIT_DIR = ARCHIVE_LAYERS / "island_audit"
LAYER3_DIR = ARCHIVE_LAYERS / "layer3_min_shed_opf"
LAYER2_DIR = ARCHIVE_LAYERS / "layer2_fixed_dcpf"

# Older name used by email-figure script.
ARCHIVE_PREVIOUS_RUNS = ARCHIVE_LAYERS
