# Facility Layout & Material Flow Optimization

### Transformer Tank Manufacturing Line | IME 310 – Seminar & PBL

**Egypt-Japan University of Science and Technology (E-JUST)** · Faculty of Engineering · Industrial & Manufacturing Engineering · Fall 2026

A data-driven engineering project combining **Mixed-Integer Linear Programming (MILP)** for facility layout design and **Discrete-Event Simulation (DES)** for production-line performance analysis.

![Project overview: optimized 40 m/min facility layout and SimPy throughput under sequential interventions](final_defense/outputs/figures/project-overview.svg)

> **Central finding:** An optimal facility layout does not necessarily create an optimal production system. Faster material handling reduces cycle time, while improving the active bottleneck is necessary to increase throughput.

[Results & figures](#key-results) · [Interactive demonstrator](#interactive-demonstrator) · [Model & methodology](#engineering-methodology) · [Reproduce the results](#reproduce-the-results) · [Evidence & limitations](#verification-and-limitations)

---

## Key results

All throughput figures below are **outputs of our models**, not measured improvements at the factory. The simulation measurement window is **364 operating hours**, preceded by a 140-hour warm-up.

### 1. Facility layout optimization

| Selected MILP scenario | Result |
|---|---:|
| Scenario identifier | `S1_Fixed_0m_40m_per_min` |
| Modeled material handling cost | **4,347.65 EGP** |
| Assumed handling speed | 40 m/min |
| Solver-reported status | Optimal |
| Departments | 10 |
| Floor bounds | 140 × 570 m |

The model minimizes flow-weighted material handling cost using Manhattan centroid distances, subject to floor boundaries, department dimensions, non-overlap, restricted T-aisles, and scenario-specific rotation and clearance constraints. The selected scenario uses fixed orientation and zero additional inter-department clearance.

**Evidence:** [Original layout plot](flp-milp-benchmark/outputs/layouts/S1_Fixed_0m_40m_per_min.png) · [Exact coordinates](flp-milp-benchmark/outputs/coordinates/S1_Fixed_0m_40m_per_min.csv) · [All five solved scenarios](flp-milp-benchmark/outputs/benchmark_summary.csv) · [Mathematical model](flp-milp-benchmark/src/milp_model.py)

### 2. Integrated simulation: handling speed sensitivity

Same selected 40 m/min-cost layout, identical coordinates, crane off, unlimited-supply release policy. Only handling speed changes.

| Handling speed | Finished tanks / 364 h | Average system cycle time (min) | Average in-process work in progress (WIP) |
|---:|---:|---:|---:|
| 10 m/min | 418 | 548.24 | 10.19 |
| 40 m/min | 418 | 502.95 | 9.42 |

**Interpretation:** Increasing handling speed from 10 to 40 m/min reduces average system cycle time by approximately **8.26%**, without increasing finished-tank output. Fin Folding remains the production constraint. This is a controlled **speed sensitivity**, not a comparison of different layouts or a measured cost saving.

Source: [Gate 3 raw workbook](outputs/IME310_Gate3_Raw_Dataset.xlsx), Sheet 5 (`5_SimPy_Integrated_Runs`); [cycle-time and WIP chart](outputs/gate3_charts/cycle_time_and_wip_vs_speed.png). These results use **system** cycle time; the local demonstrator's separate S1 scenario reports different **production** cycle times.

### 3. Bottleneck migration

| Controlled intervention | Finished tanks / 364 h | Limiting station or pool |
|---|---:|---|
| Baseline | **419** | Fin Folding |
| Fin Folding time reduced to 39.03 min | **436** | Rib Welding |
| Above + Rib Welding capacity doubled | **472** | Shot Blasting |
| Above + Shot Blasting capacity doubled | **483** | Tank Welding Pool (analytical ceiling) |

Fin Folding and Rib Welding are distinct stations within the same department (D2). A reduction in the first station's service time moves the constraint to the downstream station: at 50.1 min/tank, Rib Welding has a nominal capacity of about 436 tanks per 364 hours. Further capacity expansions are hypothetical interventions, not confirmed factory investments.

**Evidence:** [Controlled experiment results](final_defense/laser_investment_analysis/RESULTS.md) · [Experiment CSV](final_defense/laser_investment_analysis/outputs/experiment_summary.csv) · [Bottleneck migration plot](final_defense/laser_investment_analysis/figures/fig3_bottleneck_migration_roadmap.png) · [Fin Folding sensitivity](final_defense/laser_investment_analysis/figures/fig4_fin_folding_sensitivity.png) · [Assumptions and limitations](final_defense/laser_investment_analysis/ASSUMPTIONS_AND_LIMITATIONS.md)

---

## Interactive demonstrator

**Factory Flow Lab** provides an offline-capable, browser-based view of the production flow, physical layout, and precomputed or live simulation scenarios.

After installing the dependencies below, run from the repository root:

```bash
python final_defense/serve.py
```

Open **http://127.0.0.1:8765** on the same computer. The demonstrator is a local application; the GitHub repository itself does not host a live simulation. Its current Physical Layout View uses the original `S1_Fixed_0m` coordinates, distinct from the selected 40 m/min-cost scenario shown above.

[Demonstrator guide](final_defense/README.md) · [Defense summary](final_defense/DEFENSE_SUMMARY.md) · [Replay data](final_defense/outputs/replays)

## Engineering methodology

```mermaid
flowchart LR
    A["Published factory data"] --> B["Continuous MILP"]
    A --> C["Deterministic SimPy baseline"]
    B --> D["Optimized department coordinates"]
    D --> E["Manhattan transport distances"]
    C --> F["Integrated DES experiments"]
    E --> F
    F --> G["Throughput, cycle time, WIP & bottlenecks"]
```

| Module | Scope | Main evidence |
|---|---|---|
| [Facility layout optimization](flp-milp-benchmark/) | Continuous MILP with PuLP + HiGHS; 10 departments, five scenarios | [Inputs](flp-milp-benchmark/data/) · [Layout outputs](flp-milp-benchmark/outputs/layouts/) · [Feasibility tests](flp-milp-benchmark/tests/) |
| [Discrete-event simulation](flp-simpy-baseline/) | Deterministic SimPy baseline; 14 active stations, five buffers, parallel welding pool | [Production routing diagram](flp-simpy-baseline/results/S0_baseline/visualizations/01_production_routing_diagram.png) · [Baseline outputs](flp-simpy-baseline/results/S0_baseline/) · [Methodology](flp-simpy-baseline/docs/simulation_methodology.md) |
| [MILP–SimPy integration](run_integrated_gate3.py) | Layout coordinates × handling speed × crane assumptions | [Raw dataset](outputs/IME310_Gate3_Raw_Dataset.xlsx) · [Integration contract](flp-simpy-baseline/docs/integration_specification.md) |
| [Final defense](final_defense/) | Replay, controlled what-ifs, bottleneck migration, laser investment sensitivity | [Engineering summary](final_defense/DEFENSE_SUMMARY.md) · [Audit](final_defense/AUDIT.md) · [Laser study](final_defense/laser_investment_analysis/) |

## Verification and limitations

The deterministic baseline is a **software-verified preliminary model**, not a fully calibrated factory replica.

| Station | Team SimPy output | Published actual count | Absolute error |
|---|---:|---:|---:|
| Fin Folding | 419 | 418 | 0.24% |
| Rib Welding | 419 | 436 | 3.90% |
| Shot Blasting | 418 | 469 | 10.87% |

Two of the three comparable stations meet the 10% check. Spot Welding is excluded from the nominal route because its mapping was not confirmed. Published, derived and assumed inputs are separated. Provisional resource capacities, rework probabilities, crane assignment and transport distances remain documented assumptions, not observed operating conditions. Direct cost comparisons across unmatched paper and model distance/rate bases are not valid.

- [Simulation validation report](flp-simpy-baseline/docs/simulation_validation.md)
- [Source traceability](flp-simpy-baseline/docs/simulation_source_traceability.md)
- [Data gaps register](flp-simpy-baseline/data/data_gaps.csv)
- [Simulation assumptions](flp-simpy-baseline/docs/simulation_assumptions.md)
- [MILP geometric verification](flp-milp-benchmark/outputs/verification_toy_summary.csv)

## Reproduce the results

### Setup

Clone the repository and create a Python virtual environment (Python 3.12 recommended; verification tests were run on Python 3.12).

```bash
git clone https://github.com/AhmedAlkaik/ime310-flp-milp-simpy.git
cd ime310-flp-milp-simpy
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.\.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

```bash
python -m pip install -r requirements.txt openpyxl
```

### Run the models (from the repository root)

```bash
# Continuous MILP benchmark (solver runtimes vary)
python flp-milp-benchmark/src/run_experiments.py

# Deterministic S0 production baseline
python flp-simpy-baseline/run_baseline.py

# Integrated layout/handling/crane experiments
python run_integrated_gate3.py

# Final defense and laser sensitivity
python final_defense/bottleneck_analysis.py
python final_defense/generate_evidence.py
python final_defense/laser_investment_analysis/analysis.py
python final_defense/laser_investment_analysis/generate_figures.py
```

These commands regenerate the corresponding output files. Published evidence is already included in the repository for inspection without execution.

### Verification tests

```bash
python -m pytest flp-milp-benchmark/tests flp-simpy-baseline/tests final_defense/tests final_defense/laser_investment_analysis/tests -q
```

**Verification run (26 December 2026): 32 tests passed** on Python 3.12. These are software checks, not evidence of factory-wide calibration.

## Reference

Fikry, I. & Zamzam, N. (2026). *An Integrated Decision-Support Workflow for Facility Layout Planning*. Applied System Innovation, 9(7), 156. [Reference paper](https://www.mdpi.com/2571-5577/9/7/156).

This repository contains the team's academic implementation, experiments and documented assumptions based on the published case study. The original outputs, source modules and technical documentation are preserved.

<sub>Overview graphic generated from committed MILP coordinate and SimPy experiment CSVs. To regenerate it: `python final_defense/generate_readme_overview.py`.</sub>
