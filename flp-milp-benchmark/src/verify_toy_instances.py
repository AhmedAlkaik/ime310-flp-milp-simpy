"""Verify the existing MILP formulation on 4 small known-answer toy instances."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt
import pandas as pd

# Allow running from either repository root or flp-milp-benchmark/
BENCHMARK_ROOT = Path(__file__).resolve().parents[1]
if str(BENCHMARK_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCHMARK_ROOT))

from src.milp_model import solve_flp_milp  # noqa: E402


def _make_departments(specs: list[tuple[str, int, float, float]]) -> pd.DataFrame:
    """Build a departments DataFrame matching solve_flp_milp's expected schema."""
    return pd.DataFrame(
        [
            {
                "id": dept_id,
                "app_id": app_id,
                "name": dept_id,
                "width_m": float(w),
                "height_m": float(h),
            }
            for dept_id, app_id, w, h in specs
        ]
    )


def _make_edges(specs: list[tuple[str, str, float]]) -> pd.DataFrame:
    """Build an edges DataFrame matching solve_flp_milp's expected schema."""
    return pd.DataFrame(
        [
            {
                "from_id": u,
                "to_id": v,
                "effective_weight_le_per_m": float(w),
            }
            for u, v, w in specs
        ]
    )


def _make_geometry(
    width_m: float,
    height_m: float,
    v_aisle_x: float = 0.0,
    v_aisle_w: float = 0.0,
    h_aisle_y: float = 0.0,
    h_aisle_h: float = 0.0,
) -> dict:
    """Build a geometry dict matching solve_flp_milp's expected schema."""
    return {
        "factory": {"width_m": float(width_m), "height_m": float(height_m)},
        "vertical_aisle": {"x": float(v_aisle_x), "width": float(v_aisle_w)},
        "horizontal_aisle": {"y": float(h_aisle_y), "height": float(h_aisle_h)},
    }


def _plot_layout(
    ax: plt.Axes,
    title: str,
    geometry: dict,
    coords_df: pd.DataFrame,
    edges_df: pd.DataFrame,
) -> None:
    """Render a single solved toy layout onto a matplotlib Axes."""
    W = geometry["factory"]["width_m"]
    H = geometry["factory"]["height_m"]
    vx = geometry["vertical_aisle"]["x"]
    vw = geometry["vertical_aisle"]["width"]

    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=10, fontweight="bold", pad=8)
    ax.set_xlabel("X (m)", fontsize=8)
    ax.set_ylabel("Y (m)", fontsize=8)
    ax.tick_params(labelsize=8)

    # Factory boundary
    ax.add_patch(
        patches.Rectangle(
            (0, 0), W, H, linewidth=1.5, edgecolor="#222222", facecolor="#f9f9f9"
        )
    )

    # Vertical aisle if present
    if vw > 0:
        ax.add_patch(
            patches.Rectangle(
                (vx, 0),
                vw,
                H,
                linewidth=1.0,
                edgecolor="#b22222",
                facecolor="#ffcccc",
                alpha=0.55,
                hatch="//",
                label="Restricted Aisle",
            )
        )

    # Departments
    cmap = plt.get_cmap("tab10")
    pos_map: dict[str, tuple[float, float]] = {}
    for idx, row in coords_df.iterrows():
        x0 = row["x"] - 0.5 * row["w_eff"]
        y0 = row["y"] - 0.5 * row["h_eff"]
        color = cmap(idx % 10)
        ax.add_patch(
            patches.Rectangle(
                (x0, y0),
                row["w_eff"],
                row["h_eff"],
                linewidth=1.2,
                edgecolor="#1f2937",
                facecolor=color,
                alpha=0.75,
            )
        )
        rot_tag = " (R)" if row["rotated"] else ""
        ax.text(
            row["x"],
            row["y"],
            f"{row['id']}{rot_tag}",
            ha="center",
            va="center",
            fontsize=8,
            fontweight="bold",
            color="#111111",
        )
        pos_map[row["id"]] = (row["x"], row["y"])

    # Flow links
    for row in edges_df.itertuples(index=False):
        x1, y1 = pos_map[row.from_id]
        x2, y2 = pos_map[row.to_id]
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(arrowstyle="->", color="#111111", lw=1.2, alpha=0.7),
        )


def main() -> None:
    """Run all 4 toy verification instances, assert Z*, and save outputs."""
    cases = [
        {
            "case_id": "V1",
            "description": "N=2 basic (50x50, no aisle)",
            "allow_rotation": False,
            "analytical_z": 100.0,
            "geometry": _make_geometry(50, 50),
            "departments": _make_departments([("D1", 1, 10, 10), ("D2", 2, 10, 10)]),
            "edges": _make_edges([("D1", "D2", 10)]),
            "plot_slot": (0, 0),
        },
        {
            "case_id": "V2",
            "description": "N=3 chain (100x100, no aisle)",
            "allow_rotation": False,
            "analytical_z": 200.0,
            "geometry": _make_geometry(100, 100),
            "departments": _make_departments(
                [("D1", 1, 10, 30), ("D2", 2, 10, 30), ("D3", 3, 10, 30)]
            ),
            "edges": _make_edges([("D1", "D2", 10), ("D2", "D3", 10)]),
            "plot_slot": (0, 1),
        },
        {
            "case_id": "V3_fixed",
            "description": "N=2 rotation Fixed (100x100, no aisle)",
            "allow_rotation": False,
            "analytical_z": 250.0,
            "geometry": _make_geometry(100, 100),
            "departments": _make_departments([("D1", 1, 10, 40), ("D2", 2, 40, 10)]),
            "edges": _make_edges([("D1", "D2", 10)]),
            "plot_slot": None,
        },
        {
            "case_id": "V3_rotated",
            "description": "N=2 rotation Rotated (100x100, no aisle)",
            "allow_rotation": True,
            "analytical_z": 100.0,
            "geometry": _make_geometry(100, 100),
            "departments": _make_departments([("D1", 1, 10, 40), ("D2", 2, 40, 10)]),
            "edges": _make_edges([("D1", "D2", 10)]),
            "plot_slot": (1, 0),
        },
        {
            "case_id": "V4",
            "description": "N=4 aisle (40x22, vertical aisle x in [15,25])",
            "allow_rotation": False,
            "analytical_z": 400.0,
            "geometry": _make_geometry(40, 22, v_aisle_x=15.0, v_aisle_w=10.0),
            "departments": _make_departments(
                [
                    ("D1", 1, 10, 10),
                    ("D2", 2, 10, 10),
                    ("D3", 3, 10, 10),
                    ("D4", 4, 10, 10),
                ]
            ),
            "edges": _make_edges(
                [("D1", "D2", 10), ("D2", "D3", 10), ("D3", "D4", 10)]
            ),
            "plot_slot": (1, 1),
        },
    ]

    summary_rows = []
    fig, axes = plt.subplots(2, 2, figsize=(11, 9))

    for case in cases:
        res = solve_flp_milp(
            departments_df=case["departments"],
            edges_df=case["edges"],
            geometry=case["geometry"],
            allow_rotation=case["allow_rotation"],
            clearance_m=0.0,
            time_limit_s=60,
        )
        milp_z = float(res["optimal_tmhc_le"])
        analytical_z = float(case["analytical_z"])
        abs_err = abs(milp_z - analytical_z)

        assert abs_err <= 1e-4, (
            f"{case['case_id']} failed: milp_z={milp_z}, analytical_z={analytical_z}, "
            f"abs_err={abs_err}"
        )

        summary_rows.append(
            {
                "case_id": case["case_id"],
                "description": case["description"],
                "allow_rotation": case["allow_rotation"],
                "status": res["status"],
                "analytical_z": analytical_z,
                "milp_z": milp_z,
                "abs_error": abs_err,
                "solve_time_s": round(res["solve_time_s"], 4),
            }
        )

        if case["plot_slot"] is not None:
            r, c = case["plot_slot"]
            title = f"{case['case_id']}: {case['description']}\nZ* = {milp_z:.1f} (Analytical {analytical_z:.1f})"
            if case["case_id"] == "V3_rotated":
                title = (
                    "V3: N=2 rotation (100x100, Rotated shown)\n"
                    f"Rotated Z* = {milp_z:.1f} | Fixed Z* = 250.0"
                )
            _plot_layout(
                axes[r, c],
                title=title,
                geometry=case["geometry"],
                coords_df=res["coordinates_df"],
                edges_df=case["edges"],
            )

    summary_df = pd.DataFrame(summary_rows)
    out_csv = BENCHMARK_ROOT / "outputs" / "verification_toy_summary.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(out_csv, index=False)

    out_png = BENCHMARK_ROOT / "outputs" / "layouts" / "toy_verification_suite.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.suptitle("MILP Toy Verification Suite (V1–V4)", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_png, dpi=180)
    plt.close(fig)

    print("\n=== Toy Verification Summary ===")
    print(summary_df.to_string(index=False))
    print(f"\nSaved summary CSV: {out_csv}")
    print(f"Saved layout figure: {out_png}")


if __name__ == "__main__":
    main()
