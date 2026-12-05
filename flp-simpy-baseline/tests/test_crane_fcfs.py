"""Test 5: Isolated Overhead Crane FCFS unit test using explicitly synthetic durations."""

import sys
from pathlib import Path

import pytest
import simpy

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.monitoring import SimulationMonitor
from simpy_baseline.resources import OverheadCrane


def test_crane_fcfs_isolated_synthetic():
    """Verify capacity=1 FCFS behavior, waiting times, and utilization on synthetic moves."""
    env = simpy.Environment()
    mon = SimulationMonitor(warmup_end=0.0, sim_end=100.0)
    crane = OverheadCrane(env, monitor=mon, capacity=1)

    order = []
    waits = {}

    def move_request(tid: int, req_t: float, synthetic_duration: float):
        yield env.timeout(req_t)
        w = yield env.process(crane.move_tank(tid, duration_min=synthetic_duration))
        waits[tid] = w
        order.append((tid, env.now))

    env.process(move_request(1, 0.0, 20.0))
    env.process(move_request(2, 5.0, 15.0))
    env.process(move_request(3, 10.0, 10.0))
    env.run(until=100.0)

    assert [tid for tid, _ in order] == [1, 2, 3]
    assert waits[1] == pytest.approx(0.0)
    assert waits[2] == pytest.approx(15.0)
    assert waits[3] == pytest.approx(25.0)
    assert mon.stations["overhead_crane"].completed_measurement == 3
    assert mon.stations["overhead_crane"].busy_time_in_window(0.0, 100.0) == pytest.approx(45.0)
    assert mon.stations["overhead_crane"].utilization_pct(0.0, 100.0) == pytest.approx(45.0)
