# Simulation Methodology — S0 Deterministic SimPy Baseline

**Module:** `src/simulation/`  
**Reference Case:** Fikry, I. & Zamzam, N. (2026). *"An Integrated Decision-Support Workflow for Facility Layout Planning."* Applied System Innovation, 9, 156.

---

## 1. Simulation Boundary

- **Included Scope:** The oil-distribution transformer **tank manufacturing stream**, starting at `raw_material_input -> warehouse_buffer -> raw_material_buffer (D1)` and terminating at `painted_tanks_storage (D10)`.
- **Excluded Scope:** The parallel **Active-Part** stream (core cutting, winding, active-part assembly, drying) and **Final Assembly / Final Transformer Testing** downstream of `D10`. `spot_welding` is excluded (`EXCLUDED_UNMAPPED`) because it is absent from Figure 5's tank-stream flowchart.

## 2. Production Routing

Validations in `src/simulation/routing.py` enforce the deterministic nominal Figure 5 + Figure 8/9 candidate path:

`raw_material_input -> warehouse_buffer -> raw_material_buffer -> fin_folding -> rib_welding -> assembly -> tank_welding_pool (welding_1 | welding_2 | welding_3) -> shot_blasting -> rust_check [NO_RUST] -> testing_waiting_buffer -> testing -> weld_defect_check [NO_DEFECT] -> washing_mc -> furnace -> first_powder_coating -> chemical_treatment_1 -> second_powder_coating -> chemical_treatment_2 -> painted_tanks_storage`.

Optional `welded_ribs_buffer (D3)` staging and rework loops (`manual_sanding`, `LARGE_RUST -> shot_blasting`, `re_welding_fix`) remain structurally represented in `routing_edges.csv` but disabled in S0.

## 3. Resources & Queue Logic

- **Single-Server Workstations (`src/simulation/resources.py`):** All named stations default to `capacity = 1` with strict `FCFS` queueing (`simpy.Resource`).
- **Parallel Welding Pool (`TankWeldingPool`):** `welding_1` (`179.5322 min`), `welding_2` (`181.0667 min`), and `welding_3` (`90.8299 min`) share a single `FCFS` `simpy.Store` queue (`tie_break = ID_ORDER`), preserving individual server busy intervals, throughput, and utilization.
- **5-Ton Overhead Crane (`OverheadCrane`):** Reusable `capacity = 1` `FCFS` resource verified in isolation (`tests/simulation/test_crane_fcfs.py`), unassigned in S0 (`crane_required_links = []`).

## 4. Processing Times & Scenarios

- **`provisional_hybrid` (Primary Baseline):** Uses published Table 4 times for `fin_folding` (`52.2 min`), `rib_welding` (`50.1 min`), and `shot_blasting` (`46.2 min`), and Figure 9/10 derived times ($t_k = \frac{U_k \times 364}{X_k} \times 60$) for the other 11 active stations.
- **`fully_derived` (Sensitivity):** Uses Figure 9/10 derived times across all 14 active stations (`47.4783 min` for `fin_folding`).
- **Arrivals (`src/simulation/source.py`):**
  - **Scenario A (`unlimited_supply`):** Pull-based release triggered when the preceding tank starts processing at `fin_folding` (prevents `t = 0` infinite WIP pile-up while keeping `fin_folding` 100% supplied).
  - **Scenario B (`charter_530_per_month`):** Fixed interarrival of `41.2075 min` ($364 \times 60 / 530$).

## 5. Transportation

- `src/simulation/transport.py` applies `reported_transport_time_table_A4_min` from `transport_links.csv` as non-blocking transfer latency (`TABLE_A4` mode), summing `D2->D3 + D3->D4` (`8.60 + 3.92 = 12.52 min`) when `D3` staging is bypassed. Table A4 times are kept strictly separate from `distance / 40 m/min` and from crane transport.

## 6. Operating Hours & Simulation Horizon

- Internal time unit: **operating minutes** (`compressed_operating_time` clock).
- Schedule: `2 shifts/day x 7 h/shift x 26 working days/month = 364 h/month = 21,840 min`.
- Warm-up: `10 days = 140 h = 8,400 min` (`[0, 8400)`).
- Measurement window: `21,840 min` (`[8400, 30240]`); total horizon = `30,240 min` (`504 h`).

## 7. KPI Definitions (`src/simulation/monitoring.py`, `src/simulation/statistics.py`)

- **Throughput:** Jobs completing service (station) or arriving at `painted_tanks_storage` (system) within `[8400, 30240]`.
- **Utilization (%):** $\frac{\text{Busy Time} \cap [8400, 30240]}{\text{Capacity} \times 21{,}840} \times 100$, clipping intervals crossing `8400` or active at `30240`.
- **Time-Weighted WIP:** $\frac{1}{21{,}840}\int_{8400}^{30240} \text{WIP}(t)\,dt$, keeping raw-material inventory (`raw_material_inventory_wip`) separate from production WIP (`total_in_process_wip`) and cumulative finished-goods storage (`painted_tanks_storage_wip`).
- **Cycle Time Cohorts:** Reported for both measurement-window completions (`warmup_carryover` + `fully_observed_measurement`) and the unbiased `fully_observed_measurement` cohort (`created >= 8400` and `completed <= 30240`).
