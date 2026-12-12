# MILP-to-SimPy Integration Specification (`S0` vs. `S1` & `S2`)

This contract defines the exact data interface between **Ahmed Hassan's MILP Layout Optimization module** and the **SimPy Simulation module (`flp-simpy-baseline/simpy_baseline/`)**, ensuring alternative layouts (`S1`, `S2`) can be evaluated cleanly without modifying production logic or overwriting `results/S0_baseline/`.

---

## 1. Required Input from the MILP Module

For each candidate optimized layout (e.g., `S1`, `S2`), the MILP module must export:

### A. `layout_coordinates.csv` (Canonical & MILP Module Mapping)

The existing `flp-milp-benchmark/outputs/coordinates/<scenario>.csv` files export the columns `id, app_id, name, x, y, w_eff, h_eff, rotated`. When consuming those files (or a canonical `layout_coordinates.csv`), the adapter maps them as follows:

| Canonical Integration Column | `flp-milp-benchmark` Column | Type | Unit | Description & Validation Rules |
|---|---|---|---|---|
| `department_id` | `id` | `str` | — | Must match `departments.csv` IDs (`D1` through `D10` exactly; unique, non-null). |
| `center_x_m` | `x` | `float` | m | X-coordinate of department centroid in the facility floor frame ($\ge 0$). |
| `center_y_m` | `y` | `float` | m | Y-coordinate of department centroid in the facility floor frame ($\ge 0$). |
| `width_m` | `w_eff` | `float` | m | Effective department X-span (`> 0`, accounting for 90-deg rotation if `rotated == 1`). |
| `height_m` | `h_eff` | `float` | m | Effective department Y-span (`> 0`, accounting for 90-deg rotation if `rotated == 1`). |

### B. Layout Metadata (`layout_metadata.json` / `flp-milp-benchmark/outputs/benchmark_summary.csv`)
**Required Fields (with `flp-milp-benchmark` mapping):**

| Canonical Field | `benchmark_summary.csv` / Scenario Source | Type | Description |
|---|---|---|---|
| `layout_id` | `scenario` | `str` | Unique scenario identifier (e.g., `"S1_Fixed_0m"`, `"S2_Fixed_2m"`). Must never overwrite `"S0_baseline"`. |
| `solver_status` | `status` | `str` | MILP solver termination status (e.g., `"Optimal"`, `"Feasible"`). |
| `objective_value` | `optimal_tmhc_le` | `float` | MILP objective value (Total Material Handling Cost in L.E.). |
| `optimality_gap` | Derived (`0.0` if `"Optimal"`) | `float` | Relative MIP gap (`0.0` when proven optimal). |
| `clearance_m` | Scenario config (`0.0` or `2.0`) | `float` | Minimum enforced aisle/safety clearance between departments in meters (`>= 0`). |

---

## 2. How SimPy Consumes Layout Coordinates & Computes Distances

1. **Inter-Department Manhattan Distance (`D1`–`D10`):**
   For every active departmental transition $(i \to j)$ where $i, j \in \{D1, \dots, D10\}$, SimPy computes the centroid-to-centroid **rectilinear (Manhattan) distance**:
   $$d_{ij}^{\text{Manhattan}} = \left|x_i - x_j\right| + \left|y_i - y_j\right| \quad (\text{meters})$$
2. **External `WAREHOUSE -> D1` Boundary Rule:**
   The `Warehouse` is outside the 10-department MILP scope (`buffers.csv`). Unless the MILP team explicitly provides a `WAREHOUSE` entry coordinate, `WAREHOUSE -> D1` distance/time **must remain fixed** at its baseline value (`143.0 m` / `9.53 min`) across `S0`, `S1`, and `S2` so comparisons remain fair.
3. **Strict Separation from Baseline Appendix A4 Times:**
   - **Baseline (`S0_baseline`):** Uses `transport_links.csv` (`reported_transport_time_table_A4_min`) directly and keeps `distance / 40` separate. Appendix A4 times **must never** be overwritten by Manhattan calculations.
   - **MILP Layout Scenarios (`S1`, `S2`):** Because `S1` and `S2` change $d_{ij}^{\text{Manhattan}}$ rather than providing published Table A4 times, SimPy converts $d_{ij}^{\text{Manhattan}}$ to transfer delay using an **explicitly parameterized** `handling_speed_m_per_min` (and optional `load_unload_min`, `crane_required_links`), **not** an unconfirmed hard-coded crane speed. Until crane speed and crane-eligible edges are confirmed by the plant/authors, `S1`/`S2` evaluations should run parameterized speed sensitivity (e.g., explicit speed scenarios clearly tagged `ASSUMED`) rather than claiming verified crane travel times.

---

## 3. Consistent Output Comparison Schema (`S0`, `S1`, `S2`)

All layout runs export into separate folders (`results/S0_baseline/`, `results/S1_.../ `, `results/S2_.../`) and append to a unified comparison table using this standardized schema:

| Column Name | Unit | Source / Description |
|---|---|---|
| `layout_id` | — | `"S0_baseline"`, `"S1_..."`, `"S2_..."` |
| `solver_status` | — | `"N/A_BASELINE"` for `S0`; MILP status for `S1`/`S2` |
| `objective_value` | — | MILP objective for `S1`/`S2`; `NaN` for `S0` |
| `optimality_gap` | — | MILP optimality gap |
| `clearance_m` | m | Enforced MILP clearance |
| `arrival_scenario` | — | `"unlimited_supply"` or `"charter_530_per_month"` |
| `service_time_mode` | — | `"provisional_hybrid"` or `"fully_derived"` |
| `transport_mode` | — | `"TABLE_A4"` (for `S0`) or `"MANHATTAN_PARAMETERIZED"` (for `S1`/`S2`) |
| `handling_speed_m_per_min` | m/min | Explicit assumed speed used for `S1`/`S2` (`NaN` for `S0` `TABLE_A4`) |
| `system_throughput_units` | tanks / 364 h | Completed tanks at `painted_tanks_storage` in `[8400, 30240]` |
| `avg_total_in_process_wip` | tanks | Time-weighted average production WIP |
| `avg_raw_material_inventory_wip` | tanks | Time-weighted average raw material inventory |
| `avg_production_cycle_time_fully_observed_min` | min | Unbiased production cycle time (`fully_observed_measurement`) |
| `avg_system_cycle_time_fully_observed_min` | min | Unbiased system cycle time (`fully_observed_measurement`) |
| `total_transport_distance_per_tank_m` | m | Total inter-area distance traversed per tank |
| `total_transport_time_per_tank_min` | min | Mean transport time per tank |
| `crane_utilization_pct` | % | `0.0` unless crane-required links are explicitly confirmed & enabled |
| `bottleneck_station` | — | Station with highest utilization in `[8400, 30240]` |
| `bottleneck_utilization_pct` | % | Utilization of bottleneck station |
