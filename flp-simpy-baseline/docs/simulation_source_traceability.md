# Simulation Source Traceability — `data/simulation/`

Complete source record of all **13 input files** actually loaded by `src/simulation/data_loader.py`.  
**Primary Source:** Fikry, I. & Zamzam, N. (2026), *Applied System Innovation*, 9, 156 + IME 310 Project Charter.

| Parameter / Table | Value | Unit | Classification | Source | Table / Fig. / Page | Formula (If Derived) | Limitations |
|---|---|---|---|---|---|---|---|
| `stations.csv` (Table 4 times) | `0.87`, `0.835`, `0.77`, `0.37` (`52.2`, `50.1`, `46.2`, `22.2`) | h (`min`) | `PUBLISHED` | Fikry & Zamzam (2026) | Table 4, p. 17 | $\text{hr} \times 60$ | Only 4 stations; `spot_welding` runs `182 h/mo` & unmapped. |
| `stations.csv` (11 derived times) | `3.5587`–`181.0667` | min | `DERIVED` | Figs. 9 & 10 + Charter | Fig. 9 (p. 16), Fig. 10 (p. 18) | $(U_k \times 364 / X_k) \times 60$ | Read from rounded charts (`G02`). |
| `routing_nodes.csv` & `routing_edges.csv` | 24 nodes, 26 edges | graph | `PUBLISHED` / `DERIVED` | Fikry & Zamzam (2026) | Fig. 5 (p. 14), Figs. 8–9 (p. 16), Table A1/A3 | — | `D9` painting order inferred (`G14`); `spot_welding` unmapped (`G15`). |
| `resources.csv` | `capacity=1`, `tank_welding_pool` | servers | `ASSUMED` | Charter + Fig. 9 | Fig. 9 (p. 16), Charter | — | Machine counts (`G03`) and welding dispatch (`G04`) unconfirmed. |
| `buffers.csv` | 5 buffers (`UNBOUNDED`) | units | `ASSUMED` | Table 6, Fig. 9, Table A1 | Table 6 (p. 19), Table A1 (p. 30) | — | Capacities unpublished (`G07`). |
| `transport_links.csv` (A3 distance) | `2.0`–`143.0` | m | `PUBLISHED` | Fikry & Zamzam (2026) | Appendix A Table A3, p. 31 | — | Baseline layout distances only. |
| `transport_links.csv` (A4 time) | `1.22`–`9.53` | min | `PUBLISHED` | Fikry & Zamzam (2026) | Appendix A Table A4, p. 31 | — | Conflicts with $\text{distance}/40$ (`G06`); crane unknown (`G05`). |
| `transport_links.csv` (`distance/40`) | `0.05`–`3.575` | min | `DERIVED` | Appendix A text | Appendix A, p. 31 | $\text{distance} / 40$ | Kept separate from Table A4 times. |
| `branching_rules.csv` | `rust=0.0`, `defect=0.0` | prob. | `ASSUMED` | Pilot default | Fig. 5 (p. 14) | — | True probabilities & repair times missing (`G08`–`G10`). |
| `arrival_scenarios.csv` | Pull / `530` (`41.2075 min`) | units/mo (`min`) | `ASSUMED` | Charter + modeling test | Charter; `simulation_config.json` | $21{,}840 / 530 = 41.2075$ | `448` guarded as output target only (`G13`). |
| `simulation_config.json` | `8400` warm-up, `21840` meas. | min | `PUBLISHED` / `ASSUMED` | Table 3 + Charter | Table 3 (p. 16), Charter | $2 \times 7 \times 26 \times 60 = 21{,}840$ | Warm-up vs. 1-month wording ambiguous (`G12`). |
| `performance_targets.csv` | Table 4, Table 5, Fig. 9 outputs | units/mo | `PUBLISHED` | Fikry & Zamzam (2026) | Tables 4–5 (p. 17), Fig. 9 (p. 16) | — | Benchmarks kept strictly separated. |
| `departments.csv` | `D1`–`D10` widths & heights | m | `PUBLISHED` | Fikry & Zamzam (2026) | Table 6, p. 19 | — | MILP geometry metadata only. |
| `station_department_mapping.csv` | 15 candidate mappings | mapping | `DERIVED` | Table A1, Figs. 5, 8, 9 | Table A1 (p. 30) | — | `spot_welding` blank (`NEEDS_CONFIRMATION`). |
| `data_gaps.csv` | `G01`–`G17` | register | `DERIVED` | Paper & charter audit | Cross-document audit | — | Tracks all unresolved model inputs. |
