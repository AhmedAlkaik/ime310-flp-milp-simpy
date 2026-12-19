# Results Summary

## Main Controlled Experiments (364 h Measurement Window, 140 h Warm-up)
| Experiment | Throughput (364 h) | Avg WIP | Avg Prod. CT (min) | Analytical Ceiling | Perturbation-Confirmed Constraint |
| :--- | ---: | ---: | ---: | :--- | :--- |
| A: Baseline (52.2 min) | **419** | 9.62 | 502.50 | `fin_folding` (418.39) | `fin_folding` (+17 on +1 server) |
| B: Laser-Only (39.03 min) | **436** | 118.94 | 4,642.85 | `rib_welding` (435.93) | `rib_welding` (+36 on +1 server) |
| C: +Rib Welding ×2 | **472** | 87.81 | 3,426.68 | `shot_blasting` (472.73) | `shot_blasting` (+11 on +1 server) |
| D: +Shot Blasting ×2 | **483** | 78.71 | 3,074.02 | `tank_welding_pool` (482.72) | None individually (+0 on single +1 server) |
| E: +Welding W1 ×2 | **483** | 78.71 | 3,074.02 | `fin_folding` (559.57) | — |

## Key Quantitative Comparisons
- **Laser-only gain vs. baseline:** `+17 tanks/month` (**+4.06%**), annualized `+204 tanks/year`.
- **Gap to paper's reported 534 finished tanks:** `98 tanks/month` (**18.35% shortfall**).
- **Sensitivity robustness:** Applying `53.38 min` gives `409 tanks/364h`; applying `37.85 min` (`52.2 - 14.35`) gives `436 tanks/364h`—the downstream Rib Welding ceiling holds in both cases.
- **Release policy comparison (530 tanks/mo):** Baseline gives `419` (avg WIP `107.52`); Laser-only gives `436` (avg WIP `92.10`).
- **Warm-up sensitivity (0 h warm-up, 364 h meas.):** Laser-only gives `427 tanks/364h`.
- **Rib Welding implied time for 541 units:** `21,840 / 541 = 40.37 min/unit` (vs. `50.1 min` in Table 4).

## Generated Figures (`figures/`)
1. `fig1_analytical_station_capacity.{png,svg}`
2. `fig2_baseline_vs_laser_vs_paper.{png,svg}`
3. `fig3_bottleneck_migration_roadmap.{png,svg}`
4. `fig4_fin_folding_sensitivity.{png,svg}`
5. `fig5_resource_utilization_comparison.{png,svg}`
6. `fig6_queue_accumulation.{png,svg}`
7. `fig7_bottleneck_perturbations.{png,svg}`
