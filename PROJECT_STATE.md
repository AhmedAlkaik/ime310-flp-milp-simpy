# Project State & Cross-Module Audit (`IME 310` — Transformer Tank FLP)

**Last Audited:** 2026-12-05  
**Reference Paper:** I. Fikry & N. Zamzam (2026), *"An Integrated Decision-Support Workflow for Facility Layout Planning"*, *Applied System Innovation*, 9(7), 156.

---

## 1. Current State of Both Modules

| Aspect | MILP Optimization (`flp-milp-benchmark/`) | Discrete-Event Simulation (`flp-simpy-baseline/`) |
| :--- | :--- | :--- |
| **Role** | Exact continuous layout optimization (`D1`–`D10`) | Deterministic `S0` baseline DES (`raw_material_input` $\to$ `D10`) |
| **Toolchain** | Python `3.14`, `PuLP 4.3.1` + `HiGHS 1.16.1`, `Matplotlib`, `pytest` | Python `3.14`, `SimPy >= 4.1.0`, `Pandas`, `NumPy`, `Matplotlib`, `pytest` |
| **Scope** | 10 production departments (`D1`–`D10`), 9 sequential links (`Warehouse` excluded) | 14 active stations (`15` in data; `spot_welding` excluded), 5 buffers, `Warehouse` included (`WAREHOUSE -> D1`) |
| **Completion Status** | **Complete & Verified:** All 5 scenarios solved to proven `Optimal` ($\le 0.01\%$ MIP gap); `5/5` geometric feasibility tests pass | **Verified `S0` Prototype (Uncalibrated):** 3 simulation runs executed (`Scenario A`, `Scenario B`, `Sensitivity Fully Derived`); `17` unit tests + `9/9` pilot checks; 7 PNG charts generated; 17 open data gaps (`G01`–`G17`) logged |
| **Primary Outputs** | `outputs/benchmark_summary.csv`, `outputs/coordinates/*.csv` (5 files), `outputs/layouts/*.png` (5 plots) | `results/S0_baseline/` (+ `scenario_b_charter_530/` & `sensitivity_fully_derived/`), `scenario_comparison.csv`, `visualizations/*.png` (7 plots) |

Root directory also contains merged repository files:
- `.gitignore` — root Python, virtualenv, pytest, IDE, solver log, and `.tmp` exclusions.
- `README.md` — combined project overview linking `flp-milp-benchmark/` and `flp-simpy-baseline/` with root run/test commands.
- `requirements.txt` — unified dependency list (`pulp>=2.8.0`, `highspy>=1.7.0`, `simpy>=4.1.0`, `pandas>=2.0.0`, `numpy>=1.24.0`, `matplotlib>=3.7.0`, `pytest>=7.4.0`).

---

## 2. Inventory of Files Added by Hamed (`flp-simpy-baseline/`)

### Entry Point & Module Documentation
- `flp-simpy-baseline/README.md`: Module overview, `S0` prototype status disclaimer (`G01`–`G17`), doc index, and root `pytest` / `run_baseline.py` commands.
- `flp-simpy-baseline/run_baseline.py`: CLI wrapper adding `flp-simpy-baseline/` to `sys.path` and calling `simpy_baseline.main.main()`.

### Input Data (`flp-simpy-baseline/data/` — 13 Validated Files)
- `simulation_config.json`: Master JSON defining `compressed_operating_time` clock (`364 h/mo`), warm-up (`140 h`), measurement (`364 h`), arrival scenarios, nominal `0.0` rework defaults, and `D10` exit boundary.
- `stations.csv`: 15 workstations with Table 4 actual times (4 stations), Figure 9/10 derived times (11 stations), provisional runtime inputs, and data-provenance tags.
- `routing_nodes.csv`: 24 graph nodes covering source, 5 buffers, 14 active stations, `spot_welding` (unmapped), `tank_welding_pool`, 2 decision nodes (`rust_check`, `weld_defect_check`), and 2 disabled rework nodes (`manual_sanding`, `re_welding_fix`).
- `routing_edges.csv`: 26 directed edges with activation conditions (`ALWAYS`, `NO_RUST`, `NO_DEFECT`, `OPTIONAL_STAGING`, and disabled rework edges).
- `resources.csv`: Provisional `capacity = 1` per named station and FCFS dispatch metadata (`tank_welding_pool` candidate parallel group for `welding_1/2/3`).
- `buffers.csv`: 5 buffers (`warehouse_buffer`, `raw_material_buffer` [`D1`], `welded_ribs_buffer` [`D3`], `testing_waiting_buffer` [`D7`], `painted_tanks_storage` [`D10`]), all set to `UNBOUNDED_PROVISIONAL`.
- `transport_links.csv`: 10 area-to-area links (`WAREHOUSE->D1` through `D9->D10`) storing Table A3 distances, Table A4 reported times, `distance / 40` times, and their discrepancies (`handling_resource=UNSPECIFIED`, `crane_required=UNKNOWN`).
- `branching_rules.csv`: Decision probabilities for `rust_check` (`0.0` rust default), `rust_size_check` (`NaN`), and `weld_defect_check` (`0.0` defect default).
- `arrival_scenarios.csv`: Defines `PILOT_UNLIMITED_SUPPLY`, `CHARTER_DEMAND_530_PER_MONTH` (`41.2075 min`), and a guard entry blocking misuse of `448/mo` as an arrival rate.
- `performance_targets.csv`: Keeps Figure 9 FlexSim outputs, Table 4 actual outputs, and Table 5 FlexSim outputs in separate columns across all 15 stations.
- `departments.csv`: Reference table of `D1`–`D10` names and Table 6 dimensions (`width_m`, `height_m`).
- `station_department_mapping.csv`: Maps the 15 stations to `D2`, `D4`, `D5`, `D6`, `D8`, `D9` (leaving `spot_welding` blank / `NEEDS_CONFIRMATION`).
- `data_gaps.csv`: Structured register of 17 unresolved paper/charter data gaps (`G01`–`G17`).

### Documentation (`flp-simpy-baseline/docs/`)
- `simulation_methodology.md`: Explains simulation boundary, nominal routing, single/parallel/crane resources, `provisional_hybrid` vs. `fully_derived` modes, Scenario A/B arrivals, clock, and KPI definitions.
- `simulation_data_dictionary.md`: Schema, units, primary keys, and missing-value rules for all 13 input files and 14 output artifacts.
- `simulation_assumptions.md`: Lists active assumptions `A01`–`A13`, structural limitations, and 6 unresolved research questions.
- `simulation_validation.md`: Summarizes software verification (`17/17` unit tests, `9/9` pilot checks), circularity of `fully_derived`, Table 4 actual error (`0.24%`–`10.87%`), and Figure 9/10 FlexSim benchmark gaps.
- `simulation_source_traceability.md`: Maps every input file and formula to Fikry & Zamzam (2026) tables/figures/pages and classifies each as `PUBLISHED`, `DERIVED`, or `ASSUMED`.
- `integration_specification.md`: Defines the formal contract for feeding `flp-milp-benchmark` coordinate CSVs and `benchmark_summary.csv` into SimPy via Manhattan distances and unified comparison outputs.

### SimPy Engine (`flp-simpy-baseline/simpy_baseline/`)
- `__init__.py`: Package initializer.
- `config.py`: `SimulationConfig` and `AssumptionRecord` dataclasses; loads `simulation_config.json`, holds toggles/scenarios, and builds `assumption_log`.
- `data_loader.py`: `BaselineDataPack` loader and strict validator (`validate_data_pack`) checking column schemas, `hr -> min` conversions, positive service times, node/edge integrity, and preventing `448/mo` arrival misuse.
- `routing.py`: `RoutingGraph` builder filtering `routing_edges.csv` by config flags, building the linear nominal path, and verifying graph connectivity and active service times.
- `resources.py`: Implements `StationServer` (single-server FCFS `simpy.Resource`), `TankWeldingPool` (3-server shared FCFS `simpy.Store` preserving distinct welder times), and `OverheadCrane` (`capacity=1` FCFS resource, unassigned in `S0`).
- `transport.py`: `TransportManager` mapping node transitions to `(from_area, to_area)` pairs, supporting `NONE`, `TABLE_A4`, and `SPEED_40` delay modes plus optional `OverheadCrane` dispatch.
- `source.py`: `PullTrigger` and `run_source_process()` implementing pull-based `unlimited_supply` (releases next tank when prior tank starts `fin_folding`) and `charter_530_per_month` (`41.2075 min` fixed interarrival).
- `tank_process.py`: `run_tank_process()` SimPy generator tracing one tank entity through buffers, transport links, stations, WIP zone enter/exit hooks, and `painted_tanks_storage` exit.
- `monitoring.py`: `TimeWeightedWIPTracker`, `StationMonitor` (boundary-clipped utilization inside `[8400, 30240]`), `EntityRecord` (cohorts: `warmup_completed`, `warmup_carryover`, `fully_observed_measurement`), and `SimulationMonitor`.
- `factory.py`: `TransformerTankFactory` wiring routing, monitors, stations, welding pool, crane, transport, and pull trigger, and printing startup assumption warnings.
- `simulation.py`: `run_simulation()` executing `env.run(until=30240)`, finalizing WIP integrals, asserting post-run mathematical invariants (`_validate_post_run`), and calling `build_simulation_outputs()`.
- `statistics.py`: Computes system/station/queue/WIP/utilization/validation tables and exports 13 CSVs + `run_summary.json`.
- `plots.py`: Generates 7 diagnostic PNG charts in `results/S0_baseline/visualizations/`.
- `main.py`: Runs programmatic pilot tests (`TEST_1`–`TEST_8`), executes Scenario A (`TEST_9`), generates the 7 charts, runs Scenario B (`530/mo`) and Sensitivity (`fully_derived`), and exports `scenario_comparison.csv`.

### Unit Tests (`flp-simpy-baseline/tests/` — 17 Test Functions)
- `test_data_validation.py` (6 tests): Schema loading, `NaN` preservation, storage non-station rule, Table 4 vs. derived separation, A4 vs. `40 m/min` separation, invalid unit error.
- `test_single_machine.py` (2 tests): Single job completion (`52.20 min`) and multi-job FCFS ordering.
- `test_serial_stations.py` (1 test): Downstream queueing wait across 2 serial machines.
- `test_parallel_welding.py` (1 test): Concurrent 3-welder execution and FCFS pool dispatch.
- `test_crane_fcfs.py` (1 test): Isolated synthetic `OverheadCrane` FCFS wait and utilization (`45.0%`).
- `test_utilization.py` (1 test): Utilization clipping across warm-up and horizon boundaries (`50.00%`).
- `test_wip.py` (2 tests): Exact time-weighted WIP integration excluding warm-up (`2.0000`) and negative-WIP assertion.
- `test_routing.py` (3 tests): Exclusion of `spot_welding`/rework in nominal route, validation failure if activated improperly, and clean 2,000-min integrated pilot run.

### Simulation Outputs (`flp-simpy-baseline/results/S0_baseline/`)
- Primary Scenario A files: `system_results.csv`, `station_results.csv`, `queue_statistics.csv`, `wip_statistics.csv`, `utilization_statistics.csv`, `entity_log.csv`, `assumption_log.csv`, `pilot_tests.csv`, `station_capacity_sanity_check.csv`, `validation_actual_factory.csv`, `validation_flexsim_benchmark.csv`, `validation_comparison.csv`, `run_summary.json`.
- Subfolders with identical per-run schemas: `scenario_b_charter_530/` and `sensitivity_fully_derived/`.
- Cross-run table: `scenario_comparison.csv`.
- Charts (`visualizations/`): `01_production_routing_diagram.png` through `07_actual_vs_simpy_validation.png`.

---

## 3. Exact SimPy Parameters, Assumptions, and Processing Times

### Clock, Horizon & Scenarios
- **Clock Mode (`A01`):** `compressed_operating_time` (`2 shifts/day × 7 h/shift × 26 days/month = 364 h/month = 21,840 min`).
- **Horizon (`A02`):** `8,400 min` (`140 h`, 10 days) warm-up `[0, 8400)` + `21,840 min` (`364 h`) measurement `[8400, 30240]` = `30,240 min` (`504 h`).
- **Arrival Scenarios (`A12`):**
  - *Scenario A (`unlimited_supply`):* Pull-based release; Tank 1 spawns at `t = 0`, each subsequent tank spawns when the prior tank starts service at `fin_folding`.
  - *Scenario B (`charter_530_per_month`):* Deterministic interarrival = `21,840 / 530 = 41.2075 min` (arrival rate `530/mo` > bottleneck capacity `418.39/mo`, $\rho = 1.267$, unstable queue growth).
- **Routing & Resource Defaults (`A04`–`A11`, `A13`):**
  - `capacity = 1` FCFS per named station; `welding_1/2/3` grouped in `TankWeldingPool` (`FCFS_NEXT_FREE`, `ID_ORDER`).
  - `include_spot_welding = False`, `enable_welded_ribs_staging = False` (bypass `D3`), `rust_present_probability = 0.0`, `welding_defect_probability = 0.0`.
  - Painting order inside `D9` (`A08`): `washing_mc -> furnace -> first_powder_coating -> chemical_treatment_1 -> second_powder_coating -> chemical_treatment_2`.
  - Transport (`A11`): `TABLE_A4` delays directly (`9.53` + `2.20` + `8.60` + `3.92` + `1.22` + `2.60` + `3.07` + `1.93` + `3.61` + `1.31 = 37.99 min/tank` total including `WAREHOUSE -> D1`; `28.46 min/tank` internal `D1 -> D10`); `crane_required_links = []`.
  - Entity model (`A13`): `1 entity = 1 finished tank` (does not split `Flow = 4` links into 4 parts).

### Station Processing Times (`stations.csv`)
Derived formula: $t_k^{\text{derived}} = \frac{U_k^{\text{Fig10}}}{100} \times \frac{364 \times 60}{X_k^{\text{Fig9}}}$.

| `station_id` | Dept | Table 4 Time (`min`) | Derived Fig 9/10 (`min`) | `provisional_hybrid` Used (`min`) | Basis |
| :--- | :--- | ---: | ---: | ---: | :--- |
| `fin_folding` | `D2` | **52.2** (`0.87 h`) | 47.4783 | **52.2** | `TABLE4_ACTUAL` |
| `rib_welding` | `D2` | **50.1** (`0.835 h`) | 44.3476 | **50.1** | `TABLE4_ACTUAL` |
| `spot_welding` | `UNCONFIRMED` | **22.2** (`0.37 h`) | 8.5461 | *(Excluded)* | `EXCLUDED_UNMAPPED` |
| `assembly` | `D4` | — | 36.8035 | **36.8035** | `DERIVED_FIG9_FIG10` |
| `welding_1` | `D5` | — | 179.5322 | **179.5322** | `DERIVED_FIG9_FIG10` |
| `welding_2` | `D5` | — | 181.0667 | **181.0667** | `DERIVED_FIG9_FIG10` |
| `welding_3` | `D5` | — | 90.8299 | **90.8299** | `DERIVED_FIG9_FIG10` |
| `shot_blasting` | `D6` | **46.2** (`0.77 h`) | 43.7773 | **46.2** | `TABLE4_ACTUAL` |
| `testing` | `D8` | — | 27.3000 | **27.3000** | `DERIVED_FIG9_FIG10` |
| `washing_mc` | `D9` | — | 3.5587 | **3.5587** | `DERIVED_FIG9_FIG10` |
| `furnace` | `D9` | — | 12.1875 | **12.1875** | `DERIVED_FIG9_FIG10` |
| `first_powder_coating` | `D9` | — | 3.9488 | **3.9488** | `DERIVED_FIG9_FIG10` |
| `chemical_treatment_1` | `D9` | — | 29.7375 | **29.7375** | `DERIVED_FIG9_FIG10` |
| `second_powder_coating` | `D9` | — | 3.8512 | **3.8512** | `DERIVED_FIG9_FIG10` |
| `chemical_treatment_2` | `D9` | — | 29.7375 | **29.7375** | `DERIVED_FIG9_FIG10` |

---

## 4. Current Simulation Results (`results/S0_baseline/`)

### System-Level Comparison Across All 3 SimPy Runs (`scenario_comparison.csv`)

| Metric | Scenario A (`Unlimited_Hybrid`) | Scenario B (`Charter530_Hybrid`) | Sensitivity (`Unlimited_FullyDerived`) |
| :--- | ---: | ---: | ---: |
| **System Throughput (364 h)** | **419** tanks | **419** tanks | **460** tanks |
| **Total Completed (504 h)** | 571 tanks | 571 tanks | 628 tanks |
| **Abs. % Error vs. 448 Ref** | `6.47%` | `6.47%` | `2.68%` (circular) |
| **Avg System CT (meas. / fully obs.)** | `514.23` / `513.99 min` | `4,442.03` / `4,727.61 min` | `492.92` / `492.72 min` |
| **Avg Production CT (meas. / fully obs.)** | `502.50` / `502.26 min` | `4,430.30` / `4,715.88 min` | `481.19` / `480.99 min` |
| **Avg Total In-Process WIP** | **9.6239** tanks | **107.5205** tanks (unstable) | **10.1350** tanks |
| **Avg Raw Material Inv. WIP** | `0.2247` tanks | `0.2847` tanks | `0.2471` tanks |
| **Avg Painting Line WIP (`D9`)** | `1.5901` tanks | `1.5901` tanks | `1.7486` tanks |
| **Crane Utilization** | `0.0%` | `0.0%` | `0.0%` |

### Station Utilization & V&V % Error (Primary Scenario A vs. Benchmarks)

| Station | SimPy Output | Table 4 Actual | Abs. % Error vs. Table 4 | Fig. 9 FlexSim | Abs. % Error vs. Fig. 9 | SimPy Util % | Fig. 10 Util % |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `fin_folding` | 419 | 418 | **0.24%** ($\le 10\%$) | 460 | 8.91% | **100.00%** | 100.0% |
| `rib_welding` | 419 | 436 | **3.90%** ($\le 10\%$) | 458 | 8.52% | 95.97% | 93.0% |
| `shot_blasting` | 418 | 469 | **10.87%** ($> 10\%$) | 449 | 6.90% | 88.51% | 90.0% |
| `spot_welding` | *(Excluded)* | 491 | — | 460 | — | — | 18.0% |
| `assembly` | 419 | — | — | 451 | 7.10% | 70.49% | 76.0% |
| `welding_1` | 105 | — | — | 118 | 11.02% | 85.93% | 97.0% |
| `welding_2` | 104 | — | — | 117 | 11.11% | 86.79% | 97.0% |
| `welding_3` | 209 | — | — | 214 | 2.34% | 86.96% | 89.0% |
| `testing` | 418 | — | — | 448 | 6.70% | 52.34% | 56.0% |
| `washing_mc` | 418 | — | — | 448 | 6.70% | 6.81% | 7.3% |
| `furnace` | 418 | — | — | 448 | 6.70% | 23.33% | 25.0% |
| `first_powder_coating` | 418 | — | — | 448 | 6.70% | 7.56% | 8.1% |
| `chemical_treatment_1` | 418 | — | — | 448 | 6.70% | 57.01% | 61.0% |
| `second_powder_coating` | 418 | — | — | 448 | 6.70% | 7.37% | 7.9% |
| `chemical_treatment_2` | 419 | — | — | 448 | 6.47% | 56.93% | 61.0% |

- **Why `shot_blasting` shows `10.87%` error:** In a closed 1-to-1 serial line capped by `fin_folding` (`21,840 / 52.2 = 418.39/mo`), downstream output cannot rise to `436 -> 469 -> 491` without rework loops, pre-existing WIP, or feeder streams.

---

## 5. Mismatches, Conflicts & Action Items for Clean MILP–SimPy Integration

### A. Current MILP Outputs (`flp-milp-benchmark/outputs/benchmark_summary.csv`)

| Scenario | Status | Optimal TMHC (L.E.) | Solve Time (s) | % vs. Internal Baseline (`4,342`) |
| :--- | :--- | ---: | ---: | ---: |
| `S1_Fixed_0m` | Optimal | 17,139.6642 | 70.66 | +294.74% |
| `S2_Fixed_2m` | Optimal | 17,403.2442 | 107.81 | +300.81% |
| `S3_Rotated_0m` | Optimal | 17,139.6642 | 99.45 | +294.74% |
| `S4_Rotated_2m` | Optimal | 17,403.2442 | 91.31 | +300.81% |
| `S1_Fixed_0m_40m_per_min` | Optimal | 4,347.6462 | 138.44 | +0.13% |

### B. Identified Mismatches & Gaps Between the Two Modules

1. **Centroid-to-Centroid MILP Distances vs. Baseline Table A3/A4 Distances (`153.27 m` vs. ~`530–650 m`):**
   - MILP evaluates **centroid-to-centroid** Manhattan distance $d_{ij} = |x_i - x_j| + |y_i - y_j|$ across 38–172 m tall department blocks, yielding ~`43–118 m` per transition.
   - SimPy `S0` uses Table A3 distances (e.g., `D1->D2 = 2.0 m`, `D3->D4 = 2.33 m`, internal sum `153.27 m` / `28.46 min` under `TABLE_A4`), which clearly represent edge/I/O-point spans rather than centroid spans.
   - **Impact:** Directly plugging MILP centroid $d_{ij}$ into `SimPy` with `40 m/min` changes internal transfer time to ~`13–16 min` (less than `TABLE_A4`'s `28.46 min`!), whereas comparing against `S0` in `SPEED_40` mode (`153.27 / 40 = 3.83 min`) would show an artificial *increase* in travel time. The SimPy integration adapter must evaluate `S0` and `S1`–`S4` on a **consistent distance & speed basis** (e.g., comparing `S0` `TABLE_A4` vs. parameterized speed sensitivity as noted in `integration_specification.md`, and/or comparing centroid-based `S0` if baseline coordinates are digitized).

2. **Two Different MILP Cost Calibrations (`Table A6/A3` vs. `40 m/min`):**
   - `S1`–`S4` use Table A6/A3 calibrated weights (`sum = 242.02 L.E./m`, yielding `17,139.66`–`17,403.24 L.E.`), while `S1_Fixed_0m_40m_per_min` uses Table A5 rates `/ 40.0` (`sum = 60.31 L.E./m`, yielding `4,347.65 L.E.`).
   - Importantly, `S1_Fixed_0m` and `S1_Fixed_0m_40m_per_min` produce **different optimal coordinates** (in `S1_Fixed_0m_40m_per_min`, both `D9` and `D10` sit below the horizontal aisle, whereas in `S1_Fixed_0m` only `D10` sits below it). The integration adapter must consume all 5 scenarios (including `S3_Rotated_0m`, `S4_Rotated_2m`, and `S1_Fixed_0m_40m_per_min`), not just `S1`/`S2`.

3. **Schema & Path Discrepancies in `integration_specification.md`:**
   - **Module paths:** `integration_specification.md` refers to `src/simulation/` and `data/simulation/`, whereas actual files live in `flp-simpy-baseline/simpy_baseline/` and `flp-simpy-baseline/data/`.
   - **Metadata fields:** `flp-milp-benchmark/outputs/benchmark_summary.csv` does not yet include `clearance_m`, `allow_rotation`, or `cost_basis` columns (required by Section 1B of `integration_specification.md`).
   - **`departments.csv` schemas:** MILP uses `id,app_id,name,width_m,height_m,source`; SimPy uses `department_id,department_name,width_m,height_m,source,notes`. Values for `D1`–`D10` match 100%, so any shared loader/adapter must normalize column names.

4. **`D3` (`Welded Ribs`) Staging & `Flow = 4` Multiplicity (`A09`, `A13`):**
   - MILP always optimizes a coordinate `(x_D3, y_D3)` and weights `D2->D3` and `D3->D4` by `flow_units = 4`.
   - SimPy `S0` disables `D3` staging (`bypass_d3_use_sum_a4 = True`), summing `D2->D3` + `D3->D4` into `rib_welding -> assembly`. For `S1`–`S4`, `TransportManager` must compute $d_{D2,D3}^{\text{Manhattan}} + d_{D3,D4}^{\text{Manhattan}}$ from the MILP coordinates (and decide whether `Flow = 4` multiplies transfer trips or represents 4 subcomponents per tank).

5. **Why Layout Changes Alone Won't Shift Throughput in Current `S0` Without Crane/Speed Coupling:**
   - In `S0` Scenario A, `fin_folding` is at `100.0%` utilization (`52.2 min/tank`) and pull-released, while `crane_required_links = []`. Changing inter-department transfer delays shifts **cycle time** (non-bottleneck transport latency) without altering `419 tanks/364h` throughput unless shared-crane contention (`OverheadCrane` on confirmed links) or feeder/rework constraints are activated.

### C. Checklist for Merging & Building the Integrated Runner
1. **Unify Root Configuration:** Keep root `.gitignore`, `requirements.txt`, and `README.md` from `feat/simpy-baseline-integration` cleanly merged with `flp-milp-benchmark/` (avoid duplicate/conflicting `requirements.txt` drift).
2. **Update `flp-milp-benchmark/outputs/benchmark_summary.csv` (or export `layout_metadata.json`):** Add `allow_rotation`, `clearance_m`, and `cost_basis` columns so SimPy reads scenario metadata directly without string-parsing filenames.
3. **Update `flp-simpy-baseline/docs/integration_specification.md`:** Fix stale `src/simulation/` and `data/simulation/` path references to `flp-simpy-baseline/simpy_baseline/` and `flp-simpy-baseline/data/`, and document all 5 MILP scenarios.
4. **Implement Layout-Driven `TransportManager` Mode:** Add `"MANHATTAN_PARAMETERIZED"` mode in `flp-simpy-baseline/simpy_baseline/transport.py` + a root integration script that feeds each `flp-milp-benchmark/outputs/coordinates/*.csv` into SimPy across explicit handling speeds (keeping `WAREHOUSE -> D1` fixed at baseline and keeping `results/S0_baseline/` untouched).
5. **Resolve Key Open Gaps Before Final Report (`G05`, `G06`, `G15`, `G17`):** Document crane-eligible links and speed sensitivity explicitly so layout improvements translate into both cycle-time and crane-utilization benchmarks.
