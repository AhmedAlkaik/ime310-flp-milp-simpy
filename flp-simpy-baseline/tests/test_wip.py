"""Test 6: Exact time-weighted WIP calculation inside measurement window."""

import sys
from pathlib import Path

import pytest

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.monitoring import TimeWeightedWIPTracker


def test_time_weighted_wip_excludes_warmup_and_integrates_exactly():
    """Hand-computed verification of Integral WIP(t) dt / Measurement Duration."""
    tracker = TimeWeightedWIPTracker("test_buffer")
    warmup_end = 10.0
    sim_end = 50.0

    tracker.increment(2.0, warmup_end, sim_end)
    tracker.increment(8.0, warmup_end, sim_end)
    tracker.increment(20.0, warmup_end, sim_end)
    tracker.decrement(35.0, warmup_end, sim_end)
    tracker.decrement(35.0, warmup_end, sim_end)
    avg_wip = tracker.finalize(warmup_end, sim_end)

    assert avg_wip == pytest.approx(2.0)
    assert tracker.max_count_in_window == 3


def test_negative_wip_raises():
    tracker = TimeWeightedWIPTracker("bad_buffer")
    with pytest.raises(AssertionError):
        tracker.decrement(5.0, 0.0, 10.0)
