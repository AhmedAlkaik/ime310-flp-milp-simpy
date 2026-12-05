"""Test 4: Three parallel welding resources (NOT sequential)."""

import sys
from pathlib import Path

import pytest
import simpy

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.monitoring import SimulationMonitor
from simpy_baseline.resources import StationServer, TankWeldingPool


def test_parallel_welding_pool_concurrency_and_fcfs():
    """Verify Welding 1/2/3 run in parallel with distinct service times and FCFS dispatch."""
    env = simpy.Environment()
    mon = SimulationMonitor(warmup_end=0.0, sim_end=500.0)
    welders = {
        "welding_1": StationServer(env, "welding_1", service_time_min=100.0, monitor=mon),
        "welding_2": StationServer(env, "welding_2", service_time_min=120.0, monitor=mon),
        "welding_3": StationServer(env, "welding_3", service_time_min=50.0, monitor=mon),
    }
    pool = TankWeldingPool(env, welders=welders, monitor=mon, tie_break="ID_ORDER")

    logs = {}

    def tank(tid: int):
        wid, wait_t, svc_t = yield env.process(pool.process_tank(tid))
        logs[tid] = (wid, wait_t, svc_t, env.now)

    for i in (1, 2, 3, 4):
        env.process(tank(i))
    env.run(until=500.0)

    assert logs[1] == ("welding_1", 0.0, 100.0, 100.0)
    assert logs[2] == ("welding_2", 0.0, 120.0, 120.0)
    assert logs[3] == ("welding_3", 0.0, 50.0, 50.0)
    assert logs[4][0] == "welding_3"
    assert logs[4][1] == pytest.approx(50.0)
    assert logs[4][3] == pytest.approx(100.0)

    assert max(v[3] for v in logs.values()) == pytest.approx(120.0)
    assert mon.stations["welding_3"].completed_measurement == 2
    assert mon.stations["tank_welding_pool"].completed_measurement == 4
