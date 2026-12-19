"""Factory assembly: builds stations, resources, buffers, routing, and monitors."""

from __future__ import annotations

import simpy

from .config import SimulationConfig
from .data_loader import BaselineDataPack
from .monitoring import SimulationMonitor
from .resources import OverheadCrane, StationServer, TankWeldingPool
from .routing import RoutingGraph
from .source import PullTrigger
from .transport import TransportManager


class TransformerTankFactory:
    """Assembles the discrete-event model from validated CSV/JSON inputs."""

    def __init__(
        self,
        env: simpy.Environment,
        data_pack: BaselineDataPack,
        config: SimulationConfig,
    ) -> None:
        self.env = env
        self.data_pack = data_pack
        self.config = config

        self.routing = RoutingGraph(data_pack=data_pack, config=config)
        self.monitor = SimulationMonitor(
            warmup_end=config.warmup_minutes,
            sim_end=config.total_minutes,
        )
        self._register_wip_trackers()

        self.stations: dict[str, StationServer] = {}
        self._build_stations()

        welders = {
            wid: self.stations[wid]
            for wid in ("welding_1", "welding_2", "welding_3")
        }
        self.welding_pool = TankWeldingPool(
            env=env,
            welders=welders,
            monitor=self.monitor,
            tie_break=config.welding_tie_break,
            event_logger=config.event_logger,
        )

        self.crane = OverheadCrane(
            env=env,
            monitor=self.monitor,
            capacity=config.crane_capacity,
            event_logger=config.event_logger,
        )
        self.transport = TransportManager(
            env=env,
            data_pack=data_pack,
            config=config,
            crane=self.crane,
            event_logger=config.event_logger,
        )
        self.pull_trigger = PullTrigger(env) if config.arrival_scenario == "unlimited_supply" else None

        if config.verbose_warnings:
            self.print_startup_warnings()

    def _register_wip_trackers(self) -> None:
        """Initialize all buffer, queue, and area WIP trackers."""
        for buf_name in (
            "warehouse_wip",
            "raw_material_area_wip",
            "welded_ribs_wip",
            "testing_waiting_wip",
            "painted_tanks_storage_wip",
        ):
            self.monitor.register_wip(buf_name, category="buffer")

        for zone_name in (
            "raw_material_inventory_wip",
            "preassembly_wip",
            "welding_assembly_wip",
            "testing_area_wip",
            "painting_line_wip",
            "total_in_process_wip",
        ):
            self.monitor.register_wip(zone_name, category="zone")

    def _build_stations(self) -> None:
        """Instantiate StationServer objects (excluding unmapped stations unless requested)."""
        cap_map = {
            str(r["station_id"]): int(r["provisional_capacity"])
            for _, r in self.data_pack.resources.iterrows()
        }

        for _, row in self.data_pack.stations.iterrows():
            sid = str(row["station_id"])
            if sid == "spot_welding" and not self.config.include_spot_welding:
                # Explicitly keep spot_welding unmapped and uninstantiated in nominal route
                continue

            if self.config.service_time_mode == "fully_derived":
                svc_time = float(row["derived_service_time_from_figures_min"])
            elif self.config.service_time_mode == "provisional_hybrid":
                svc_time = float(row["runtime_time_provisional_min"])
            else:
                raise ValueError(f"Unknown service_time_mode: {self.config.service_time_mode}")

            cap = cap_map.get(sid, 1)
            if self.config.station_overrides and sid in self.config.station_overrides:
                ov = self.config.station_overrides[sid]
                if "service_time_min" in ov and ov["service_time_min"] is not None:
                    svc_time = float(ov["service_time_min"])
                if "capacity" in ov and ov["capacity"] is not None:
                    cap = int(ov["capacity"])

            q_wip = f"{sid}_queue_wip"
            self.monitor.register_wip(q_wip, category="station_queue")

            self.stations[sid] = StationServer(
                env=self.env,
                station_id=sid,
                service_time_min=svc_time,
                monitor=self.monitor,
                capacity=cap,
                wip_queue_name=q_wip,
                event_logger=self.config.event_logger,
            )

    def print_startup_warnings(self) -> None:
        """Print transparent unresolved assumptions and unmapped stations at run start."""
        print("=" * 72)
        print("TRANSFORMER TANK BASELINE SIMULATION — PROVISIONAL ASSUMPTIONS & WARNINGS")
        print("=" * 72)
        print(f"Scenario        : {self.config.arrival_scenario}")
        print(f"Service Times   : {self.config.service_time_mode}")
        print(f"Transport Mode  : {self.config.transport_mode} (crane links={len(self.config.crane_required_links)})")
        print(
            f"Clock & Horizon : {self.config.warmup_minutes:.0f} min warm-up + "
            f"{self.config.measurement_minutes:.0f} min measurement = {self.config.total_minutes:.0f} min"
        )
        print("WARNINGS:")
        print("  [UNMAPPED] spot_welding is excluded from the nominal Figure 5 tank route.")
        print("  [DISABLED] Rust & welding-defect rework branches disabled (probabilities/times missing).")
        print("  [ASSUMED]  Welding 1/2/3 modeled as parallel pool (FCFS next-free); dispatch unconfirmed.")
        print("  [ASSUMED]  Painting 6-step order inferred from Figures 8-9; capacities default to 1.")
        print("  [UNRESOLVED] 5-ton crane speed, load/unload times, and crane-required edges unassigned.")
        print("=" * 72)
