"""Run the 4-scenario continuous MILP FLP experiment matrix and benchmark outputs."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

# Allow direct execution via `python src/run_experiments.py` as well as `python -m src.run_experiments`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.data_loader import load_all_data
from src.milp_model import solve_flp_milp
from src.visualize import plot_layout

INTERNAL_BASELINE_TMHC_LE = 4342.0
PAPER_GA_BEST_LE = 3948.0
PAPER_GA_MEAN_LE = 4591.0

TABLE_A5_RATES_LE_PER_MIN: dict[tuple[str, str], float] = {
    ("D1", "D2"): 284.7,
    ("D2", "D3"): 129.6,
    ("D3", "D4"): 93.3,
    ("D4", "D5"): 107.8,
    ("D5", "D6"): 281.0,
    ("D6", "D7"): 150.2,
    ("D7", "D8"): 150.2,
    ("D8", "D9"): 284.7,
    ("D9", "D10"): 262.0,
}

SCENARIOS = [
    {"scenario": "S1_Fixed_0m", "allow_rotation": False, "clearance_m": 0.0, "cost_basis": "table_a6_a3"},
    {"scenario": "S2_Fixed_2m", "allow_rotation": False, "clearance_m": 2.0, "cost_basis": "table_a6_a3"},
    {"scenario": "S3_Rotated_0m", "allow_rotation": True, "clearance_m": 0.0, "cost_basis": "table_a6_a3"},
    {"scenario": "S4_Rotated_2m", "allow_rotation": True, "clearance_m": 2.0, "cost_basis": "table_a6_a3"},
    {"scenario": "S1_Fixed_0m_40m_per_min", "allow_rotation": False, "clearance_m": 0.0, "cost_basis": "40m_per_min"},
]


def build_40m_per_min_edges(edges_df: pd.DataFrame, speed_m_per_min: float = 40.0) -> pd.DataFrame:
    """Return a copy of edges_df using effective_weight = flow_units * area_rate / 40.0."""
    alt_df = edges_df.copy()
    alt_df["effective_weight_le_per_m"] = [
        float(row.flow_units) * TABLE_A5_RATES_LE_PER_MIN[(row.from_id, row.to_id)] / speed_m_per_min
        for row in alt_df.itertuples(index=False)
    ]
    return alt_df


def run_all(repo_root: Path = REPO_ROOT, time_limit_s: int = 180) -> pd.DataFrame:
    """Execute all MILP scenarios, export coordinates/plots, and build benchmark summary."""
    data_dir = repo_root / "data"
    coords_dir = repo_root / "outputs" / "coordinates"
    layouts_dir = repo_root / "outputs" / "layouts"
    coords_dir.mkdir(parents=True, exist_ok=True)
    layouts_dir.mkdir(parents=True, exist_ok=True)

    departments_df, base_edges_df, geometry = load_all_data(data_dir)
    edges_40m_df = build_40m_per_min_edges(base_edges_df)
    summary_rows = []

    for cfg in SCENARIOS:
        name = cfg["scenario"]
        edges_df = edges_40m_df if cfg["cost_basis"] == "40m_per_min" else base_edges_df
        print(
            f"\n=== Running {name} (rotation={cfg['allow_rotation']}, "
            f"clearance={cfg['clearance_m']} m, cost_basis={cfg['cost_basis']}) ==="
        )
        result = solve_flp_milp(
            departments_df=departments_df,
            edges_df=edges_df,
            geometry=geometry,
            allow_rotation=cfg["allow_rotation"],
            clearance_m=cfg["clearance_m"],
            time_limit_s=time_limit_s,
        )

        coord_path = coords_dir / f"{name}.csv"
        result["coordinates_df"].to_csv(coord_path, index=False)

        layout_path = layouts_dir / f"{name}.png"
        plot_layout(
            scenario=name,
            coordinates_df=result["coordinates_df"],
            links_df=result["links_df"],
            geometry=geometry,
            optimal_tmhc_le=result["optimal_tmhc_le"],
            solve_time_s=result["solve_time_s"],
            output_path=layout_path,
        )

        tmhc = result["optimal_tmhc_le"]
        pct_vs_baseline = ((tmhc - INTERNAL_BASELINE_TMHC_LE) / INTERNAL_BASELINE_TMHC_LE) * 100.0

        summary_rows.append(
            {
                "scenario": name,
                "status": result["status"],
                "optimal_tmhc_le": round(tmhc, 4),
                "solve_time_s": round(result["solve_time_s"], 4),
                "pct_vs_internal_baseline": round(pct_vs_baseline, 2),
                "paper_ga_best": PAPER_GA_BEST_LE,
                "paper_ga_mean": PAPER_GA_MEAN_LE,
            }
        )

    summary_df = pd.DataFrame(summary_rows)
    summary_path = repo_root / "outputs" / "benchmark_summary.csv"
    summary_df.to_csv(summary_path, index=False)
    print(f"\nSaved benchmark summary to {summary_path}")
    print(summary_df.to_string(index=False))
    return summary_df


if __name__ == "__main__":
    run_all()
