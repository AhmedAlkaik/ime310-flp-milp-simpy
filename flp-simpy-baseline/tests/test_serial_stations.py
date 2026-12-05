"""Test 3: Two serial stations — routing and downstream queue waiting."""

import sys
from pathlib import Path

import pytest
import simpy

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.monitoring import SimulationMonitor
from simpy_baseline.resources import StationServer


def test_two_serial_machines_downstream_waiting():
    """Verify serial handoff and downstream bottleneck queueing."""
    env = simpy.Environment()
    mon = SimulationMonitor(warmup_end=0.0, sim_end=200.0)
    mon.register_wip("q1", category="queue")
    mon.register_wip("q2", category="queue")

    s1 = StationServer(env, "s1_fast", service_time_min=10.0, monitor=mon, wip_queue_name="q1")
    s2 = StationServer(env, "s2_slow", service_time_min=25.0, monitor=mon, wip_queue_name="q2")

    s2_waits = {}
    completions = {}

    def flow(tid: int, arrival_t: float):
        yield env.timeout(arrival_t)
        yield env.process(s1.process_tank(tid))
        w2, _ = yield env.process(s2.process_tank(tid))
        s2_waits[tid] = w2
        completions[tid] = env.now

    env.process(flow(1, 0.0))
    env.process(flow(2, 5.0))
    env.run(until=200.0)

    assert s2_waits[1] == pytest.approx(0.0)
    assert s2_waits[2] == pytest.approx(15.0)
    assert completions[1] == pytest.approx(35.0)
    assert completions[2] == pytest.approx(60.0)
    assert mon.stations["s1_fast"].completed_measurement == 2
    assert mon.stations["s2_slow"].completed_measurement == 2
