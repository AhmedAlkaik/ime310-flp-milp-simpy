# Continuous MILP Facility Layout Optimization & Benchmarking — Transformer Tank Manufacturing Line

**Course:** IME 310 — Industrial Engineering PBL Project (E-JUST)

Independent exact continuous Mixed-Integer Linear Programming (MILP) reconstruction and benchmark of the 10-department transformer tank manufacturing facility layout problem from:

> I. Fikry & N. Zamzam (2026), *"An Integrated Decision-Support Workflow for Facility Layout Planning"*, *Applied System Innovation*, 9(7), 156.

## Objectives

1. Formulate and solve the exact continuous MILP model using **Python + PuLP + HiGHS (`highspy`)** to minimize Total Material Handling Cost (TMHC).
2. Verify 100% geometric feasibility (floor bounds, non-overlap, aisle/restricted-zone avoidance, and clearance constraints) via automated `pytest` unit tests.
3. Evaluate a 4-scenario sensitivity matrix (**orientation × clearance**).
4. Benchmark exact MILP solutions against the published Genetic Algorithm (GA), VisTable, and SLP baseline results:
   - **GA (20 runs, 15 s/run):** best TMHC = 3,948 L.E., mean = 4,591 L.E., std = 421 L.E.
   - **VisTable final:** 4,560 L.E.
   - **SLP baseline:** 7,062.5 L.E. total (including warehouse) / ~4,342 L.E. internal (9 links)

## Repository Structure

```text
flp-milp-benchmark/
├── .gitignore
├── README.md
├── requirements.txt
├── data/
│   ├── departments.csv
│   ├── flows.csv
│   ├── costs.csv
│   ├── aisles.json
│   └── assumptions.csv
├── src/
│   ├── data_loader.py
│   ├── milp_model.py
│   ├── run_experiments.py
│   └── visualize.py
├── tests/
│   └── test_feasibility.py
└── outputs/
    ├── layouts/          # 2D layout PNGs with weighted flow arrows
    ├── coordinates/      # Optimal (x, y, w_eff, h_eff, rotated) CSV per scenario
    └── benchmark_summary.csv
```

## Setup

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Usage

Once data files and modules are populated:

```bash
pytest tests/
python -m src.run_experiments
```
