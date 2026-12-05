"""2D facility layout visualization with T-aisles and TMHC-weighted flow arrows."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot_layout(
    scenario: str,
    coordinates_df: pd.DataFrame,
    links_df: pd.DataFrame,
    geometry: dict[str, Any],
    optimal_tmhc_le: float,
    solve_time_s: float,
    output_path: Path | str,
) -> Path:
    """Render and save a high-DPI 2D layout diagram with weighted flow arrows."""
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    W = float(geometry["factory"]["width_m"])
    H = float(geometry["factory"]["height_m"])
    v_aisle = geometry["vertical_aisle"]
    h_aisle = geometry["horizontal_aisle"]

    fig, ax = plt.subplots(figsize=(8.0, 14.0), dpi=300)

    # Factory perimeter background
    perimeter = mpatches.Rectangle(
        (0.0, 0.0),
        W,
        H,
        linewidth=2.0,
        edgecolor="#1f2937",
        facecolor="#f9fafb",
        zorder=1,
    )
    ax.add_patch(perimeter)

    # Red translucent T-aisles
    for aisle_rect, label in ((v_aisle, "T-Aisle (Restricted)"), (h_aisle, None)):
        patch = mpatches.Rectangle(
            (float(aisle_rect["x"]), float(aisle_rect["y"])),
            float(aisle_rect["width"]),
            float(aisle_rect["height"]),
            linewidth=1.0,
            edgecolor="#dc2626",
            facecolor="#ef4444",
            alpha=0.25,
            hatch="///",
            zorder=2,
            label=label,
        )
        ax.add_patch(patch)

    # Color-coded department blocks
    cmap_depts = plt.get_cmap("tab10")
    coord_lookup = coordinates_df.set_index("id")

    for idx, row in enumerate(coordinates_df.itertuples(index=False)):
        x0 = float(row.x) - 0.5 * float(row.w_eff)
        y0 = float(row.y) - 0.5 * float(row.h_eff)
        color = cmap_depts(idx % 10)

        dept_patch = mpatches.Rectangle(
            (x0, y0),
            float(row.w_eff),
            float(row.h_eff),
            linewidth=1.4,
            edgecolor="#111827",
            facecolor=color,
            alpha=0.72,
            zorder=3,
        )
        ax.add_patch(dept_patch)

        rot_tag = " [R]" if int(row.rotated) == 1 else ""
        short_name = str(row.name)
        if len(short_name) > 18:
            short_name = short_name[:17] + "…"
        label_txt = f"{row.id}{rot_tag}\n{short_name}\n({row.w_eff:.1f}×{row.h_eff:.1f}m)"
        ax.text(
            float(row.x),
            float(row.y),
            label_txt,
            ha="center",
            va="center",
            fontsize=6.5,
            fontweight="bold",
            color="#0f172a",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", alpha=0.78, edgecolor="none"),
            zorder=5,
        )

    # Directed flow arrows between centroids scaled by link TMHC contribution
    tmhc_vals = links_df["tmhc_le"].to_numpy(dtype=float)
    max_tmhc = max(float(np.max(tmhc_vals)), 1.0)
    min_tmhc = float(np.min(tmhc_vals))
    norm = mcolors.Normalize(vmin=min_tmhc, vmax=max_tmhc)
    arrow_cmap = plt.get_cmap("plasma")

    for link in links_df.itertuples(index=False):
        p1 = coord_lookup.loc[link.from_id]
        p2 = coord_lookup.loc[link.to_id]
        x1, y1 = float(p1["x"]), float(p1["y"])
        x2, y2 = float(p2["x"]), float(p2["y"])
        val = float(link.tmhc_le)
        lw = 1.0 + 3.5 * (val / max_tmhc)
        col = arrow_cmap(norm(val))

        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(
                arrowstyle="-|>,head_length=0.55,head_width=0.35",
                color=col,
                lw=lw,
                alpha=0.9,
                shrinkA=6,
                shrinkB=6,
            ),
            zorder=6,
        )

        # Annotate link TMHC near midpoint
        mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
        ax.text(
            mx,
            my,
            f"{val:.0f}",
            fontsize=6.0,
            color="#111827",
            ha="center",
            va="center",
            bbox=dict(boxstyle="round,pad=0.12", facecolor="#fef3c7", edgecolor=col, lw=0.7, alpha=0.9),
            zorder=7,
        )

    # Colorbar for link TMHC weights
    sm = plt.cm.ScalarMappable(cmap=arrow_cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.03, shrink=0.55)
    cbar.set_label("Link TMHC Contribution (L.E.)", fontsize=9)

    ax.set_xlim(-6.0, W + 6.0)
    ax.set_ylim(-10.0, H + 12.0)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("Factory Width X (m)", fontsize=10)
    ax.set_ylabel("Factory Length Y (m)", fontsize=10)
    ax.grid(True, linestyle=":", alpha=0.4, zorder=0)

    # Title box with Scenario, Optimal TMHC, and Solve Time
    title_text = (
        f"Scenario: {scenario}\n"
        f"Optimal TMHC: {optimal_tmhc_le:,.2f} L.E.  |  Solve Time: {solve_time_s:.3f} s"
    )
    ax.set_title(
        title_text,
        fontsize=11,
        fontweight="bold",
        pad=12,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#e0f2fe", edgecolor="#0284c7", lw=1.2),
    )

    aisle_legend = mpatches.Patch(
        facecolor="#ef4444", edgecolor="#dc2626", alpha=0.25, hatch="///", label="T-Aisle (Restricted)"
    )
    ax.legend(handles=[aisle_legend], loc="upper right", fontsize=8.5, framealpha=0.9)

    fig.tight_layout()
    fig.savefig(out_file, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out_file
