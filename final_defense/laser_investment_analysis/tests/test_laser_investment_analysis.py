"""Verification tests for the IME310 Laser Investment Analysis."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
SIMPY_ROOT = REPO_ROOT / "flp-simpy-baseline"
ANALYSIS_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = ANALYSIS_DIR / "outputs"

for p in (str(REPO_ROOT), str(SIMPY_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from final_defense.laser_investment_analysis.analysis import (
    DATA_DIR,
    OPERATING_MINUTES_PER_MONTH,
    PAPER_FIN_FOLDING_LASER_MIN,
    PROJECT_BASELINE_FIN_FOLDING_MIN,
    compute_station_capacities,
    diagnose_bottleneck_by_perturbation,
    line_nominal_ceiling,
    run_sim_metrics,
)
from simpy_baseline.data_loader import load_data_pack


@pytest.fixture(scope="module")
def raw_json() -> dict:
    return json.loads((DATA_DIR / "simulation_config.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def data_pack():
    return load_data_pack(DATA_DIR)


def test_analytical_capacities_reference_values(data_pack):
    caps = {r["station_id"]: r["nominal_capacity"] for r in compute_station_capacities(data_pack, None)}
    assert caps["fin_folding"] == pytest.approx(418.39, abs=0.05)
    assert caps["rib_welding"] == pytest.approx(435.93, abs=0.05)
    assert caps["shot_blasting"] == pytest.approx(472.73, abs=0.05)
    assert caps["tank_welding_pool"] == pytest.approx(482.72, abs=0.1)

    caps_laser = {
        r["station_id"]: r["nominal_capacity"]
        for r in compute_station_capacities(data_pack, {"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}})
    }
    assert caps_laser["fin_folding"] == pytest.approx(559.57, abs=0.05)
    assert caps_laser["rib_welding"] == caps["rib_welding"]

    ceiling_before = line_nominal_ceiling(compute_station_capacities(data_pack, None))
    ceiling_after = line_nominal_ceiling(
        compute_station_capacities(data_pack, {"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}})
    )
    assert ceiling_before["station_id"] == "fin_folding"
    assert ceiling_after["station_id"] == "rib_welding"


def test_processing_time_override_and_isolation(raw_json, data_pack):
    a = run_sim_metrics("a", raw_json, data_pack)
    b = run_sim_metrics(
        "b",
        raw_json,
        data_pack,
        station_overrides={"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}},
    )
    assert a["fin_folding_time_min"] == pytest.approx(PROJECT_BASELINE_FIN_FOLDING_MIN)
    assert b["fin_folding_time_min"] == pytest.approx(PAPER_FIN_FOLDING_LASER_MIN)
    assert a["warmup_hours"] == 140.0
    assert a["measurement_hours"] == 364.0
    assert b["warmup_hours"] == 140.0
    assert b["measurement_hours"] == 364.0
    assert abs((a["total_completed"] + a["final_wip"]) - a["total_created"]) <= 1
    assert abs((b["total_completed"] + b["final_wip"]) - b["total_created"]) <= 1
    assert b["throughput_meas"] >= a["throughput_meas"]


def test_deterministic_reproducibility(raw_json, data_pack):
    r1 = run_sim_metrics("r1", raw_json, data_pack)
    r2 = run_sim_metrics("r2", raw_json, data_pack)
    assert r1["throughput_meas"] == r2["throughput_meas"]
    assert r1["avg_wip"] == r2["avg_wip"]
    assert r1["avg_prod_ct_min"] == r2["avg_prod_ct_min"]
    assert r1["final_wip"] == r2["final_wip"]


def test_perturbation_diagnosis_structure(raw_json, data_pack):
    m = run_sim_metrics(
        "exp_d_test",
        raw_json,
        data_pack,
        station_overrides={
            "fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN},
            "rib_welding": {"capacity": 2},
            "shot_blasting": {"capacity": 2},
        },
    )
    diag = diagnose_bottleneck_by_perturbation(m, raw_json, data_pack, m["station_overrides"])
    assert "primary_constraint" in diag
    assert "diagnosis_type" in diag
    by_cand = {p["candidate"]: p for p in diag["perturbations"]}
    # Fin folding should NOT be the binding constraint after shot blasting x2
    assert by_cand["fin_folding"]["delta_throughput"] <= 1


def test_warmup_exclusion_window_effect(raw_json, data_pack):
    m = run_sim_metrics(
        "wu_test",
        raw_json,
        data_pack,
        station_overrides={"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}},
        warmup_minutes=8400.0,
        measurement_minutes=OPERATING_MINUTES_PER_MONTH,
    )
    assert m["total_hours"] == 504.0
    assert m["measurement_hours"] == 364.0
    assert m["total_completed"] > m["throughput_meas"]
