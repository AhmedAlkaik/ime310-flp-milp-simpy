# Laser Cutting Investment & Bottleneck Migration Analysis

Reproducible discrete-event simulation extension evaluating the laser cutting investment proposed in Fikry & Zamzam (2026), DOI: `10.3390/asi9070156`.

## Structure
- `analysis.py` — Runs Experiments A–E, baseline/laser sensitivities, release-policy comparison, warm-up sensitivity, analytical capacity tables, queue time-series extraction, and perturbation-based bottleneck diagnosis.
- `generate_figures.py` — Generates 7 presentation-ready PNG (300 dpi) and SVG figures in `figures/`.
- `outputs/` — All generated CSV and JSON evidence files.
- `tests/test_laser_investment_analysis.py` — Verification tests for analytical capacities, override isolation, determinism, perturbation logic, and warm-up exclusion.
- `PAPER_VERIFICATION.md`, `EXPERIMENT_DESIGN.md`, `ASSUMPTIONS_AND_LIMITATIONS.md`, `RESULTS.md`, `RESEARCH_CONTRIBUTION.md`.

## Reproduction Commands
```bash
python final_defense/laser_investment_analysis/analysis.py
python final_defense/laser_investment_analysis/generate_figures.py
python -m pytest final_defense/laser_investment_analysis/tests/test_laser_investment_analysis.py -q
```
