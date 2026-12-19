# Repository & Evidence Audit — IME310 PBL Final Defense

**Date:** 2026-12-18  
**Project:** Transformer Tank Manufacturing Line — Facility Layout & Material Flow Optimization  
**Reference:** Fikry & Zamzam (2026), *Applied System Innovation*, 9(7), 156.

---

## 1. Existing Functionality & Reusable Modules

| Module | Path | Role | Reusable? |
| :--- | :--- | :--- | :--- |
| MILP Optimizer | `flp-milp-benchmark/src/milp_model.py` | Exact continuous FLP (`D1`–`D10`) in PuLP + HiGHS | Yes (read-only outputs consumed) |
| MILP Coordinates | `flp-milp-benchmark/outputs/coordinates/*.csv` | 5 solved Optimal layouts (`S1`–`S4` + `40 m/min`) | Yes (`S1_Fixed_0m.csv` for Layout View) |
| Aisle Geometry | `flp-milp-benchmark/data/aisles.json` | `140m × 570m` floor, T-shaped restricted aisle | Yes (Physical Layout View) |
| Flow Matrix | `flp-milp-benchmark/data/flows.csv` | From-To material flow inputs | Yes (Evidence package) |
| SimPy Engine | `flp-simpy-baseline/simpy_baseline/` | Deterministic DES (`14` active stations, `3` parallel welders, `5` buffers, optional `OverheadCrane`) | Yes (extended minimally with optional hooks) |
| Simulation Config | `flp-simpy-baseline/data/simulation_config.json` | Clock (`364 h/mo`), warm-up (`140 h`), arrival scenarios | Yes |
| Station Inputs | `flp-simpy-baseline/data/stations.csv` | Table 4 actual times (4) + Figure 9/10 derived times (11) | Yes |
| Baseline Results | `flp-simpy-baseline/results/S0_baseline/` | Verified `S0` outputs (`419 tanks/mo`, `100%` Fin Folding util) | Preserved untouched |

## 2. Confirmed, Derived, and Assumed Data

- **Confirmed / Published (`Table 4`):** `fin_folding` = `52.2 min` (`0.87 h`, actual output `418/mo`), `rib_welding` = `50.1 min` (`0.835 h`, `436/mo`), `shot_blasting` = `46.2 min` (`0.77 h`, `469/mo`), `spot_welding` = `22.2 min` (`0.37 h`, `491/mo`). Operating schedule: `2 shifts/day × 7 h/shift × 26 days/mo = 364 h/mo = 21,840 min/mo`.
- **Derived (`Figures 9 & 10`):** `assembly` (`36.8035 min`), `welding_1` (`179.5322 min`), `welding_2` (`181.0667 min`), `welding_3` (`90.8299 min`), `testing` (`27.3000 min`), and 6 painting stations (`washing_mc` `3.5587`, `furnace` `12.1875`, `first_powder_coating` `3.9488`, `chemical_treatment_1` `29.7375`, `second_powder_coating` `3.8512`, `chemical_treatment_2` `29.7375`). Formula: $t_k = (U_k / 100) \times (21840 / X_k)$.
- **Experimental Assumptions (`A01`–`A13`):**
  - Compressed operating-time clock (`364 h/mo`).
  - `140 h` warm-up (`8,400 min`) additional to `364 h` measurement (`[8400, 30240]`).
  - Provisional `capacity = 1` per named station; `welding_1/2/3` as 3-server FCFS parallel pool.
  - `1 entity = 1 finished tank` (does not split `Flow = 4` links).
  - Unbounded queues (`default_buffer_capacity = None`); no blocking modeled.
  - Rework branches (`rust_check`, `weld_defect_check`) disabled (`p = 0.0`).
  - `spot_welding` excluded from nominal tank route (`UNMAPPED`).

## 3. Critical Discrepancies & Unresolved Issues (`G01`–`G17`)

1. **Fin Folding Baseline Discrepancy (`52.2` vs `53.38 min`):** Our verified baseline uses Table 4's `52.2 min` (`0.87 h`). The paper's laser-cutting activity study cites `53.38 → 39.03 min` (`−14.35 min`). Both bases are kept strictly separate: primary intervention uses `39.03 min`; sensitivity uses `52.2 - 14.35 = 37.85 min`.
2. **Distance Basis Mismatch:** MILP uses centroid-to-centroid Manhattan distances across `38–172 m` blocks; SimPy `S0` uses Table A3 edge/I/O spans (`153.27 m` internal sum). Direct comparisons across bases are invalid without normalization.
3. **Cost Calibration Mismatch:** `S1`–`S4` use Table A6/A3 calibrated rates (`17,139.66–17,403.24 L.E.`), while `S1_Fixed_0m_40m_per_min` uses Table A5 rates `/ 40` (`4,347.65 L.E.`).
4. **Unassigned Crane & Speed:** `crane_required_links` is empty in `S0`. Enabling the crane in `Factory Flow Lab` is clearly labeled as a controlled what-if experiment.
5. **Unpublished Machine Capacities:** Hypothetical capacity expansions (`capacity = 2` on `rib_welding`, `shot_blasting`, etc.) are explicitly labeled as hypothetical engineering interventions.

## 4. Proposed Implementation Files

- `flp-simpy-baseline/simpy_baseline/` — Minimal optional hooks (`event_logger`, `station_overrides`) preserving 100% baseline compatibility.
- `final_defense/event_logger.py` — Lightweight chronological event collector for simulation replay.
- `final_defense/bottleneck_analysis.py` — Analytical capacity + controlled SimPy bottleneck migration experiments + precomputed replay JSON generator.
- `final_defense/serve.py` — Local stdlib HTTP server serving `Factory Flow Lab` + optional `/api/run` live SimPy execution.
- `final_defense/web/` — Offline-capable HTML/CSS/JS + SVG interactive demonstrator.
- `final_defense/generate_evidence.py` — Presentation-ready SVG/PNG charts & summary docs.
- `final_defense/tests/test_final_defense.py` — Verification & acceptance tests.
