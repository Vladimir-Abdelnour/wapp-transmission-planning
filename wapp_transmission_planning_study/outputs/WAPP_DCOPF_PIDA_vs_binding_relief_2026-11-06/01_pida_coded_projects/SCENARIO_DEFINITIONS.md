# Scenario definitions

Study year of the reference network is the OSM / PyPSA-Earth topology used in `wapp_elec.nc`,
with the 2013-03-16 18:00 snapshot treated as a representative 2018 stress hour.
Corridors that OpenStreetMap already contains are in the reference case.
Results for second-circuit scenarios measure reinforcement, not first-time interconnection.
CLSG is already in that reference network and is not doubled or removed.
Ratings are not assigned from simulated flows.

| Scenario | Intervention | What the code changes |
|---|---|---|
| baseline | reference network | Assets already in the reference network, including commissioned corridors present in OpenStreetMap. |
| ci_ghana | voltage upgrade of an existing circuit | CI–GH 225 kV interconnector uprated to 330 kV (Aboisso – Prestea) |
| ghana_togo_benin | additional circuit on an existing corridor | Second 330 kV circuit on the Tema – Momé Hagou – Sakété coastal corridor |
| nigeria_niger_benin_togo_burkina | mixed: upgrade plus new corridor | Birnin Kebbi – Zabori – Gorou Banda – Ouagadougou 330 kV uprate, plus new BF–NE and NE–BJ 330 kV ties |
| all_upgrades | mixed: upgrade plus new corridor | CI–GH, Ghana–Togo–Benin, and North Core applied together |
