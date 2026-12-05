# Simulation Validation Report — S0 Baseline

**Maturity Verdict:** **Verified Software Prototype / Uncalibrated Preliminary Baseline** (does not claim independent reproduction of the published FlexSim or full physical factory model).

---

## 1. Verification vs. Calibration vs. Validation

- **Software Verification (Achieved):** `17 / 17` unit tests pass (`tests/simulation/`); `9 / 9` progressive pilot checks pass (`results/S0_baseline/pilot_tests.csv`); exact WIP integral (`9.62387397` in Scenario A; `107.52054487` in Scenario B) and entity conservation (`10 + 418 - 419 = 9` in Scenario A) hold.
- **Calibration / Reconstruction Check:** Running `fully_derived` times (`results/S0_baseline/sensitivity_fully_derived/`) yields `460/month` (`0.00%` vs. Fig. 9 `fin_folding`, `2.68%` vs. `448`). Because 11–14 times were derived from Figures 9–10, this is **circular reconstruction**, not validation.
- **Capacity Sanity Checks (`results/S0_baseline/station_capacity_sanity_check.csv`):** `fin_folding` runs at $21{,}840 / 52.2 = 418.39$ capacity (`419` window completions via phase alignment: $15.93 + 418 \times 52.2 + 4.47 = 21{,}840\text{ min}$), capping downstream stations at `418–419`.

---

## 2. Independent Factory Validation — Table 4 (`results/S0_baseline/validation_actual_factory.csv`)

| Station | Status | SimPy (Scenario A) | Table 4 Actual | Abs. % Error | $\le 10\%$ Target? |
|---|---|---:|---:|---:|---|
| `fin_folding` | `ACTIVE` | `419` | `418` | `0.24%` | **Yes** |
| `rib_welding` | `ACTIVE` | `419` | `436` | `3.90%` | **Yes** |
| `shot_blasting` | `ACTIVE` | `418` | `469` | **`10.87%`** | **No (>10%)** |
| `spot_welding` | `EXCLUDED_UNMAPPED` | — | `491` | — | Excluded |

`shot_blasting` (`10.87%`) is preserved un-tuned: Table 4 actual outputs rise downstream (`418 < 436 < 469 < 491`), which cannot occur in a closed zero-rework 1-to-1 serial model capped at `418.39/month` without `LARGE_RUST` rework, pre-existing WIP, or multi-stream feeds.

---

## 3. FlexSim Benchmarks — Table 5, Figure 9 & Figure 10 (`validation_flexsim_benchmark.csv`, `utilization_statistics.csv`)

- **Table 5 & Figure 9 Outputs:** Scenario A (`provisional_hybrid`) differs by `8.91%` at `fin_folding` (`419` vs. `460`), `8.52%` at `rib_welding` (`419` vs. `458`), `6.90%` at `shot_blasting` (`418` vs. `449`), `7.10%` at `assembly` (`419` vs. `451`), `6.47%–6.70%` across `testing` and painting (`418–419` vs. `448`), and `11.02% / 11.11% / 2.34%` at `welding_1/2/3` (`105/104/209` vs. `118/117/214`).
- **Figure 10 Machine Utilization:** `fin_folding` (`100.0%` vs. `100.0%`, `0.00%` error), `shot_blasting` (`88.51%` vs. `90.0%`, `1.65%`), `rib_welding` (`95.97%` vs. `93.0%`, `3.19%`), `welding_3` (`86.96%` vs. `89.0%`, `2.29%`), `welding_1/2` (`85.93%–86.79%` vs. `97.0%`, `11.41% / 10.52%`), and `6.53%–7.25%` relative difference across `assembly`, `testing`, and painting.
