"""Tests 1 & 2: One machine / one job, and one machine / multiple jobs (FCFS + throughput)."""

import sys
from pathlib import Path

import pytest
import simpy

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.monitoring import SimulationMonitor
from simpy_baseline.resources import StationServer


def test_single_machine_single_job():
    """TEST 1: Verify exact deterministic processing time and zero wait for 1 job."""
    env = simpy.Environment()
    mon = SimulationMonitor(warmup_end=0.0, sim_end=100.0)
    mon.register_wip("q", category="queue")
    station = StationServer(env, "fin_folding", service_time_min=52.2, monitor=mon, wip_queue_name="q")

    results = {}

    def job():
        wait_t, svc_t = yield env.process(station.process_tank(1))
        results["wait"] = wait_t
        results["svc"] = svc_t
        results["end"] = env.now

    env.process(job())
    env.run(until=100.0)

    assert results["wait"] == pytest.approx(0.0)
    assert results["svc"] == pytest.approx(52.2)
    assert results["end"] == pytest.approx(52.2)
    assert mon.stations["fin_folding"].completed_measurement == 1


def test_single_machine_multiple_jobs_fcfs():
    """TEST 2: Verify strict FCFS order, queueing wait times, and throughput."""
    env = simpy.Environment()
    mon = SimulationMonitor(warmup_end=0.0, sim_end=200.0)
    mon.register_wip("q", category="queue")
    station = StationServer(env, "m1", service_time_min=30.0, monitor=mon, wip_queue_name="q")

    completion_order = []
    waits = {}

    def job(tid: int, arrival_t: float):
        yield env.timeout(arrival_t)
        wait_t, _ = yield env.process(station.process_tank(tid))
        waits[tid] = wait_t
        completion_order.append((tid, env.now))

    env.process(job(1, 0.0))
    env.process(job(2, 10.0))
    env.process(job(3, 20.0))
    env.run(until=200.0)

    assert [t for t, _ in completion_order] == [1, 2, 3]
    assert [end for _, end in completion_order] == pytest.approx([30.0, 60.0, 90.0])
    assert waits[1] == pytest.approx(0.0)
    assert waits[2] == pytest.approx(20.0)
    assert waits[3] == pytest.approx(40.0)
    assert mon.stations["m1"].completed_measurement == 3
