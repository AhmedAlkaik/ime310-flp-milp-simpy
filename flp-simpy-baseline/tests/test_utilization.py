"""Test 7: Resource utilization calculation with warm-up and horizon boundary clipping."""

import sys
from pathlib import Path

import pytest

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.monitoring import StationMonitor


def test_utilization_clips_warmup_and_horizon():
    """Verify exact busy-time overlap with [warmup_end, sim_end]."""
    mon = StationMonitor("m1", capacity=1)
    warmup_end = 100.0
    sim_end = 300.0

    mon.record_start(1, arrive_t=50.0, start_t=50.0, warmup_end=warmup_end, sim_end=sim_end)
    mon.record_end(1, end_t=120.0, warmup_end=warmup_end, sim_end=sim_end)

    mon.record_start(2, arrive_t=150.0, start_t=150.0, warmup_end=warmup_end, sim_end=sim_end)
    mon.record_end(2, end_t=200.0, warmup_end=warmup_end, sim_end=sim_end)

    mon.record_start(3, arrive_t=270.0, start_t=270.0, warmup_end=warmup_end, sim_end=sim_end)

    assert mon.busy_time_in_window(warmup_end, sim_end) == pytest.approx(100.0)
    assert mon.utilization_pct(warmup_end, sim_end) == pytest.approx(50.0)
    assert mon.completed_measurement == 2
