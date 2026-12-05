"""Data loading and validation utilities for the 10-department FLP benchmark."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_departments(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """Load the 10 production departments table."""
    path = Path(data_dir) / "departments.csv"
    df = pd.read_csv(path)
    required = {"id", "app_id", "name", "width_m", "height_m", "source"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"departments.csv missing columns: {sorted(missing)}")
    return df


def load_edges(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """Load and merge sequential flows and calibrated unit-distance costs."""
    data_path = Path(data_dir)
    flows_df = pd.read_csv(data_path / "flows.csv")
    costs_df = pd.read_csv(data_path / "costs.csv")

    edges_df = flows_df.merge(
        costs_df,
        on=["from_id", "to_id"],
        how="inner",
        validate="one_to_one",
    )
    if len(edges_df) != len(flows_df) or len(edges_df) != len(costs_df):
        raise ValueError("Mismatch between flows.csv and costs.csv link keys.")

    reconstructed = (
        edges_df["flow_units"]
        * edges_df["cost_per_unit_flow_per_m"]
        * edges_df["baseline_distance_m"]
    )
    max_err = (reconstructed - edges_df["baseline_tmhc_le"]).abs().max()
    if max_err > 1e-6:
        raise ValueError(
            f"Cost calibration check failed: max baseline TMHC residual = {max_err:.3e}"
        )
    return edges_df


def load_geometry(data_dir: Path | str = DEFAULT_DATA_DIR) -> dict[str, Any]:
    """Load factory perimeter and T-aisle coordinates from aisles.json."""
    path = Path(data_dir) / "aisles.json"
    with path.open("r", encoding="utf-8") as fh:
        geometry = json.load(fh)
    for key in ("factory", "vertical_aisle", "horizontal_aisle"):
        if key not in geometry:
            raise ValueError(f"aisles.json missing required key: {key}")
    return geometry


def load_all_data(
    data_dir: Path | str = DEFAULT_DATA_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Return (departments_df, edges_df, geometry) for MILP modeling."""
    return (
        load_departments(data_dir),
        load_edges(data_dir),
        load_geometry(data_dir),
    )
