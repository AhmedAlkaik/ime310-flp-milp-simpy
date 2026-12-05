"""Test 8: Nominal routing graph validation and integrated pilot simulation."""

import sys
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.config import SimulationConfig
from simpy_baseline.data_loader import load_data_pack
from simpy_baseline.routing import RoutingGraph
from simpy_baseline.simulation import run_simulation

DATA_DIR = MODULE_ROOT / "data"
RESULTS_DIR = MODULE_ROOT / "results" / "S0_baseline"


def test_nominal_route_excludes_spot_welding_and_rework():
    pack = load_data_pack(DATA_DIR)
    cfg = SimulationConfig.from_json_config(
        pack.simulation_config_raw,
        data_dir=DATA_DIR,
        results_dir=RESULTS_DIR,
        visualization_dir=RESULTS_DIR / "visualizations",
    )
    graph = RoutingGraph(pack, cfg)
    seq = graph.active_sequence

    assert seq[0] == "raw_material_input"
    assert seq[-1] == "painted_tanks_storage"
    assert "spot_welding" not in seq
    assert "manual_sanding" not in seq
    assert "re_welding_fix" not in seq
    assert "welded_ribs_buffer" not in seq
    assert "tank_welding_pool" in seq


def test_cannot_activate_spot_welding_without_valid_edges():
    pack = load_data_pack(DATA_DIR)
    cfg = SimulationConfig.from_json_config(
        pack.simulation_config_raw,
        data_dir=DATA_DIR,
        results_dir=RESULTS_DIR,
        visualization_dir=RESULTS_DIR / "visualizations",
        include_spot_welding=False,
    )
    graph = RoutingGraph(pack, cfg)
    assert "spot_welding" not in graph.active_sequence


def test_integrated_nominal_pilot_runs_cleanly():
    """TEST 8: End-to-end nominal pilot sanity test over full horizon."""
    pack = load_data_pack(DATA_DIR)
    cfg = SimulationConfig.from_json_config(
        pack.simulation_config_raw,
        data_dir=DATA_DIR,
        results_dir=RESULTS_DIR,
        visualization_dir=RESULTS_DIR / "visualizations",
        arrival_scenario="unlimited_supply",
        verbose_warnings=False,
    )
    res = run_simulation(cfg, data_pack=pack)
    sys_row = res.outputs.system_results.iloc[0]

    assert sys_row["system_throughput_units"] > 0
    assert sys_row["crane_jobs_in_window"] == 0
    assert sys_row["avg_total_in_process_wip"] < 20.0
    assert sys_row["fully_observed_count"] > 350
    assert (res.outputs.utilization_statistics["simpy_utilization_pct"] <= 100.0 + 1e-6).all()
    assert (res.outputs.wip_statistics["time_weighted_avg_wip"] >= 0.0).all()
