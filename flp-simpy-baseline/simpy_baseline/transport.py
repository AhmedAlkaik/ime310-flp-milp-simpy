"""Configurable material transport and optional overhead crane dispatch."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generator

import pandas as pd
import simpy

from .config import SimulationConfig
from .data_loader import BaselineDataPack
from .resources import OverheadCrane


@dataclass(frozen=True)
class TransportLinkData:
    from_area: str
    to_area: str
    distance_m: float
    reported_table_a4_min: float
    speed_40_min: float
    handling_resource: str
    crane_required: str


class TransportManager:
    """Resolves Appendix A3/A4 transfer delays and optional crane usage between nodes."""

    def __init__(
        self,
        env: simpy.Environment,
        data_pack: BaselineDataPack,
        config: SimulationConfig,
        crane: OverheadCrane | None = None,
        event_logger: object | None = None,
    ) -> None:
        self.env = env
        self.config = config
        self.crane = crane
        self.event_logger = event_logger

        self.links: dict[tuple[str, str], TransportLinkData] = {}
        for _, row in data_pack.transport_links.iterrows():
            key = (str(row["from_area_id"]), str(row["to_area_id"]))
            self.links[key] = TransportLinkData(
                from_area=key[0],
                to_area=key[1],
                distance_m=float(row["distance_table_A3_m"]),
                reported_table_a4_min=float(row["reported_transport_time_table_A4_min"]),
                speed_40_min=float(row["time_if_speed_40_m_per_min"]),
                handling_resource=str(row["handling_resource"]),
                crane_required=str(row["crane_required"]),
            )

        self._coords: dict[str, tuple[float, float]] = {}
        if self.config.transport_mode == "MANHATTAN_PARAMETERIZED":
            if not self.config.milp_coordinates_csv:
                raise ValueError("milp_coordinates_csv must be set for MANHATTAN_PARAMETERIZED mode.")
            coords_df = pd.read_csv(self.config.milp_coordinates_csv)
            for _, row in coords_df.iterrows():
                self._coords[str(row["id"])] = (float(row["x"]), float(row["y"]))

    def _link_delay(self, area_pair: tuple[str, str]) -> float:
        link = self.links.get(area_pair)
        if link is None:
            return 0.0
        if self.config.transport_mode == "NONE":
            return 0.0
        if self.config.transport_mode == "SPEED_40":
            return link.speed_40_min
        if self.config.transport_mode == "TABLE_A4":
            return link.reported_table_a4_min
        if self.config.transport_mode == "MANHATTAN_PARAMETERIZED":
            if area_pair == ("WAREHOUSE", "D1"):
                return link.reported_table_a4_min
            u, v = area_pair
            if u not in self._coords or v not in self._coords:
                raise KeyError(f"Missing MILP coordinates for link {area_pair}")
            xu, yu = self._coords[u]
            xv, yv = self._coords[v]
            dist_m = abs(xu - xv) + abs(yu - yv)
            return dist_m / float(self.config.handling_speed_m_per_min)
        raise ValueError(f"Unknown transport_mode: {self.config.transport_mode}")

    def get_area_pairs_for_transition(self, from_node: str, to_node: str) -> list[tuple[str, str]]:
        """Map a routing node transition to Appendix A3/A4 area link(s)."""
        mapping: dict[tuple[str, str], list[tuple[str, str]]] = {
            ("warehouse_buffer", "raw_material_buffer"): [("WAREHOUSE", "D1")],
            ("raw_material_buffer", "fin_folding"): [("D1", "D2")],
            ("rib_welding", "welded_ribs_buffer"): [("D2", "D3")],
            ("welded_ribs_buffer", "assembly"): [("D3", "D4")],
            ("assembly", "tank_welding_pool"): [("D4", "D5")],
            ("tank_welding_pool", "shot_blasting"): [("D5", "D6")],
            ("rust_check", "testing_waiting_buffer"): [("D6", "D7")],
            ("testing_waiting_buffer", "testing"): [("D7", "D8")],
            ("weld_defect_check", "washing_mc"): [("D8", "D9")],
            ("chemical_treatment_2", "painted_tanks_storage"): [("D9", "D10")],
        }
        if (from_node, to_node) == ("rib_welding", "assembly"):
            if self.config.bypass_d3_use_sum_a4:
                return [("D2", "D3"), ("D3", "D4")]
            return []
        return mapping.get((from_node, to_node), [])

    def transfer(self, tank_id: int, from_node: str, to_node: str) -> Generator[simpy.Event, None, float]:
        """Execute transfer delay (generic or crane-constrained) and return total transfer min."""
        area_pairs = self.get_area_pairs_for_transition(from_node, to_node)
        total_time = 0.0
        for pair in area_pairs:
            delay = self._link_delay(pair)
            if delay <= 0.0:
                continue
            if self.event_logger is not None:
                self.event_logger.log(
                    self.env.now,
                    "transport_start",
                    entity_id=tank_id,
                    from_node=from_node,
                    to_node=to_node,
                    duration=delay,
                    link=f"{pair[0]}->{pair[1]}",
                    crane=(pair in self.config.crane_required_links),
                )
            if pair in self.config.crane_required_links:
                if self.crane is None:
                    raise RuntimeError(f"Crane required for {pair} but OverheadCrane is not configured.")
                wait_t = yield self.env.process(self.crane.move_tank(tank_id, delay))
                total_time += wait_t + delay
            else:
                yield self.env.timeout(delay)
                total_time += delay
            if self.event_logger is not None:
                self.event_logger.log(
                    self.env.now,
                    "transport_end",
                    entity_id=tank_id,
                    from_node=from_node,
                    to_node=to_node,
                    link=f"{pair[0]}->{pair[1]}",
                )
        return total_time
