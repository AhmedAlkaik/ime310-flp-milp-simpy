"""Verification and acceptance tests for the IME310 Final Defense deliverables."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "flp-simpy-baseline"))

from final_defense.bottleneck_analysis import (
    OPERATING_MINUTES_PER_MONTH,
    PAPER_FIN_FOLDING_LASER_MIN,
    compute_nominal_capacities,
    run_single_experiment,
)
from simpy_baseline.data_loader import load_data_pack

DATA_DIR = REPO_ROOT / "flp-simpy-baseline" / "data"
OUTPUT_DIR = REPO_ROOT / "final_defense" / "outputs"


def test_baseline_regression_and_reproducibility() -> None:
    s1, _ = run_single_experiment("base_1", "B1", "d", "TEST")
    s2, _ = run_single_experiment("base_2", "B2", "d", "TEST")
    assert s1["throughput_364h"] == 419
    assert s1["bottleneck_station"] == "fin_folding"
    assert s1["bottleneck_utilization_pct"] == 100.0
    assert s1["throughput_364h"] == s2["throughput_364h"]
    assert s1["avg_wip"] == s2["avg_wip"]
    assert s1["avg_prod_ct_min"] == s2["avg_prod_ct_min"]


def test_nominal_and_parallel_welding_capacity() -> None:
    pack = load_data_pack(DATA_DIR)
    caps = compute_nominal_capacities(pack)
    assert abs(caps["fin_folding"]["nominal_capacity_per_month"] - (OPERATING_MINUTES_PER_MONTH / 52.2)) < 0.1
    pool_sum = (
        OPERATING_MINUTES_PER_MONTH / caps["welding_1"]["service_time_min"]
        + OPERATING_MINUTES_PER_MONTH / caps["welding_2"]["service_time_min"]
        + OPERATING_MINUTES_PER_MONTH / caps["welding_3"]["service_time_min"]
    )
    assert abs(caps["tank_welding_pool"]["nominal_capacity_per_month"] - pool_sum) < 0.1


def test_laser_intervention_migrates_bottleneck() -> None:
    s, replay = run_single_experiment(
        "laser_test",
        "Laser",
        "d",
        "TEST",
        station_overrides={"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}},
        capture_replay=True,
        replay_max_time=1200.0,
    )
    assert s["bottleneck_station"] == "rib_welding"
    assert s["throughput_364h"] == 436
    assert replay is not None and len(replay["events"]) > 0


def test_event_log_chronological_and_entity_conservation() -> None:
    replay = json.loads((OUTPUT_DIR / "replays" / "baseline.json").read_text(encoding="utf-8"))
    events = replay["events"]
    assert len(events) > 50
    times = [e["t"] for e in events]
    assert times == sorted(times), "Event log must be chronologically ordered."

    s = replay["summary"]
    # total_in_process_wip excludes raw_material_inventory_wip (tanks in transit from WAREHOUSE -> fin_folding)
    in_raw_or_prod = s["total_created_504h"] - s["total_completed_504h"]
    assert in_raw_or_prod >= s["final_wip"]
    assert (in_raw_or_prod - s["final_wip"]) <= 2
    assert 0.0 <= s["bottleneck_utilization_pct"] <= 100.0


def test_all_guided_replays_exist() -> None:
    for name in ("baseline", "handling_slow_10", "handling_fast_40", "demand_stress_530", "laser_paper_39_03", "seq_step_1"):
        p = OUTPUT_DIR / "replays" / f"{name}.json"
        assert p.exists(), f"Missing replay file: {p}"
