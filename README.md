# Facility Layout & Material Flow Optimization — Transformer Tank Manufacturing Line

**Course:** IME 310 — Industrial Engineering PBL Project (Egypt-Japan University of Science and Technology, E-JUST)  
**Reference Paper:** Fikry, I. & Zamzam, N. (2026). *"An Integrated Decision-Support Workflow for Facility Layout Planning."* Applied System Innovation, 9(7), 156.

This repository integrates two complementary engineering modules for the transformer tank manufacturing line:

1. **Continuous MILP Layout Optimization (`flp-milp-benchmark/`):** Formulates and solves an exact continuous Mixed-Integer Linear Programming model (`PuLP` + `HiGHS`) over the 10 production departments (`D1`–`D10`), minimizing Total Material Handling Cost (TMHC) subject to floor bounds, non-overlap, T-aisle avoidance, rotation, and clearance constraints.
2. **Deterministic Discrete-Event Simulation (`flp-simpy-baseline/`):** Reconstructs the `S0` baseline tank manufacturing flow (`SimPy`, `140 h` warm-up + `364 h` measurement) to evaluate throughput, utilization, time-weighted WIP, queue wait times, and cycle time, while strictly separating `PUBLISHED`, `DERIVED`, and `ASSUMED` data.

---

## How MILP Optimization and SimPy Simulation Connect

```text
  [flp-milp-benchmark/]                         [flp-simpy-baseline/]
  Continuous MILP Solver                        Deterministic SimPy DES
  - Optimizes D1-D10 centroids (x, y)           - Validates S0 baseline dynamics
  - Outputs: outputs/coordinates/*.csv   --->   - Consumes (x, y, w_eff, h_eff) via
             outputs/benchmark_summary.csv        docs/integration_specification.md
                                                - Computes Manhattan d_ij & dynamic KPIs
```

- **Current Scope (`S0` Baseline):** `flp-simpy-baseline/` provides the verified `S0` software prototype / preliminary baseline (`results/S0_baseline/`) using Appendix A3/A4 data. It is **not** yet claimed as a fully calibrated factory replica due to documented open data gaps (`G01`–`G17` in `flp-simpy-baseline/data/data_gaps.csv`).
- **Integration Contract:** [flp-simpy-baseline/docs/integration_specification.md](flp-simpy-baseline/docs/integration_specification.md) defines how MILP coordinate outputs (`S1`–`S4`) will map into SimPy inter-departmental Manhattan distances while keeping baseline Appendix A4 transport times and unconfirmed crane assumptions strictly separate.

---

## Repository Structure

```text
ime310-flp-milp-simpy/
├── .gitignore
├── README.md
├── requirements.txt                  # Merged dependencies for MILP + SimPy
├── flp-milp-benchmark/               # Continuous MILP module (Ahmed Hassan)
│   ├── data/
│   ├── outputs/
│   ├── src/
│   └── tests/
└── flp-simpy-baseline/               # Deterministic SimPy baseline module
    ├── data/                         # 13 validated simulation input files
    ├── docs/                         # Methodology, dictionary, assumptions, validation, traceability, MILP contract
    ├── results/S0_baseline/          # S0 baseline outputs, Scenario B, sensitivity & 7 charts
    ├── simpy_baseline/               # Modular SimPy engine
    ├── tests/                        # 17 unit tests
    └── run_baseline.py
```

---

## Setup

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## Running Tests & Modules from Repository Root

### Run All Tests (MILP + SimPy)
```bash
# Run both suites together or independently from the repository root:
python -m pytest flp-milp-benchmark/tests/ -v
python -m pytest flp-simpy-baseline/tests/ -v
python -m pytest -v
```

### Run Modules Independently from Repository Root
```bash
# 1. Run Continuous MILP Benchmark:
python flp-milp-benchmark/src/run_experiments.py

# 2. Run Deterministic SimPy S0 Baseline:
python flp-simpy-baseline/run_baseline.py
```
