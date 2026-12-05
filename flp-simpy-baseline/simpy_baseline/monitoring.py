"""KPI monitoring: time-weighted WIP, busy-time utilization, queues, and entity logs."""

from __future__ import annotations

from dataclasses import dataclass, field


class TimeWeightedWIPTracker:
    """Computes exact time-weighted average WIP within [warmup_end, sim_end]."""

    def __init__(self, name: str, category: str = "buffer") -> None:
        self.name = name
        self.category = category
        self.current_count: int = 0
        self.last_time: float = 0.0
        self._weighted_area: float = 0.0
        self.max_count_in_window: int = 0

    def _accumulate(self, now: float, warmup_end: float, sim_end: float) -> None:
        """Integrate current_count over overlap([last_time, now], [warmup_end, sim_end])."""
        if now < self.last_time:
            raise ValueError(f"Time moved backwards in WIP tracker '{self.name}': {now} < {self.last_time}")
        overlap_start = max(self.last_time, warmup_end)
        overlap_end = min(now, sim_end)
        if overlap_end > overlap_start:
            self._weighted_area += self.current_count * (overlap_end - overlap_start)
            if self.current_count > self.max_count_in_window:
                self.max_count_in_window = self.current_count
        self.last_time = now

    def increment(self, now: float, warmup_end: float, sim_end: float) -> None:
        self._accumulate(now, warmup_end, sim_end)
        self.current_count += 1
        if warmup_end <= now <= sim_end and self.current_count > self.max_count_in_window:
            self.max_count_in_window = self.current_count

    def decrement(self, now: float, warmup_end: float, sim_end: float) -> None:
        self._accumulate(now, warmup_end, sim_end)
        self.current_count -= 1
        if self.current_count < 0:
            raise AssertionError(f"Negative WIP detected in '{self.name}' at t={now}.")

    def finalize(self, warmup_end: float, sim_end: float) -> float:
        """Flush final interval up to sim_end and return time-weighted average WIP."""
        self._accumulate(sim_end, warmup_end, sim_end)
        duration = sim_end - warmup_end
        if duration <= 0:
            return 0.0
        return self._weighted_area / duration


class StationMonitor:
    """Tracks throughput, queue wait times, and measurement-window utilization."""

    def __init__(self, station_id: str, capacity: int = 1) -> None:
        self.station_id = station_id
        self.capacity = capacity
        self.completed_warmup: int = 0
        self.completed_measurement: int = 0
        self.total_started: int = 0
        self.wait_times_measurement: list[float] = []
        self.service_times_measurement: list[float] = []
        self._busy_intervals: list[tuple[float, float]] = []
        self._active_starts: dict[int, float] = {}

    def record_start(self, tank_id: int, arrive_t: float, start_t: float, warmup_end: float, sim_end: float) -> None:
        wait = start_t - arrive_t
        if wait < -1e-9:
            raise AssertionError(f"Negative wait time at {self.station_id}: {wait}")
        wait = max(0.0, wait)
        self.total_started += 1
        self._active_starts[tank_id] = start_t
        if warmup_end <= start_t <= sim_end:
            self.wait_times_measurement.append(wait)

    def record_end(self, tank_id: int, end_t: float, warmup_end: float, sim_end: float) -> None:
        start_t = self._active_starts.pop(tank_id, None)
        if start_t is None:
            raise AssertionError(f"Station '{self.station_id}' ended unstarted tank {tank_id}.")
        self._busy_intervals.append((start_t, end_t))
        if end_t < warmup_end:
            self.completed_warmup += 1
        elif end_t <= sim_end:
            self.completed_measurement += 1
            self.service_times_measurement.append(end_t - start_t)

    def busy_time_in_window(self, warmup_end: float, sim_end: float) -> float:
        """Return total server-minutes of busy overlap inside [warmup_end, sim_end]."""
        total = 0.0
        for s, e in self._busy_intervals:
            os = max(s, warmup_end)
            oe = min(e, sim_end)
            if oe > os:
                total += oe - os
        # Include jobs still active when the simulation clock reaches sim_end
        for s in self._active_starts.values():
            os = max(s, warmup_end)
            if sim_end > os:
                total += sim_end - os
        return total

    def utilization_pct(self, warmup_end: float, sim_end: float) -> float:
        """Compute Busy Time / (Capacity * Measurement Duration) * 100."""
        duration = sim_end - warmup_end
        if duration <= 0 or self.capacity <= 0:
            return 0.0
        util = (self.busy_time_in_window(warmup_end, sim_end) / (self.capacity * duration)) * 100.0
        if util > 100.0 + 1e-6:
            raise AssertionError(f"Utilization > 100% at '{self.station_id}': {util:.4f}%")
        return min(util, 100.0)


@dataclass
class EntityRecord:
    """Lifecycle record for a single simulated transformer tank."""

    tank_id: int
    created_time: float
    warehouse_enter_time: float | None = None
    raw_area_enter_time: float | None = None
    production_release_time: float | None = None
    completion_time: float | None = None
    terminal_node: str | None = None
    total_wait_time_min: float = 0.0
    total_service_time_min: float = 0.0
    total_transport_time_min: float = 0.0
    assigned_welder: str | None = None
    route_history: list[str] = field(default_factory=list)

    @property
    def system_cycle_time_min(self) -> float | None:
        if self.completion_time is None:
            return None
        return self.completion_time - self.created_time

    @property
    def production_cycle_time_min(self) -> float | None:
        if self.completion_time is None or self.production_release_time is None:
            return None
        return self.completion_time - self.production_release_time

    def cohort(self, warmup_end: float, sim_end: float) -> str:
        """Classify entity cohort to avoid warm-up bias in cycle-time reporting."""
        if self.completion_time is None:
            return "in_system_at_end"
        if self.completion_time < warmup_end:
            return "warmup_completed"
        if self.completion_time <= sim_end:
            if self.created_time >= warmup_end:
                return "fully_observed_measurement"
            return "warmup_carryover"
        return "post_horizon"


class SimulationMonitor:
    """Central collector for WIP, station KPIs, crane KPIs, and tank entity logs."""

    def __init__(self, warmup_end: float, sim_end: float) -> None:
        self.warmup_end = warmup_end
        self.sim_end = sim_end
        self.stations: dict[str, StationMonitor] = {}
        self.wip: dict[str, TimeWeightedWIPTracker] = {}
        self.entities: dict[int, EntityRecord] = {}
        self.completed_tank_ids: list[int] = []

    def register_station(self, station_id: str, capacity: int = 1) -> StationMonitor:
        mon = StationMonitor(station_id=station_id, capacity=capacity)
        self.stations[station_id] = mon
        return mon

    def register_wip(self, name: str, category: str = "buffer") -> TimeWeightedWIPTracker:
        tracker = TimeWeightedWIPTracker(name=name, category=category)
        self.wip[name] = tracker
        return tracker

    def wip_enter(self, name: str, now: float) -> None:
        self.wip[name].increment(now, self.warmup_end, self.sim_end)

    def wip_exit(self, name: str, now: float) -> None:
        self.wip[name].decrement(now, self.warmup_end, self.sim_end)

    def register_entity(self, tank_id: int, created_time: float) -> EntityRecord:
        rec = EntityRecord(tank_id=tank_id, created_time=created_time)
        self.entities[tank_id] = rec
        return rec

    def finalize_wip(self) -> dict[str, float]:
        return {name: tracker.finalize(self.warmup_end, self.sim_end) for name, tracker in self.wip.items()}
