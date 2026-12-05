# Simulation Assumptions, Limitations & Unresolved Research Questions

## 1. Active Modeling Assumptions (`A01`–`A13`, `results/S0_baseline/assumption_log.csv`)

| ID | Category | Parameter & Value | Status | Impact & Rationale |
|---|---|---|---|---|
| **A01** | Clock | `compressed_operating_time` | `ASSUMED` | Excludes off-shift pauses across `364 h/month` (shift times/breaks unpublished, `G11`). |
| **A02** | Horizon | `8,400 min` warm-up + `21,840 min` measurement | `ASSUMED` | Charter interpretation (`140 h + 364 h = 504 h`) vs. ambiguous 1-month wording (`G12`). |
| **A03** | Service Times | `provisional_hybrid` | `PUBLISHED + DERIVED` | 4 Table 4 actuals + 11 Fig. 9/10 derived estimates (`G02`, `G17`). |
| **A04** | Capacities | `1` server per named station | `ASSUMED` | Per-station machine counts unpublished (`G03`). |
| **A05** | Welding Pool | `FCFS_NEXT_FREE` (`ID_ORDER`) across `W1/W2/W3` | `ASSUMED` | Equalizes pool utilization (`~86–87%`) vs. Fig. 10's `97/97/89%` (`G04`). |
| **A06** | Unmapped Station | `include_spot_welding = False` | `ASSUMED` | `spot_welding` (`22.2 min`, `182 h/mo`, `491` out) absent from Fig. 5 (`G15`). |
| **A07** | Rework | `rust = 0.0`, `defect = 0.0` | `ASSUMED` | Probabilities and repair times (`manual_sanding`, `re_welding_fix`) missing (`G08`–`G10`). |
| **A08** | Painting | 6-step serial order in `D9` | `DERIVED` | Inferred from Figs. 8–9 labels (`G14`). |
| **A09** | Staging | `enable_welded_ribs_staging = False` | `ASSUMED` | Fig. 5 routes `rib_welding -> assembly` directly without `D3` dwell. |
| **A10** | Buffers | `UNBOUNDED_PROVISIONAL` | `ASSUMED` | Buffer capacities unpublished (`G07`). |
| **A11** | Transport & Crane | `mode = TABLE_A4`, `crane_links = 0`, `D2->D3+D3->D4` summed | `ASSUMED` | Generic delays (`~38 min`); crane speed/load/edges missing (`G05`–`G06`). |
| **A12** | Arrivals | Scenario A (pull) & Scenario B (`530/mo`, $\rho=1.267$) | `ASSUMED` | True release policy unpublished (`G13`); Scenario B is unstable (`WIP=107.52`). |
| **A13** | Entity Model | `1 entity = 1 finished tank` | `ASSUMED` | Appendix A2 reports `Flow=4` on `D2->D3->D4`, unconfirmed as BOM vs. handling trips. |

---

## 2. Structural Limitations

1. **One-Tank = One-Entity Serial Abstraction:** Cannot model component splitting/kitting at `D4` if Appendix A2 `Flow = 4` represents 4 subcomponents per tank, nor `182 h/month` 1-shift feeder streams (`Spot Welding`).
2. **Closed 1-to-1 Bottleneck Cap:** With `fin_folding = 52.2 min`, no downstream station can exceed `~419 units/month`, preventing matching Table 4's rising downstream actuals (`418 -> 436 -> 469 -> 491`).
3. **No Crane Contention:** Because `crane_required_links` is empty, layout changes affect pure transfer time rather than shared-crane queuing.
4. **No Shift Calendar / Batching:** Piece-by-piece compressed flow omits furnace/chemical bath batching and shift-change boundaries.

---

## 3. Unresolved Research Questions (From `G01`–`G17`)

1. Does Appendix A2 `Flow Fij = 4` (`D2 -> D3 -> D4`) count **4 handling trips per tank** (with Table 4 times per tank set) or **4 separate fin/rib subcomponents per tank**?
2. Where does **`Spot Welding`** sit in the process (`D2`, `D4`, or separate stream), and why does Table 4 show `182 h/mo` (`22.2 min`, `491` out) vs. Figs. 9–10 `460` at `18.0%` over `364 h`?
3. Are **`Welding 1/2/3`** interchangeable parallel servers or dedicated by transformer kVA product mix/priority (explaining `97% / 97% / 89%` utilization in Fig. 10)?
4. Why do Table 4 actual outputs increase downstream (`418 -> 436 -> 469 -> 491`), and what are the missing rust/defect rework probabilities and `manual_sanding` / `re_welding_fix` times?
5. Which exact transfers require the **5-ton overhead crane**, what are its speed and load/unload times, and why do Appendix A4 times differ from `distance / 40 m/min`?
6. Is the 10-day warm-up inside or before the 1-month run, what are exact machine counts/batch sizes (e.g., `Furnace`, `Chemical Treatment`), and what is the confirmed internal `D9` painting order?
