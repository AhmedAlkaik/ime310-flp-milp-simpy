# Research Contribution & Conclusion

## Core Contribution
1. **Corrected Bottleneck Identification:** Replaced utilization-only sorting (which falsely flagged `fin_folding` at 100% utilization after `shot_blasting` expansion) with a controlled `+1 server` **perturbation-based diagnosis**, demonstrating why utilization alone is insufficient.
2. **Distinguished Station Capacity from System Throughput:** Clarified that `~560 tanks/month` is a single-station nominal capacity at `39.03 min`, whereas the paper's Figure 23 reports `534` painted finished tanks and our verified DES yields `436`.
3. **Identified an Unresolved Reproducibility Gap:** Quantified that achieving `541` Rib Welding units in `21,840 min` requires `40.37 min/unit` (vs. `50.1 min` in Table 4), flagging missing published capacity/calendar assumptions.

## Conclusion
Although the proposed laser cutting intervention increases the nominal capacity of Fin Folding from `418.39` to `559.57 tanks/month`, our independently reconstructed discrete-event simulation indicates that downstream resource constraints limit the resulting system throughput to `436 tanks/364h` (`+4.06%` over baseline, `98 tanks` / `18.35%` short of the paper's reported `534` finished tanks). Under the tested model assumptions, improving Fin Folding alone is insufficient to reproduce the paper's reported finished-product throughput. Sequential capacity analysis and complementary process improvements are therefore necessary before concluding that the proposed investment can achieve the target production rate.
