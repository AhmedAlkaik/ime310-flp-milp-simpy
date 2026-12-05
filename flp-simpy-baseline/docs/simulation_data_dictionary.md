# Simulation Data Dictionary — Inputs & S0 Outputs

## 1. Input Data (`data/simulation/` — 13 Validated Files)

| File | Primary Key / Grain | Key Columns & Units | Missing-Value Rule |
|---|---|---|---|
| `stations.csv` | `station_id` (15 stations) | `actual_processing_time_table4_hr` (`h`), `_min` (`min`), `derived_service_time_from_figures_min` (`min`), `runtime_time_provisional_min` (`min`), `flexsim_utilization_figure10_pct` (`%`), `flexsim_output_figure9_units_month` (`units/mo`), `data_status` | 11 stations lack Table 4 actuals (`NaN` preserved, never zeroed). |
| `routing_nodes.csv` | `node_id` (24 nodes) | `node_name`, `node_type` (`source`, `buffer`, `station`, `parallel_resource_group`, `decision`, `unreported_operation`, `output_buffer`), `routing_status` | Unmapped/unreported nodes preserved with status flags. |
| `routing_edges.csv` | `(from_node, to_node, condition)` (26 edges) | `condition` (`ALWAYS`, `NO_RUST`, `RUST_PRESENT`, `LARGE_RUST`, `SMALL_RUST`, `AFTER_SANDING`, `NO_DEFECT`, `DEFECT_PRESENT`, `AFTER_REPAIR`, `OPTIONAL_STAGING`), `evidence_status` | Disabled branches remain in table; filtered by config flags. |
| `resources.csv` | `resource_id` (15 rows) | `station_id`, `resource_group`, `provisional_capacity` (`1`), `capacity_basis`, `dispatch_policy`, `status` | All capacities flagged `ASSUMPTION` / `PROVISIONAL`. |
| `buffers.csv` | `buffer_id` (5 buffers) | `candidate_department_id`, `capacity_units` (`NaN`), `runtime_capacity` (`UNBOUNDED_PROVISIONAL`), `status` | `capacity_units` kept `NaN`. |
| `transport_links.csv` | `(from_area_id, to_area_id)` (10 links) | `distance_table_A3_m` (`m`), `reported_transport_time_table_A4_min` (`min`), `time_if_speed_40_m_per_min` (`min`), `handling_resource`, `crane_required` | `handling_resource=UNSPECIFIED`, `crane_required=UNKNOWN`. |
| `branching_rules.csv` | `(decision_id, branch)` (6 rows) | `probability` (`NaN`), `default_pilot_probability` (`0.0`/`1.0` or `NaN`), `status` | `probability` kept `NaN`; `rust_size_check` default also `NaN`. |
| `arrival_scenarios.csv` | `scenario_id` (3 rows) | `input_rate_per_month` (`units/mo`), `interarrival_min` (`min`), `status` | Guard row marks `448/mo` as `OUTPUT_TARGET_NOT_INPUT`. |
| `performance_targets.csv` | `station_id` (15 rows) | `flexsim_baseline_output_figure9_units_month`, `actual_factory_output_table4_units_month`, `flexsim_model_output_table5_units_month` | Kept strictly separated across columns. |
| `departments.csv` | `department_id` (`D1`–`D10`) | `department_name`, `width_m` (`m`), `height_m` (`m`) | MILP geometry reference only; not baseline coordinates. |
| `station_department_mapping.csv` | `station_id` (15 rows) | `candidate_department_id`, `mapping_status` | `spot_welding` blank (`NEEDS_CONFIRMATION`). |
| `data_gaps.csv` | `gap_id` (`G01`–`G17`) | `required_information`, `simulation_component`, `availability_in_paper`, `recommended_handling` | Documents all unresolved parameters. |
| `simulation_config.json` | JSON config | `time_unit` (`minute`), `clock_mode`, `operating_schedule`, `warmup`, `run_horizon`, `arrival_scenarios`, `nominal_pilot_branch_defaults` | Charter `140 h + 364 h = 504 h` horizon stored transparently. |

---

## 2. Output Data (`results/S0_baseline/`)

| File | Contents |
|---|---|
| `system_results.csv` | Run-level throughput (`419` in 364 h, `571` in 504 h), cycle time stats (system & production, measurement & fully-observed cohorts), zone WIPs, finished goods storage, crane KPIs. |
| `station_results.csv` | Per-station runtime time used, Table 4 / derived time columns, SimPy output, warm-up output, Table 4 / Table 5 / Fig. 9 benchmarks, error %, busy time, utilization %, Fig. 10 utilization, wait times. |
| `queue_statistics.csv` | Per-resource `avg_wait_min`, `min_wait_min`, `max_wait_min`, `jobs_started_in_window`, `avg_queue_wip`. |
| `wip_statistics.csv` | Time-weighted average WIP, max WIP in window, and ending count across all 27 buffers, queues, and production zones. |
| `utilization_statistics.csv` | Server capacity, busy minutes, available minutes, SimPy utilization %, Figure 10 utilization %, percentage-point diff, and relative error %. |
| `entity_log.csv` | Per-tank timestamps (`created`, `production_release`, `completion`), `cohort`, cycle times, wait/service/transport totals, `assigned_welder`, `terminal_node`. |
| `scenario_comparison.csv` | Side-by-side summary of Scenario A (`unlimited_supply`), Scenario B (`charter_530_per_month`), and Sensitivity (`fully_derived`). |
| `pilot_tests.csv` | Programmatic verification results for `TEST_1` through `TEST_9`. |
| `assumption_log.csv` | Structured register of assumptions `A01`–`A13` active in the run. |
| `station_capacity_sanity_check.csv` | Theoretical max capacity ($21{,}840 / t_k$) vs. SimPy output for active stations. |
| `validation_actual_factory.csv` | Independent comparison against Table 4 actual outputs (`fin_folding`, `rib_welding`, `shot_blasting`, `spot_welding`). |
| `validation_flexsim_benchmark.csv` | Benchmark comparison against Figure 9 and Table 5 FlexSim outputs. |
| `validation_comparison.csv` | Combined validation table with explicit `validation_role` tags (`ACTUAL_FACTORY_VALIDATION`, `FLEXSIM_BENCHMARK_ONLY`, `EXCLUDED_UNMAPPED_STATION`). |
| `run_summary.json` | JSON summary of system KPIs, gap/assumption counts, and validation records. |
