# Binding constraint audit (layer 3b)

Primary OPF objective is **minimum SN0 load shedding**, not VOLL = 8000 €/MWh.
This note explains why the six coded PIDA transmission scenarios restore **0 MW**
relative to constrained baseline in layer 3.

## Checklist buses (archived OPF decomposition)

Buses `280, 104, 97, 340, 127, 493, 313, 308, 324, 113, 505, 382` were the 12 SN0 congestion-shedding sites
under the legacy VOLL OPF. Min-shed OPF need not reproduce that exact bus list:
generators cost 0 in the primary objective, so the solver may pick a different vertex
of the same min-shed set. Layer 3 constrained baseline sheds **777.7 MW** on 11 SN0 buses
(overlap with the VOLL 12: 97, 313, 324, 308, 382). The MW total matches the archived
congestion component (~779 MW). Paths below still use the VOLL 12 as a geographic checklist.

## Top binding / near-limit SN0 lines (constrained baseline)

| Line | Loading | Shadow price | Constraint |
|------|--------:|-------------:|------------|
| `183` | 1.000 | -1.617844849931693 | Line-fix-s-upper |
| `193` | 1.000 | 1.0 | Line-fix-s-lower |
| `192` | 1.000 | -1.0 | Line-fix-s-upper |
| `333` | 1.000 | -1.0 | Line-fix-s-upper |
| `199` | 1.000 | -1.0 | Line-fix-s-upper |
| `120` | 1.000 | 1.0 | Line-fix-s-lower |

## Shortest electrical paths from shedding buses to major generation

| Shed bus | Nearest major gen bus | Hops | Path lines (first 8) |
|----------|----------------------:|-----:|----------------------|
| `280` | `53` | 10 | `174`, `173`, `124`, `125`, `175`, `193`, `trafo:transf_387_0`, `157` |
| `104` | `57` | 7 | `204`, `180`, `246`, `120`, `trafo:transf_30_0`, `69`, `68` |
| `97` | `27` | 3 | `199`, `trafo:transf_52_0`, `96` |
| `340` | `57` | 6 | `254`, `trafo:transf_241_0`, `183`, `trafo:transf_30_0`, `69`, `68` |
| `127` | `57` | 5 | `246`, `120`, `trafo:transf_30_0`, `69`, `68` |
| `493` | `112` | 6 | `250`, `191`, `192`, `trafo:transf_208_0`, `112`, `85` |
| `313` | `57` | 4 | `183`, `trafo:transf_30_0`, `69`, `68` |
| `308` | `53` | 9 | `173`, `124`, `125`, `175`, `193`, `trafo:transf_387_0`, `157`, `84` |
| `324` | `112` | 5 | `191`, `192`, `trafo:transf_208_0`, `112`, `85` |
| `113` | `27` | 5 | `202`, `200`, `199`, `trafo:transf_52_0`, `96` |
| `505` | `144` | 9 | `322`, `313`, `334`, `333`, `trafo:transf_284_0`, `300`, `344`, `347` |
| `382` | `144` | 6 | `333`, `trafo:transf_284_0`, `300`, `344`, `347`, `trafo:transf_105_0` |

## Project vs cutset intersection

### Baseline (no project) (`baseline`)

- Modified lines/ties: `none`
- Intersection with binding set: `none`
- Intersection with shedding-bus paths: `none`
- **Outcome —** — reference

### CI–Ghana (`ci_ghana`)

- Modified lines/ties: `['325']`
- Intersection with binding set: `none`
- Intersection with shedding-bus paths: `none`
- **Outcome A** — Project corridors do not intersect the recorded binding lines or shedding-bus shortest paths.

### Ghana–Togo–Benin (`ghana_togo_benin`)

- Modified lines/ties: `['12', '474', '486', '487', '546']`
- Intersection with binding set: `none`
- Intersection with shedding-bus paths: `none`
- **Outcome A** — Project corridors do not intersect the recorded binding lines or shedding-bus shortest paths.

### North Core (NG–NE–BJ/TG–BF) (`nigeria_niger_benin_togo_burkina`)

- Modified lines/ties: `['141', '142', '31']`
- Intersection with binding set: `none`
- Intersection with shedding-bus paths: `none`
- **Outcome A** — Project corridors do not intersect the recorded binding lines or shedding-bus shortest paths.

### CLSG (`clsg`)

- Modified lines/ties: `['47', '48', '50', '51', '52', '53', '55', '57', '59', '61']`
- Intersection with binding set: `none`
- Intersection with shedding-bus paths: `none`
- **Outcome A** — Project corridors do not intersect the recorded binding lines or shedding-bus shortest paths.

### All upgrades (`all_upgrades`)

- Modified lines/ties: `['12', '141', '142', '31', '325', '47', '474', '48', '486', '487', '50', '51', '52', '53', '546', '55', '57', '59', '61']`
- Intersection with binding set: `none`
- Intersection with shedding-bus paths: `none`
- **Outcome A** — Project corridors do not intersect the recorded binding lines or shedding-bus shortest paths.

## Classification rule

- **Outcome A:** the coded project does not touch the bottlenecks that isolate the 12 SN0 load pockets.
- **Outcome B:** the coded project should have been in a position to help, but min-shed still restores 0 MW.

This audit **does not** edit `data/wapp_projects.yaml` to force a positive restoration.

Legacy VOLL OPF tables remain in `archive/02_legacy_pf_studies/wapp_dc_pf_study/outputs_opf_decomposition/` for comparison only.
