"""SimPy resources: single stations, parallel welding pool, and 5-ton overhead crane."""

from __future__ import annotations

from typing import Generator

import simpy

from .monitoring import SimulationMonitor, StationMonitor


class StationServer:
    """Single-station FCFS SimPy resource with deterministic service time."""

    def __init__(
        self,
        env: simpy.Environment,
        station_id: str,
        service_time_min: float,
        monitor: SimulationMonitor,
        capacity: int = 1,
        wip_queue_name: str | None = None,
        wip_station_name: str | None = None,
        event_logger: object | None = None,
    ) -> None:
        if service_time_min <= 0:
            raise ValueError(f"Service time for '{station_id}' must be positive, got {service_time_min}.")
        self.env = env
        self.station_id = station_id
        self.service_time_min = float(service_time_min)
        self.capacity = int(capacity)
        self.resource = simpy.Resource(env, capacity=self.capacity)
        self.monitor = monitor
        self.stat_monitor: StationMonitor = monitor.register_station(station_id, capacity=self.capacity)
        self.wip_queue_name = wip_queue_name
        self.wip_station_name = wip_station_name
        self.event_logger = event_logger

    def process_tank(
        self,
        tank_id: int,
        service_time_override: float | None = None,
        on_service_start: object | None = None,
    ) -> Generator[simpy.Event, None, tuple[float, float]]:
        """Process a tank FCFS and return (wait_time_min, service_time_min)."""
        svc_time = float(service_time_override) if service_time_override is not None else self.service_time_min
        arrive_t = self.env.now

        if self.wip_queue_name:
            self.monitor.wip_enter(self.wip_queue_name, arrive_t)
        if self.wip_station_name:
            self.monitor.wip_enter(self.wip_station_name, arrive_t)
        if self.event_logger is not None:
            self.event_logger.log(arrive_t, "queue_enter", entity_id=tank_id, station_id=self.station_id)

        with self.resource.request() as req:
            yield req
            start_t = self.env.now
            wait_t = start_t - arrive_t
            if self.wip_queue_name:
                self.monitor.wip_exit(self.wip_queue_name, start_t)
            if callable(on_service_start):
                on_service_start()

            self.stat_monitor.record_start(
                tank_id, arrive_t, start_t, self.monitor.warmup_end, self.monitor.sim_end
            )
            if self.event_logger is not None:
                self.event_logger.log(
                    start_t, "processing_start", entity_id=tank_id, station_id=self.station_id, duration=svc_time
                )
            yield self.env.timeout(svc_time)
            end_t = self.env.now
            self.stat_monitor.record_end(tank_id, end_t, self.monitor.warmup_end, self.monitor.sim_end)
            if self.event_logger is not None:
                self.event_logger.log(end_t, "processing_end", entity_id=tank_id, station_id=self.station_id)

        if self.wip_station_name:
            self.monitor.wip_exit(self.wip_station_name, end_t)

        return wait_t, svc_time


class TankWeldingPool:
    """Candidate parallel resource pool for Welding 1, Welding 2, and Welding 3.

    Dispatch policy (ASSUMED): shared FCFS queue to the next available server.
    Each welder preserves its own distinct service time, utilization, and throughput.
    """

    def __init__(
        self,
        env: simpy.Environment,
        welders: dict[str, StationServer],
        monitor: SimulationMonitor,
        tie_break: str = "ID_ORDER",
        event_logger: object | None = None,
    ) -> None:
        if not welders:
            raise ValueError("TankWeldingPool requires at least one welder server.")
        self.env = env
        self.welders = welders
        self.monitor = monitor
        self.tie_break = tie_break
        self.event_logger = event_logger

        if tie_break == "FASTEST_FIRST":
            ordered_ids = sorted(welders.keys(), key=lambda wid: welders[wid].service_time_min)
        else:
            ordered_ids = list(welders.keys())

        # Store of currently idle welder IDs; .get() serves waiting tanks in strict FCFS order
        self.available_welders = simpy.Store(env, capacity=len(ordered_ids))
        for wid in ordered_ids:
            self.available_welders.items.append(wid)

        self.pool_monitor = monitor.register_station("tank_welding_pool", capacity=len(ordered_ids))
        self.pool_queue_wip = "welding_pool_queue_wip"
        if self.pool_queue_wip not in monitor.wip:
            monitor.register_wip(self.pool_queue_wip, category="queue")

    def process_tank(self, tank_id: int) -> Generator[simpy.Event, None, tuple[str, float, float]]:
        """Wait FCFS for next available welder, process on it, and return (welder_id, wait, svc)."""
        arrive_t = self.env.now
        self.monitor.wip_enter(self.pool_queue_wip, arrive_t)
        if self.event_logger is not None:
            self.event_logger.log(arrive_t, "queue_enter", entity_id=tank_id, station_id="tank_welding_pool")

        welder_id: str = yield self.available_welders.get()
        start_t = self.env.now
        self.monitor.wip_exit(self.pool_queue_wip, start_t)

        wait_t = start_t - arrive_t
        welder = self.welders[welder_id]
        svc_time = welder.service_time_min

        self.pool_monitor.record_start(tank_id, arrive_t, start_t, self.monitor.warmup_end, self.monitor.sim_end)
        with welder.resource.request() as req:
            yield req
            welder.stat_monitor.record_start(
                tank_id, arrive_t, start_t, self.monitor.warmup_end, self.monitor.sim_end
            )
            if self.event_logger is not None:
                self.event_logger.log(
                    start_t, "processing_start", entity_id=tank_id, station_id=welder_id, duration=svc_time, pool="tank_welding_pool"
                )
            yield self.env.timeout(svc_time)
            end_t = self.env.now
            welder.stat_monitor.record_end(tank_id, end_t, self.monitor.warmup_end, self.monitor.sim_end)
            if self.event_logger is not None:
                self.event_logger.log(
                    end_t, "processing_end", entity_id=tank_id, station_id=welder_id, pool="tank_welding_pool"
                )

        self.pool_monitor.record_end(tank_id, end_t, self.monitor.warmup_end, self.monitor.sim_end)
        yield self.available_welders.put(welder_id)
        return welder_id, wait_t, svc_time


class OverheadCrane:
    """Reusable 5-ton overhead crane (capacity=1, FCFS).

    Not assigned to baseline factory links automatically while crane speed, load/unload times,
    and crane-required links remain unpublished. Verified via isolated FCFS unit tests.
    """

    def __init__(
        self,
        env: simpy.Environment,
        monitor: SimulationMonitor,
        capacity: int = 1,
        resource_id: str = "overhead_crane",
        event_logger: object | None = None,
    ) -> None:
        self.env = env
        self.resource_id = resource_id
        self.capacity = capacity
        self.resource = simpy.Resource(env, capacity=capacity)
        self.monitor = monitor
        self.event_logger = event_logger
        self.stat_monitor = monitor.register_station(resource_id, capacity=capacity)
        if "crane_queue_wip" not in monitor.wip:
            monitor.register_wip("crane_queue_wip", category="crane_queue")

    def move_tank(self, tank_id: int, duration_min: float) -> Generator[simpy.Event, None, float]:
        """Acquire crane FCFS, hold for duration_min, and return crane wait time."""
        if duration_min < 0:
            raise ValueError(f"Crane duration must be non-negative, got {duration_min}.")
        arrive_t = self.env.now
        self.monitor.wip_enter("crane_queue_wip", arrive_t)
        if self.event_logger is not None:
            self.event_logger.log(arrive_t, "crane_wait_start", entity_id=tank_id, station_id=self.resource_id)

        with self.resource.request() as req:
            yield req
            start_t = self.env.now
            wait_t = start_t - arrive_t
            self.monitor.wip_exit("crane_queue_wip", start_t)
            self.stat_monitor.record_start(
                tank_id, arrive_t, start_t, self.monitor.warmup_end, self.monitor.sim_end
            )
            if self.event_logger is not None:
                self.event_logger.log(
                    start_t, "crane_move_start", entity_id=tank_id, station_id=self.resource_id, duration=duration_min
                )
            yield self.env.timeout(duration_min)
            end_t = self.env.now
            self.stat_monitor.record_end(tank_id, end_t, self.monitor.warmup_end, self.monitor.sim_end)
            if self.event_logger is not None:
                self.event_logger.log(end_t, "crane_move_end", entity_id=tank_id, station_id=self.resource_id)

        return wait_t
