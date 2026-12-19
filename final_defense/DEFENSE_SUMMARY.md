# Engineering Summary & Presenter Script — IME310 Final Defense

## Central Message
**An optimal facility layout does not necessarily create an optimal production system.**

## Key Findings (Verified SimPy Results, 364 h Measurement Window)

| Intervention | Throughput (364 h) | Avg WIP | Avg Prod. CT (min) | Identified Bottleneck | Util % |
| :--- | ---: | ---: | ---: | :--- | ---: |
| Baseline (`fin_folding = 52.2 min`) | **419** | 9.62 | 502.5 | `fin_folding` | 100.0% |
| Slow Handling (`10 m/min`, S1 Layout) | **418** | 10.23 | 534.3 | `fin_folding` | 100.0% |
| Fast Handling (`40 m/min`, S1 Layout) | **418** | 9.43 | 492.3 | `fin_folding` | 100.0% |
| Demand Stress (`530 tanks/mo`) | **419** | 107.52 | 4,430.3 | `fin_folding` | 100.0% |
| Paper Laser Upgrade (`39.03 min`) | **436** | 118.94 | 4,642.9 | `rib_welding` | 100.0% |
| Sensitivity (`52.2 − 14.35 = 37.85 min`) | **436** | 134.33 | 5,084.8 | `rib_welding` | 100.0% |
| Follow BN #1 (`rib_welding` cap 1→2) | **472** | 87.81 | 3,426.7 | `shot_blasting` | 100.0% |
| Follow BN #2 (`shot_blasting` cap 1→2) | **483** | 78.71 | 3,074.0 | `fin_folding` / Welding Pool | 100.0% |

### Why Our Laser Upgrade Shows `436` Instead of the Paper's `~534`
1. **Input Time Basis:** Our verified baseline uses Table 4's `52.2 min` (`0.87 h`), whereas the paper's activity study cites `53.38 → 39.03 min`.
2. **Downstream Constraint (`rib_welding`):** At `50.1 min/tank`, a single Rib Welding station has a theoretical ceiling of `21,840 / 50.1 = 435.9 tanks/month`.
3. **Parallel Welding Pool Ceiling:** Even after expanding Rib Welding and Shot Blasting, the 3-server welding pool (`welding_1/2/3`) has a nominal sum of `482.7 tanks/month`.
4. **Perturbation-Verified Diagnosis:** Utilization-only sorting falsely flags `fin_folding` after Shot Blasting ×2; controlled `+1 server` perturbation tests confirm that `fin_folding` yields `+0` throughput gain there. See [laser_investment_analysis/RESULTS.md](laser_investment_analysis/RESULTS.md) for the full extension, 7 figures, and sensitivity analysis.
5. **Recommendation:** Do **not** assume a single-station investment reaches `534 tanks/month` (the paper's Figure 23 finished-tank count). Plan phased capacity upgrades across **Fin Folding → Rib Welding → Shot Blasting → Welding Pool**.

---

## 3–4 Minute Guided Demo Presenter Script

1. **Step 1 — Observe (25 s):** Start in *Production Flow View*. Point to tanks moving from Fin Folding through the 3-server Welding Pool and Painting Line to Finished Storage.
2. **Step 2 — Constraint (35 s):** Show **Fin Folding** outlined in red at `100%` utilization. Explain that downstream stations starve below the bottleneck's `419 tanks/mo` rate.
3. **Step 3 — Handling (35 s):** Switch to *Physical Layout View (S1)*. Explain that faster handling (`10 → 40 m/min`) cuts cycle time by `7.9%` (`534.3 → 492.3 min`), **but monthly output stays flat at `418`**.
4. **Step 4 — Demand (35 s):** Apply `530 tanks/mo` demand stress. Show WIP exploding to `107.5 tanks` while output stays stuck at `419`.
5. **Step 5 — Laser Upgrade (40 s):** Click **Apply Laser Upgrade (39.03m)**. Point out the red outline jumping to **Rib Welding** (`436 tanks/mo`, `100%` util). The investment alone cannot hit `530`.
6. **Step 6 — Follow Bottleneck (40 s):** Click **Improve Current Bottleneck**. Output rises to `472` and the constraint shifts to **Shot Blasting**. Close with: *"Improve the system constraint, reassess the entire line, and repeat."*
