"""Generate presentation-ready PNG charts for the IME310 Final Defense evidence package."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
OUT_DIR = BASE_DIR / "outputs"
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#1B2A4A"
TEAL = "#0D9488"
AMBER = "#D97706"
RED = "#DC2626"
GRAY = "#64748B"


def plot_station_capacities() -> None:
    df = pd.read_csv(OUT_DIR / "station_capacity_analysis.csv")
    df = df[~df["station_id"].isin(["welding_1", "welding_2", "welding_3"])].copy()
    df = df.sort_values("nominal_capacity_per_month", ascending=True)

    colors = [RED if v < 450 else (AMBER if v < 530 else TEAL) for v in df["nominal_capacity_per_month"]]
    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=180)
    ax.barh(df["station_id"], df["nominal_capacity_per_month"], color=colors, edgecolor="none")
    ax.axvline(530, color=NAVY, linestyle="--", linewidth=1.6, label="Charter Demand (530/mo)")
    ax.axvline(418.4, color=RED, linestyle=":", linewidth=1.4, label="Baseline Ceiling (418.4/mo)")
    for i, (_, r) in enumerate(df.iterrows()):
        ax.text(r["nominal_capacity_per_month"] + 15, i, f"{r['nominal_capacity_per_month']:.1f}", va="center", fontsize=8, color=NAVY)
    ax.set_xlabel("Nominal Capacity (tanks / 364 h month)")
    ax.set_title("Baseline Station Nominal Capacity vs. Target Demand", fontweight="bold", color=NAVY)
    ax.set_xlim(0, max(df["nominal_capacity_per_month"].max() * 1.12, 600))
    ax.legend(loc="lower right", frameon=True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "01_station_capacity_comparison.png", dpi=180)
    plt.close(fig)


def plot_bottleneck_migration() -> None:
    data = json.loads((OUT_DIR / "bottleneck_migration_results.json").read_text(encoding="utf-8"))
    keep = ["baseline", "laser_paper_39_03", "seq_step_1_rib_welding", "seq_step_2_shot_blasting"]
    rows = [next(r for r in data if r["intervention"] == k) for k in keep]
    labels = [
        "Baseline\n(BN: Fin Folding)",
        "Laser Upgrade 39.03m\n(BN: Rib Welding)",
        "+ Rib Welding cap 2\n(BN: Shot Blasting)",
        "+ Shot Blasting cap 2\n(BN: Fin Folding / Pool)",
    ]
    vals = [r["throughput_364h"] for r in rows]

    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=180)
    bars = ax.bar(labels, vals, color=[RED, AMBER, TEAL, NAVY], width=0.58)
    ax.axhline(530, color=RED, linestyle="--", linewidth=1.6, label="Charter Demand (530/mo)")
    ax.axhline(534, color=GRAY, linestyle=":", linewidth=1.4, label="Paper Target (534/mo)")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 8, f"{v} tanks", ha="center", fontweight="bold", color=NAVY)
    ax.set_ylim(0, 610)
    ax.set_ylabel("Monthly Throughput (tanks / 364 h)")
    ax.set_title("Sequential Bottleneck Migration — Throughput Response", fontweight="bold", color=NAVY)
    ax.legend(loc="upper left", frameon=True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "02_bottleneck_migration_throughput.png", dpi=180)
    plt.close(fig)


def plot_optimized_layout() -> None:
    coords = pd.read_csv(REPO_ROOT / "flp-milp-benchmark" / "outputs" / "coordinates" / "S1_Fixed_0m.csv")
    aisles = json.loads((REPO_ROOT / "flp-milp-benchmark" / "data" / "aisles.json").read_text(encoding="utf-8"))

    fig, ax = plt.subplots(figsize=(10, 3.6), dpi=180)
    ax.add_patch(patches.Rectangle((0, 0), 570, 140, fill=True, facecolor="#FFFFFF", edgecolor=NAVY, linewidth=2))
    va = aisles["vertical_aisle"]
    ha = aisles["horizontal_aisle"]
    ax.add_patch(patches.Rectangle((va["y"], va["x"]), va["height"], va["width"], facecolor="#E2E8F0", edgecolor="none"))
    ax.add_patch(patches.Rectangle((ha["y"], ha["x"]), ha["height"], ha["width"], facecolor="#E2E8F0", edgecolor="none"))

    for _, d in coords.iterrows():
        x = d["y"] - d["h_eff"] / 2
        y = d["x"] - d["w_eff"] / 2
        ax.add_patch(patches.Rectangle((x, y), d["h_eff"], d["w_eff"], facecolor="#CCFBF1", edgecolor=TEAL, linewidth=1.6))
        ax.text(d["y"], d["x"], str(d["id"]), ha="center", va="center", fontweight="bold", fontsize=9, color=NAVY)

    ax.set_xlim(-10, 580)
    ax.set_ylim(-10, 150)
    ax.set_aspect("equal")
    ax.set_xlabel("Factory Length (m)")
    ax.set_ylabel("Factory Width (m)")
    ax.set_title("Optimized MILP Layout (S1_Fixed_0m) with Restricted T-Shaped Aisle", fontweight="bold", color=NAVY)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "03_optimized_layout_S1.png", dpi=180)
    plt.close(fig)


def main() -> None:
    plot_station_capacities()
    plot_bottleneck_migration()
    plot_optimized_layout()
    print(f"Generated presentation figures in {FIG_DIR}")


if __name__ == "__main__":
    main()
