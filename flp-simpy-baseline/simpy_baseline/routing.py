"""Production routing graph construction and pre-simulation validation."""

from __future__ import annotations

from dataclasses import dataclass

from .config import SimulationConfig
from .data_loader import BaselineDataPack


class RoutingValidationError(ValueError):
    """Raised when the active routing graph is disconnected or activates unmapped nodes."""


@dataclass(frozen=True)
class ActiveEdge:
    from_node: str
    to_node: str
    condition: str
    evidence_status: str


class RoutingGraph:
    """Builds and validates the tank manufacturing route from Figure 5 and Figure 8/9."""

    SOURCE_NODE = "raw_material_input"
    TERMINAL_NODE = "painted_tanks_storage"

    def __init__(self, data_pack: BaselineDataPack, config: SimulationConfig) -> None:
        self.data_pack = data_pack
        self.config = config
        self.all_nodes = {
            row["node_id"]: dict(row) for _, row in data_pack.routing_nodes.iterrows()
        }
        self.active_edges = self._select_active_edges()
        self.active_sequence = self._build_nominal_sequence()
        self.validate()

    def _select_active_edges(self) -> list[ActiveEdge]:
        """Filter routing_edges.csv based on explicit configuration flags."""
        edges: list[ActiveEdge] = []
        for _, row in self.data_pack.routing_edges.iterrows():
            fn = str(row["from_node"])
            tn = str(row["to_node"])
            cond = str(row["condition"])
            ev = str(row["evidence_status"])

            # Optional Welded Ribs (D3) staging
            if cond == "OPTIONAL_STAGING":
                if self.config.enable_welded_ribs_staging:
                    edges.append(ActiveEdge(fn, tn, cond, ev))
                continue
            if fn == "rib_welding" and tn == "assembly" and self.config.enable_welded_ribs_staging:
                continue

            # Rust rework branches
            if cond in ("RUST_PRESENT", "LARGE_RUST", "SMALL_RUST", "AFTER_SANDING"):
                if self.config.rust_present_probability > 0.0:
                    edges.append(ActiveEdge(fn, tn, cond, ev))
                continue

            # Welding defect rework branches
            if cond in ("DEFECT_PRESENT", "AFTER_REPAIR"):
                if self.config.welding_defect_probability > 0.0:
                    edges.append(ActiveEdge(fn, tn, cond, ev))
                continue

            edges.append(ActiveEdge(fn, tn, cond, ev))

        # Allow configurable painting sequence override if customized
        non_painting_edges = [
            e
            for e in edges
            if not (
                e.from_node in self.config.painting_sequence
                or (e.from_node == "weld_defect_check" and e.condition == "NO_DEFECT")
            )
        ]
        # Rebuild weld_defect_check -> painting_sequence -> painted_tanks_storage
        painting_edges: list[ActiveEdge] = []
        seq = self.config.painting_sequence
        if seq:
            painting_edges.append(
                ActiveEdge("weld_defect_check", seq[0], "NO_DEFECT", "NOMINAL_ASSUMPTION")
            )
            for i in range(len(seq) - 1):
                painting_edges.append(
                    ActiveEdge(seq[i], seq[i + 1], "ALWAYS", "PAINTING_LINE_SEQUENCE_ASSUMPTION")
                )
            painting_edges.append(
                ActiveEdge(seq[-1], self.TERMINAL_NODE, "ALWAYS", "PAINTING_LINE_SEQUENCE_ASSUMPTION")
            )

        return non_painting_edges + painting_edges

    def _build_nominal_sequence(self) -> list[str]:
        """Traverse the deterministic nominal path from source to painted_tanks_storage."""
        outgoing: dict[str, list[str]] = {}
        for e in self.active_edges:
            outgoing.setdefault(e.from_node, []).append(e.to_node)

        sequence = [self.SOURCE_NODE]
        curr = self.SOURCE_NODE
        visited = {curr}
        while curr != self.TERMINAL_NODE:
            nexts = outgoing.get(curr, [])
            if len(nexts) != 1:
                raise RoutingValidationError(
                    f"Nominal deterministic path requires 1 active outgoing edge from '{curr}', found {nexts}."
                )
            nxt = nexts[0]
            if nxt in visited:
                raise RoutingValidationError(f"Cycle detected in nominal route at '{nxt}'.")
            sequence.append(nxt)
            visited.add(nxt)
            curr = nxt
        return sequence

    def validate(self) -> None:
        """Verify graph connectivity, terminal boundary, and no unmapped stations."""
        active_nodes = set(self.active_sequence)
        in_deg: dict[str, int] = {n: 0 for n in active_nodes}
        out_deg: dict[str, int] = {n: 0 for n in active_nodes}
        for e in self.active_edges:
            if e.from_node in active_nodes and e.to_node in active_nodes:
                out_deg[e.from_node] += 1
                in_deg[e.to_node] += 1

        for node in active_nodes:
            if node != self.SOURCE_NODE and in_deg[node] < 1:
                raise RoutingValidationError(f"Active node '{node}' has no incoming edge.")
            if node != self.TERMINAL_NODE and out_deg[node] < 1:
                raise RoutingValidationError(f"Active node '{node}' has no outgoing edge.")

        if self.active_sequence[0] != self.SOURCE_NODE or self.active_sequence[-1] != self.TERMINAL_NODE:
            raise RoutingValidationError("Nominal route must start at raw_material_input and end at painted_tanks_storage.")

        if not self.config.include_spot_welding and "spot_welding" in active_nodes:
            raise RoutingValidationError("Unmapped station 'spot_welding' must not be active in nominal route.")

        if self.config.rust_present_probability == 0.0 and "manual_sanding" in active_nodes:
            raise RoutingValidationError("'manual_sanding' must remain inactive when rust_present_probability == 0.")

        if self.config.welding_defect_probability == 0.0 and "re_welding_fix" in active_nodes:
            raise RoutingValidationError("'re_welding_fix' must remain inactive when welding_defect_probability == 0.")

        if not self.config.enable_welded_ribs_staging and "welded_ribs_buffer" in active_nodes:
            raise RoutingValidationError("'welded_ribs_buffer' must remain inactive when staging is disabled.")

        # Verify every active station has a valid positive service time
        station_ids = set(self.data_pack.stations["station_id"])
        for node in active_nodes:
            if node in station_ids:
                row = self.data_pack.stations[self.data_pack.stations["station_id"] == node].iloc[0]
                if self.config.service_time_mode == "fully_derived":
                    svc = row["derived_service_time_from_figures_min"]
                else:
                    svc = row["runtime_time_provisional_min"]
                if svc is None or float(svc) <= 0:
                    raise RoutingValidationError(f"Active station '{node}' lacks a positive service time.")
