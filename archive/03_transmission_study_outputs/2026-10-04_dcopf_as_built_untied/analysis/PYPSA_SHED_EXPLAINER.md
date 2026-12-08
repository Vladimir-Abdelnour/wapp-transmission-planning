# Why the PyPSA case sheds about 11,358 MW

The PyPSA-Earth / GEGIS snapshot puts **28,004 MW** of load on the interconnected network
(SN0) and **29,782 MW** on the whole system. Constrained min-shed
DC OPF serves **16,646 MW** and sheds **11,358.4 MW** (40.6% of SN0 load).
Installed capacity on that same subgraph is **31,289 MW**, and the unconstrained OPF
(thermal limits relaxed) sheds **0.00 MW**. Generation capacity on SN0 can cover the
snapshot. The shed is the cost of moving power through lines held at `s_nom`.

The OPF gives load-shedding a marginal cost of 1 and every other generator a cost of 0, so it
sheds only where a thermal limit blocks a cheaper dispatch. Lines are capped at `|p0| ≤ s_nom`,
which is why the loading tables top out at 1.0 p.u. even while hundreds of megawatts remain
unserved. Shedding concentrates on buses behind those binding corridors:

- LR: 2,381.1 MW
- ML: 1,687.7 MW
- GW: 1,664.7 MW
- BF: 1,559.8 MW
- GN: 1,415.1 MW
- GH: 942.0 MW
- CI: 802.5 MW
- NG: 614.8 MW
- SN: 177.0 MW
- SL: 69.3 MW
- TG: 44.3 MW

Largest buses:

- bus 22 (LR): 1,606.5 MW
- bus 236 (ML): 1,164.5 MW
- bus 129 (GW): 814.6 MW
- bus 18 (LR): 774.6 MW
- bus 245 (BF): 749.3 MW
- bus 521 (GH): 637.9 MW
- bus 183 (GN): 566.0 MW
- bus 342 (GW): 552.2 MW
- bus 174 (GN): 540.8 MW
- bus 401 (CI): 393.6 MW
- bus 468 (BF): 305.9 MW
- bus 128 (GW): 297.9 MW
- bus 465 (ML): 291.0 MW
- bus 501 (CI): 210.1 MW
- bus 199 (GH): 196.1 MW
- bus 10 (BF): 145.4 MW
- bus 416 (GN): 135.9 MW
- bus 313 (NG): 113.1 MW
- bus 63 (NG): 110.1 MW
- bus 241 (ML): 109.4 MW

Niger–Benin–Togo–Burkina Faso cuts SN0 min-shed by **-1,051 MW**
(to 10,307.6 MW) while lines above 85% go from
**98** to **106**.
All upgrades cuts shed by **-1,044 MW** and moves the
congested count from **98** to
**100**. Serving load that the baseline had shed pushes other
corridors over the 85% mark, so the congested count can rise while shedding falls.

- High regional load on SN0, not a generator-capacity shortfall, produces the ~11 GW shed.
- Unconstrained shedding near zero is the check that capacity and the DC model can balance.
- A project can lower min-shed and raise the number of lines above 85% at the same time.
