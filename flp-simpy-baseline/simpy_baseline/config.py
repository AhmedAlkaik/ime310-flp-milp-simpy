"""Configuration and transparent assumption tracking for the baseline SimPy model."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_PAINTING_SEQUENCE: tuple[str, ...] = (
    "washing_mc",
    "furnace",
    "first_powder_coating",
    "chemical_treatment_1",
    "second_powder_coating",
    "chemical_treatment_2",
)


@dataclass(frozen=True)
class AssumptionRecord:
    """Single documented modeling assumption or unresolved parameter choice."""

    assumption_id: str
    category: str
    parameter: str
    value: str
    evidence_status: str
    reason: str
    source_reference: str


@dataclass
class SimulationConfig:
    """Parameterized configuration for the deterministic transformer tank simulation.

    All durations are stored in operating minutes using a compressed operating-time clock.
    """

    data_dir: Path
    results_dir: Path
    visualization_dir: Path

    # Clock and horizon (defaults aligned with simulation_config.json)
    time_unit: str = "minute"
    clock_mode: str = "compressed_operating_time"
    warmup_minutes: float = 8400.0        # 10 days * 2 shifts * 7 h * 60 min = 140 h
    measurement_minutes: float = 21840.0  # 26 days * 2 shifts * 7 h * 60 min = 364 h

    # Experiment choices
    arrival_scenario: str = "unlimited_supply"  # "unlimited_supply" | "charter_530_per_month"
    charter_monthly_demand: float = 530.0
    charter_interarrival_minutes: float = 41.2075  # 364 * 60 / 530

    # Processing time toggle
    service_time_mode: str = "provisional_hybrid"  # "provisional_hybrid" | "fully_derived"

    # Routing / branch toggles (nominal pilot keeps rework and optional staging disabled)
    enable_welded_ribs_staging: bool = False
    rust_present_probability: float = 0.0
    welding_defect_probability: float = 0.0
    include_spot_welding: bool = False
    painting_sequence: list[str] = field(default_factory=lambda: list(DEFAULT_PAINTING_SEQUENCE))

    # Parallel welding pool configuration
    welding_dispatch_policy: str = "FCFS_NEXT_FREE"
    welding_tie_break: str = "ID_ORDER"  # "ID_ORDER" | "FASTEST_FIRST"

    # Transport & crane configuration
    transport_mode: str = "TABLE_A4"  # "NONE" | "TABLE_A4" | "SPEED_40" | "MANHATTAN_PARAMETERIZED"
    bypass_d3_use_sum_a4: bool = True
    milp_coordinates_csv: Path | str | None = None
    handling_speed_m_per_min: float = 40.0
    crane_required_links: list[tuple[str, str]] = field(default_factory=list)
    crane_capacity: int = 1

    # Buffer capacities (None = unbounded provisional)
    default_buffer_capacity: int | None = None

    # Logging
    verbose_warnings: bool = True

    # Optional final-defense hooks (None by default; zero impact on baseline behavior)
    event_logger: Any | None = None
    station_overrides: dict[str, dict[str, Any]] | None = None

    @property
    def total_minutes(self) -> float:
        """Total simulation horizon in operating minutes."""
        return self.warmup_minutes + self.measurement_minutes

    @classmethod
    def from_json_config(
        cls,
        raw_json: dict[str, Any],
        data_dir: Path,
        results_dir: Path,
        visualization_dir: Path,
        **overrides: Any,
    ) -> "SimulationConfig":
        """Build SimulationConfig from simulation_config.json with optional overrides."""
        warmup_min = float(raw_json["warmup"]["warmup_minutes"])
        meas_min = float(raw_json["run_horizon"]["measurement_minutes"])
        demand_cfg = raw_json["arrival_scenarios"]["demand_driven_charter_scenario"]
        nominal_branches = raw_json["nominal_pilot_branch_defaults"]

        kwargs: dict[str, Any] = {
            "data_dir": data_dir,
            "results_dir": results_dir,
            "visualization_dir": visualization_dir,
            "time_unit": str(raw_json.get("time_unit", "minute")),
            "clock_mode": str(raw_json.get("clock_mode", "compressed_operating_time")),
            "warmup_minutes": warmup_min,
            "measurement_minutes": meas_min,
            "charter_monthly_demand": float(demand_cfg["monthly_input_demand"]),
            "charter_interarrival_minutes": float(demand_cfg["interarrival_minutes"]),
            "rust_present_probability": float(nominal_branches["rust_present_probability"]),
            "welding_defect_probability": float(nominal_branches["welding_defect_probability"]),
        }
        kwargs.update(overrides)
        return cls(**kwargs)

    def build_assumption_log(self) -> list[AssumptionRecord]:
        """Return explicit, structured log of all modeling assumptions active in this run."""
        return [
            AssumptionRecord(
                assumption_id="A01",
                category="Clock & Schedule",
                parameter="clock_mode",
                value=self.clock_mode,
                evidence_status="ASSUMED",
                reason=(
                    "Exact shift start/end times and breaks are unpublished; compressed operating-time "
                    "clock models active production hours (2 shifts/day x 7 h x 26 days = 364 h/month)."
                ),
                source_reference="Paper Table 3; simulation_config.json; Gap G11",
            ),
            AssumptionRecord(
                assumption_id="A02",
                category="Run Horizon",
                parameter="warmup_and_measurement_minutes",
                value=f"warmup={self.warmup_minutes} min (140 h), measurement={self.measurement_minutes} min (364 h)",
                evidence_status="ASSUMED",
                reason=(
                    "Paper Table 3 states 10-day warm-up and 1-month run length without clarifying whether "
                    "warm-up is inside or additional to 1 month. Follows Project Charter interpretation."
                ),
                source_reference="Paper Table 3; Project Charter; Gap G12",
            ),
            AssumptionRecord(
                assumption_id="A03",
                category="Processing Times",
                parameter="service_time_mode",
                value=self.service_time_mode,
                evidence_status="PUBLISHED + DERIVED",
                reason=(
                    "provisional_hybrid uses Table 4 published times for 4 stations (Fin Folding, Rib Welding, "
                    "Shot Blasting, Spot Welding) and Figure 9/10 derived estimates for the remaining 11 stations."
                ),
                source_reference="Paper Table 4, Figs. 9-10; stations.csv; Gap G02/G17",
            ),
            AssumptionRecord(
                assumption_id="A04",
                category="Resource Capacity",
                parameter="station_capacity",
                value="1 server per named station",
                evidence_status="ASSUMED",
                reason="Per-station machine counts are not published; capacity=1 is a provisional pilot default.",
                source_reference="resources.csv; Gap G03",
            ),
            AssumptionRecord(
                assumption_id="A05",
                category="Parallel Welding Pool",
                parameter="welding_dispatch_policy",
                value=f"{self.welding_dispatch_policy} (tie_break={self.welding_tie_break})",
                evidence_status="ASSUMED",
                reason=(
                    "Welding 1/2/3 are grouped as a 3-server parallel pool per Project Charter "
                    "(118+117+214=449), preserving individual service times; exact dispatch rule is unconfirmed."
                ),
                source_reference="Figure 9; Project Charter; resources.csv; Gap G04",
            ),
            AssumptionRecord(
                assumption_id="A06",
                category="Routing / Unmapped Station",
                parameter="include_spot_welding",
                value=str(self.include_spot_welding),
                evidence_status="ASSUMED",
                reason=(
                    "Spot Welding appears in Figure 9 and Table 4 (182 h/month) but is absent from Figure 5's "
                    "tank-stream flowchart. Excluded from nominal tank route until verified."
                ),
                source_reference="Figure 5, Figure 9, Table 4; Gap G15",
            ),
            AssumptionRecord(
                assumption_id="A07",
                category="Rework Branches",
                parameter="rust_and_defect_probabilities",
                value=f"rust={self.rust_present_probability}, defect={self.welding_defect_probability}",
                evidence_status="ASSUMED",
                reason=(
                    "Rust probabilities, defect probabilities, manual sanding time, and re-welding repair time "
                    "are not published. Nominal pilot disables rework rather than inventing rates."
                ),
                source_reference="Figure 5; branching_rules.csv; Gaps G08-G10",
            ),
            AssumptionRecord(
                assumption_id="A08",
                category="Painting Sequence",
                parameter="painting_sequence",
                value=" -> ".join(self.painting_sequence),
                evidence_status="DERIVED",
                reason=(
                    "Internal 6-step painting order inferred from Figure 8/9 labels; paper does not tabulate "
                    "the internal painting sub-route explicitly."
                ),
                source_reference="Figures 8-9; routing_edges.csv; Gap G14",
            ),
            AssumptionRecord(
                assumption_id="A09",
                category="Optional Staging",
                parameter="enable_welded_ribs_staging",
                value=str(self.enable_welded_ribs_staging),
                evidence_status="ASSUMED",
                reason=(
                    "Welded Ribs (D3) appears in layout tables, but Figure 5 shows direct Rib Welding -> Assembly "
                    "flow without a mandatory buffer dwell."
                ),
                source_reference="Figure 5; Table A1; routing_edges.csv",
            ),
            AssumptionRecord(
                assumption_id="A10",
                category="Buffer Capacities",
                parameter="buffer_capacity",
                value="UNBOUNDED_PROVISIONAL",
                evidence_status="ASSUMED",
                reason="Buffer capacities and blocking rules are not published; unbounded queues prevent artificial blocking.",
                source_reference="buffers.csv; Gap G07",
            ),
            AssumptionRecord(
                assumption_id="A11",
                category="Material Handling & Crane",
                parameter="transport_and_crane",
                value=f"mode={self.transport_mode}, crane_links={len(self.crane_required_links)}",
                evidence_status="ASSUMED",
                reason=(
                    "Table A4 times conflict with distance/40 m/min; crane speed, load/unload times, and exact "
                    "crane-required edges are unpublished. Generic Table A4 delays used; crane links left unassigned."
                ),
                source_reference="Appendix A3-A4; transport_links.csv; Gaps G05-G06",
            ),
            AssumptionRecord(
                assumption_id="A12",
                category="Raw Material Release",
                parameter="arrival_scenario",
                value=self.arrival_scenario,
                evidence_status="ASSUMED",
                reason=(
                    "Raw material interarrival policy is unpublished. Tested with pull-based unlimited supply "
                    "(Scenario A) and 530/month charter demand approximation (Scenario B, rho=1.267 unstable)."
                ),
                source_reference="arrival_scenarios.csv; simulation_config.json; Gap G13",
            ),
            AssumptionRecord(
                assumption_id="A13",
                category="Entity Abstraction",
                parameter="one_tank_one_entity",
                value="1 entity = 1 finished tank across all active stations",
                evidence_status="ASSUMED",
                reason=(
                    "Appendix A2 reports differing inter-departmental flow quantities (including 4-unit links), "
                    "but BOM multiplicity, kitting synchronization, and per-part vs per-tank times are unconfirmed."
                ),
                source_reference="Paper Appendix A2; ROUTING_LIMITATIONS.md",
            ),
        ]
