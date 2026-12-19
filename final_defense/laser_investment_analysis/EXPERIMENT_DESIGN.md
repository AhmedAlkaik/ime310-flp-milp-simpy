# Experiment Design

All experiments use the verified deterministic `flp-simpy-baseline/simpy_baseline` engine with identical layout (`TABLE_A4` transport), routing, shift calendars, 140 h warm-up (8,400 min), and 364 h measurement window (21,840 min) unless explicitly noted as a sensitivity run.

| Experiment | Fin Folding Time | Capacity Overrides | Release Policy | Purpose |
| :--- | ---: | :--- | :--- | :--- |
| A: Baseline | 52.2 min | None | `unlimited_supply` | Reproduce validated baseline |
| B: Laser-Only | 39.03 min | None | `unlimited_supply` | Test paper's intervention in isolation |
| C: +Rib Welding ×2 | 39.03 min | `rib_welding: cap=2` | `unlimited_supply` | Relieve confirmed post-laser constraint |
| D: +Shot Blasting ×2 | 39.03 min | `rib_welding: 2, shot_blasting: 2` | `unlimited_supply` | Relieve next confirmed constraint |
| E: +Welding W1 ×2 | 39.03 min | `rib_welding: 2, shot_blasting: 2, welding_1: 2` | `unlimited_supply` | Test heterogeneous welding pool expansion |
| Sensitivity: 53.38 min | 53.38 min | None | `unlimited_supply` | Table 12 activity-study baseline |
| Sensitivity: 37.85 min | 37.85 min | None | `unlimited_supply` | `52.2 - 14.35` min delta applied to Table 4 |
| Policy: 530 tanks/mo | 52.2 / 39.03 min | None | `charter_530_per_month` | Separate capacity from demand-driven WIP |
| Warm-up: 0 h | 39.03 min | None | `unlimited_supply` | Warm-up convention sensitivity |
| Time Sweep | 60 → 30 min (12 pts) | None | `unlimited_supply` | Identify throughput plateau |
