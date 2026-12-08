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
| ng_north_132 | additional circuit on an existing corridor | Second 132 kV circuit on the northern Nigerian cut (lines 183 and 120) |
| ng_east_132 | additional circuit on an existing corridor | Second 132 kV circuit on the eastern Nigerian cut (lines 192 and 113) |
| ng_south_132 | additional circuit on an existing corridor | Second 132 kV circuit on the southern Nigerian cut (line 193) |
| ng_kebbi_132 | additional circuit on an existing corridor | Second 132 kV circuit on the Birnin Kebbi cut (line 199) |
| ci_90kv_333 | additional circuit on an existing corridor | Second 90 kV circuit on the Côte d'Ivoire cut (line 333) |
| surveyed_binding | additional circuit on an existing corridor | Second circuits on all seven OSM binding branches (excludes synthetic ties) |
| all_binding_relief | additional circuit on an existing corridor | Second circuits on OSM binding branches; synthetic ties are doubled after topology repair |

These scenarios are an **amendment**, not a replacement of the PIDA set.
Line ids are the nine WAPP-peak binding branches. Two of the nine
(`tie_sn3_102_295`, `tie_sn10_337_51`) are topology-repair ties with
assumed 132 kV ratings. `surveyed_binding` omits them;
`all_binding_relief` includes them.
