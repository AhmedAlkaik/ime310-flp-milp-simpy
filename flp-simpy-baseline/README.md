# SimPy Baseline Simulation — Transformer Tank Manufacturing (`flp-simpy-baseline/`)

Deterministic SimPy baseline module for the IME 310 PBL project (E-JUST), aligned with Fikry & Zamzam (2026), *Applied System Innovation*, 9(7), 156.

- **Status:** Verified Software Prototype / Uncalibrated Preliminary Baseline (`S0_baseline`). Does not fabricate missing factory parameters (`G01`–`G17`) or claim full factory calibration.
- **Documentation (`docs/`):**
  - `docs/simulation_methodology.md`
  - `docs/simulation_data_dictionary.md`
  - `docs/simulation_assumptions.md`
  - `docs/simulation_validation.md`
  - `docs/simulation_source_traceability.md`
  - `docs/integration_specification.md`

## Commands (from Repository Root)

```bash
python -m pytest flp-simpy-baseline/tests/ -v
python flp-simpy-baseline/run_baseline.py
```
