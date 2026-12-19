# Paper Verification Notes — DOI: `10.3390/asi9070156`

Reference: Fikry & Zamzam (2026), *An Integrated Decision-Support Workflow for Facility Layout Planning*, *Applied System Innovation*, 9(7), 156.

## Verified Parameters & Corrections
| Item | Paper Source | Value | Verification Note |
| :--- | :--- | :--- | :--- |
| Operating schedule | Table 3 | 2 shifts/day × 7 h/shift × 26 days/month | 364 h = 21,840 min/month |
| Warm-up period | Table 3 | 10 days | 140 operating hours = 8,400 min |
| Fin Folding baseline (aggregate) | Table 4 | 0.87 h = **52.2 min** | Used in validated project baseline |
| Fin Folding activity study | Table 12 | **53.38 min** | Detailed activity breakdown |
| Manual cutting & adjustment | Table 12 | **22.5 min** | Replaced by automated laser cutting |
| Automated laser cutting | Section 5.5.1 | **8.19 min** | Proposed process step |
| Proposed Fin Folding time | Section 5.5.1 | **39.03 min** | 14.35 min reduction vs. Table 12 |
| Proposed machine investment | Section 5.5.2 | **USD 1,525,000** | Excludes installation |
| Projected additional annual revenue | Section 5.5.2 | **USD 451,200** | Revenue, not net profit |
| Fin Folding / Rib / Spot Welding | Figure 23 | **541 units** each | Scenario 1 reported throughput |
| Painted finished tanks | Figure 23 | **534 units** | Paper does **not** report 560 finished tanks |

## Important Distinction: 560 vs. 534
Approximately **559.57 tanks/month** (`21,840 / 39.03`) is the analytical nominal capacity of a single Fin Folding station—**not** finished-product system throughput.

## Rib Welding Capacity Discrepancy
- Table 4 reports Rib Welding = `0.835 h` = **50.1 min/unit**.
- Under 1 server, 364 operating hours, and 1 visit/tank: nominal capacity = `21,840 / 50.1` = **435.93 tanks/month**.
- Producing 541 units in 21,840 min implies an effective processing time of **40.37 min/unit** (or >1 parallel server / additional operating hours / imported walls).
- Because the paper does not publish complete server counts, shift calendars, or dispatch rules for Rib Welding, this remains an **unresolved reproducibility question**.
