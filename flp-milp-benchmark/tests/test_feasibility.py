"""Automated geometric feasibility and objective verification tests."""

from __future__ import annotations

from itertools import combinations
from pathlib import Path
import sys

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.data_loader import load_all_data
from src.run_experiments import build_40m_per_min_edges

TOL = 1e-5
COORDS_DIR = REPO_ROOT / "outputs" / "coordinates"
SUMMARY_PATH = REPO_ROOT / "outputs" / "benchmark_summary.csv"

EXPECTED_SCENARIOS = {
    "S1_Fixed_0m": {"allow_rotation": False, "clearance_m": 0.0, "cost_basis": "table_a6_a3"},
    "S2_Fixed_2m": {"allow_rotation": False, "clearance_m": 2.0, "cost_basis": "table_a6_a3"},
    "S3_Rotated_0m": {"allow_rotation": True, "clearance_m": 0.0, "cost_basis": "table_a6_a3"},
    "S4_Rotated_2m": {"allow_rotation": True, "clearance_m": 2.0, "cost_basis": "table_a6_a3"},
    "S1_Fixed_0m_40m_per_min": {"allow_rotation": False, "clearance_m": 0.0, "cost_basis": "40m_per_min"},
}


def _rect_bounds(row: pd.Series) -> tuple[float, float, float, float]:
    """Return (xmin, xmax, ymin, ymax) for a placed department."""
    half_w = 0.5 * float(row["w_eff"])
    half_h = 0.5 * float(row["h_eff"])
    x = float(row["x"])
    y = float(row["y"])
    return x - half_w, x + half_w, y - half_h, y + half_h


@pytest.mark.parametrize("scenario_name,cfg", EXPECTED_SCENARIOS.items())
def test_scenario_geometric_feasibility_and_objective(
    scenario_name: str, cfg: dict[str, object]
) -> None:
    """Verify containment, non-overlap, T-aisle avoidance, dimensions, and TMHC."""
    coord_file = COORDS_DIR / f"{scenario_name}.csv"
    assert coord_file.exists(), f"Missing coordinate file: {coord_file}"
    assert SUMMARY_PATH.exists(), f"Missing benchmark summary: {SUMMARY_PATH}"

    departments_df, base_edges_df, geometry = load_all_data(REPO_ROOT / "data")
    edges_df = (
        build_40m_per_min_edges(base_edges_df)
        if cfg["cost_basis"] == "40m_per_min"
        else base_edges_df
    )
    coords_df = pd.read_csv(coord_file)
    summary_df = pd.read_csv(SUMMARY_PATH)

    assert len(coords_df) == len(departments_df) == 10
    assert set(coords_df["id"]) == set(departments_df["id"])

    W = float(geometry["factory"]["width_m"])
    H = float(geometry["factory"]["height_m"])
    aisles = [
        (
            "vertical_aisle",
            float(geometry["vertical_aisle"]["x"]),
            float(geometry["vertical_aisle"]["x"]) + float(geometry["vertical_aisle"]["width"]),
            float(geometry["vertical_aisle"]["y"]),
            float(geometry["vertical_aisle"]["y"]) + float(geometry["vertical_aisle"]["height"]),
        ),
        (
            "horizontal_aisle",
            float(geometry["horizontal_aisle"]["x"]),
            float(geometry["horizontal_aisle"]["x"]) + float(geometry["horizontal_aisle"]["width"]),
            float(geometry["horizontal_aisle"]["y"]),
            float(geometry["horizontal_aisle"]["y"]) + float(geometry["horizontal_aisle"]["height"]),
        ),
    ]

    dept_dims = departments_df.set_index("id")
    allow_rotation = bool(cfg["allow_rotation"])
    clearance_m = float(cfg["clearance_m"])

    # 1. Dimension, rotation flag, factory containment, and T-aisle avoidance
    for _, row in coords_df.iterrows():
        dept_id = row["id"]
        orig_w = float(dept_dims.loc[dept_id, "width_m"])
        orig_h = float(dept_dims.loc[dept_id, "height_m"])
        rot = int(row["rotated"])

        if not allow_rotation:
            assert rot == 0, f"{scenario_name} {dept_id} rotated when rotation disabled"
        assert rot in (0, 1)

        exp_w, exp_h = (orig_h, orig_w) if rot == 1 else (orig_w, orig_h)
        assert abs(float(row["w_eff"]) - exp_w) <= TOL
        assert abs(float(row["h_eff"]) - exp_h) <= TOL

        xmin, xmax, ymin, ymax = _rect_bounds(row)

        # Factory containment
        assert xmin >= -TOL, f"{scenario_name} {dept_id} xmin={xmin} < 0"
        assert xmax <= W + TOL, f"{scenario_name} {dept_id} xmax={xmax} > W={W}"
        assert ymin >= -TOL, f"{scenario_name} {dept_id} ymin={ymin} < 0"
        assert ymax <= H + TOL, f"{scenario_name} {dept_id} ymax={ymax} > H={H}"

        # Zero intersection with both T-aisle rectangles
        for aisle_name, axmin, axmax, aymin, aymax in aisles:
            x_overlap = min(xmax, axmax) - max(xmin, axmin)
            y_overlap = min(ymax, aymax) - max(ymin, aymin)
            intersects = (x_overlap > TOL) and (y_overlap > TOL)
            assert not intersects, (
                f"{scenario_name} {dept_id} intersects {aisle_name} "
                f"(x_overlap={x_overlap:.6f}, y_overlap={y_overlap:.6f})"
            )

    # 2. Zero pairwise department overlap respecting clearance_m
    coords_by_id = coords_df.set_index("id")
    for id_i, id_j in combinations(list(coords_df["id"]), 2):
        xi_min, xi_max, yi_min, yi_max = _rect_bounds(coords_by_id.loc[id_i])
        xj_min, xj_max, yj_min, yj_max = _rect_bounds(coords_by_id.loc[id_j])

        sep_left = (xi_max + clearance_m) <= xj_min + TOL
        sep_right = (xj_max + clearance_m) <= xi_min + TOL
        sep_below = (yi_max + clearance_m) <= yj_min + TOL
        sep_above = (yj_max + clearance_m) <= yi_min + TOL

        assert sep_left or sep_right or sep_below or sep_above, (
            f"{scenario_name} overlap/clearance violation between {id_i} and {id_j}"
        )

    # 3. Exact objective recalculation matching benchmark_summary.csv
    recalc_tmhc = 0.0
    for edge in edges_df.itertuples(index=False):
        p1 = coords_by_id.loc[edge.from_id]
        p2 = coords_by_id.loc[edge.to_id]
        manhattan_d = abs(float(p1["x"]) - float(p2["x"])) + abs(float(p1["y"]) - float(p2["y"]))
        recalc_tmhc += float(edge.effective_weight_le_per_m) * manhattan_d

    summary_row = summary_df.loc[summary_df["scenario"] == scenario_name]
    assert len(summary_row) == 1
    reported_tmhc = float(summary_row["optimal_tmhc_le"].iloc[0])
    assert abs(recalc_tmhc - reported_tmhc) <= 1e-3, (
        f"{scenario_name} recalculated TMHC={recalc_tmhc:.6f} != reported={reported_tmhc:.6f}"
    )
