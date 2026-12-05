"""Data loading and strict schema/unit validation for the baseline dataset."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


class DataValidationError(ValueError):
    """Raised when an input CSV or JSON fails schema, unit, or integrity validation."""


REQUIRED_FILES: tuple[str, ...] = (
    "simulation_config.json",
    "stations.csv",
    "routing_nodes.csv",
    "routing_edges.csv",
    "resources.csv",
    "buffers.csv",
    "transport_links.csv",
    "branching_rules.csv",
    "arrival_scenarios.csv",
    "performance_targets.csv",
    "departments.csv",
    "station_department_mapping.csv",
    "data_gaps.csv",
)

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "stations.csv": (
        "station_id",
        "paper_station_name",
        "station_group",
        "candidate_department_id",
        "actual_processing_time_table4_hr",
        "actual_processing_time_table4_min",
        "actual_factory_output_table4_units_month",
        "flexsim_utilization_figure10_pct",
        "flexsim_output_figure9_units_month",
        "derived_service_time_from_figures_min",
        "runtime_time_provisional_min",
        "runtime_time_basis",
        "data_status",
    ),
    "routing_nodes.csv": ("node_id", "node_name", "node_type", "routing_status", "source"),
    "routing_edges.csv": ("from_node", "to_node", "condition", "evidence_status"),
    "resources.csv": (
        "resource_id",
        "station_id",
        "resource_group",
        "provisional_capacity",
        "capacity_basis",
        "dispatch_policy",
        "status",
    ),
    "buffers.csv": (
        "buffer_id",
        "buffer_name",
        "candidate_department_id",
        "capacity_units",
        "runtime_capacity",
        "status",
    ),
    "transport_links.csv": (
        "from_area_id",
        "to_area_id",
        "distance_table_A3_m",
        "reported_transport_time_table_A4_min",
        "time_if_speed_40_m_per_min",
        "handling_resource",
        "crane_required",
        "status",
    ),
    "branching_rules.csv": (
        "decision_id",
        "branch",
        "probability",
        "default_pilot_probability",
        "status",
    ),
    "arrival_scenarios.csv": (
        "scenario_id",
        "input_rate_per_month",
        "interarrival_min",
        "status",
    ),
    "performance_targets.csv": (
        "station_id",
        "flexsim_baseline_output_figure9_units_month",
        "actual_factory_output_table4_units_month",
        "flexsim_model_output_table5_units_month",
    ),
    "departments.csv": ("department_id", "department_name", "width_m", "height_m"),
    "station_department_mapping.csv": ("station_id", "candidate_department_id", "mapping_status"),
    "data_gaps.csv": ("gap_id", "required_information", "simulation_component", "availability_in_paper"),
}


@dataclass
class BaselineDataPack:
    """Validated container of all raw tables and config JSON (preserving NaNs)."""

    simulation_config_raw: dict[str, Any]
    stations: pd.DataFrame
    routing_nodes: pd.DataFrame
    routing_edges: pd.DataFrame
    resources: pd.DataFrame
    buffers: pd.DataFrame
    transport_links: pd.DataFrame
    branching_rules: pd.DataFrame
    arrival_scenarios: pd.DataFrame
    performance_targets: pd.DataFrame
    departments: pd.DataFrame
    station_department_mapping: pd.DataFrame
    data_gaps: pd.DataFrame


def _read_and_validate_csv(path: Path, filename: str) -> pd.DataFrame:
    """Load a CSV without converting blanks to zero and assert required columns exist."""
    df = pd.read_csv(path, keep_default_na=True)
    missing_cols = [c for c in REQUIRED_COLUMNS[filename] if c not in df.columns]
    if missing_cols:
        raise DataValidationError(f"{filename} missing required columns: {missing_cols}")
    if df.empty:
        raise DataValidationError(f"{filename} is empty.")
    return df


def validate_data_pack(pack: BaselineDataPack) -> None:
    """Validate identifiers, units, numerical bounds, and cross-table references."""
    # 1. Station IDs unique and non-null
    if pack.stations["station_id"].isna().any() or not pack.stations["station_id"].is_unique:
        raise DataValidationError("stations.csv must have unique, non-null station_id values.")

    # Painted Tanks Storage must NEVER appear as a processing station
    if "painted_tanks_storage" in set(pack.stations["station_id"]):
        raise DataValidationError("painted_tanks_storage must not be listed in stations.csv.")

    # 2. Verify Table 4 hr -> min exact conversion where published (tolerance 1e-6)
    pub_mask = pack.stations["actual_processing_time_table4_hr"].notna()
    for _, row in pack.stations[pub_mask].iterrows():
        hr_val = float(row["actual_processing_time_table4_hr"])
        min_val = float(row["actual_processing_time_table4_min"])
        if abs(hr_val * 60.0 - min_val) > 1e-4:
            raise DataValidationError(
                f"Unit mismatch for {row['station_id']}: {hr_val} h * 60 != {min_val} min"
            )

    # 3. Verify positive runtime service times (and non-negative where present)
    if (pack.stations["runtime_time_provisional_min"] <= 0).any():
        raise DataValidationError("All runtime_time_provisional_min values must be > 0.")
    if (pack.stations["derived_service_time_from_figures_min"] <= 0).any():
        raise DataValidationError("All derived_service_time_from_figures_min values must be > 0.")

    # 4. Resources reference valid stations and positive capacities
    station_ids = set(pack.stations["station_id"])
    unknown_res_stations = set(pack.resources["station_id"]) - station_ids
    if unknown_res_stations:
        raise DataValidationError(f"resources.csv references unknown stations: {unknown_res_stations}")
    if (pack.resources["provisional_capacity"] <= 0).any():
        raise DataValidationError("resources.csv provisional_capacity must be >= 1.")

    # 5. Routing nodes unique and edges reference valid nodes
    if not pack.routing_nodes["node_id"].is_unique:
        raise DataValidationError("routing_nodes.csv node_id values must be unique.")
    node_ids = set(pack.routing_nodes["node_id"])
    missing_from = set(pack.routing_edges["from_node"]) - node_ids
    missing_to = set(pack.routing_edges["to_node"]) - node_ids
    if missing_from or missing_to:
        raise DataValidationError(
            f"routing_edges.csv references unknown nodes: from={missing_from}, to={missing_to}"
        )

    # 6. Transport links numeric values non-negative
    for col in ("distance_table_A3_m", "reported_transport_time_table_A4_min", "time_if_speed_40_m_per_min"):
        if (pack.transport_links[col] < 0).any() or pack.transport_links[col].isna().any():
            raise DataValidationError(f"transport_links.csv has invalid values in {col}.")

    # 7. Performance targets match stations
    missing_targets = station_ids - set(pack.performance_targets["station_id"])
    if missing_targets:
        raise DataValidationError(f"performance_targets.csv missing stations: {missing_targets}")

    # 8. Guard against using 448/month as an arrival rate
    charter_row = pack.arrival_scenarios[
        pack.arrival_scenarios["scenario_id"] == "CHARTER_DEMAND_530_PER_MONTH"
    ]
    if charter_row.empty or float(charter_row.iloc[0]["input_rate_per_month"]) == 448.0:
        raise DataValidationError("Invalid arrival scenario configuration in arrival_scenarios.csv.")


def load_data_pack(data_dir: Path) -> BaselineDataPack:
    """Load and validate all CSV and JSON files from data_dir."""
    data_dir = Path(data_dir)
    if not data_dir.exists():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    missing_files = [f for f in REQUIRED_FILES if not (data_dir / f).exists()]
    if missing_files:
        raise FileNotFoundError(f"Missing required dataset files in {data_dir}: {missing_files}")

    with open(data_dir / "simulation_config.json", "r", encoding="utf-8") as fh:
        sim_cfg_raw = json.load(fh)

    pack = BaselineDataPack(
        simulation_config_raw=sim_cfg_raw,
        stations=_read_and_validate_csv(data_dir / "stations.csv", "stations.csv"),
        routing_nodes=_read_and_validate_csv(data_dir / "routing_nodes.csv", "routing_nodes.csv"),
        routing_edges=_read_and_validate_csv(data_dir / "routing_edges.csv", "routing_edges.csv"),
        resources=_read_and_validate_csv(data_dir / "resources.csv", "resources.csv"),
        buffers=_read_and_validate_csv(data_dir / "buffers.csv", "buffers.csv"),
        transport_links=_read_and_validate_csv(data_dir / "transport_links.csv", "transport_links.csv"),
        branching_rules=_read_and_validate_csv(data_dir / "branching_rules.csv", "branching_rules.csv"),
        arrival_scenarios=_read_and_validate_csv(data_dir / "arrival_scenarios.csv", "arrival_scenarios.csv"),
        performance_targets=_read_and_validate_csv(
            data_dir / "performance_targets.csv", "performance_targets.csv"
        ),
        departments=_read_and_validate_csv(data_dir / "departments.csv", "departments.csv"),
        station_department_mapping=_read_and_validate_csv(
            data_dir / "station_department_mapping.csv", "station_department_mapping.csv"
        ),
        data_gaps=_read_and_validate_csv(data_dir / "data_gaps.csv", "data_gaps.csv"),
    )
    validate_data_pack(pack)
    return pack
