"""Generate presentation-ready PNG and SVG figures for the Laser Investment Analysis."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "outputs"
FIG_DIR = BASE_DIR / "figures"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 150,
    }
)


def _save(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / f"{stem}.svg", bbox_inches="tight")
    plt.close(fig)


def fig1_station_capacity(cap_df: pd.DataFrame) -> None:
    df = cap_df[cap_df["resource_type"] != "parallel_pool_member"].copy()
    # Focus on stations with capacity <= 1000 so differences at the bottleneck are readable
    df = df.sort_values("nominal_cap_before").head(7)
    labels = df["station_id"].str.replace("_", " ").str.title()
    x = np.arange(len(df))
    w = 0.36

    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    b1 = ax.bar(x - w / 2, df["nominal_cap_before"], w, label="Before Laser (Baseline 52.2 min)", color="#4E79A7")
    b2 = ax.bar(x + w / 2, df["nominal_cap_after_laser"], w, label="After Laser (39.03 min)", color="#F28E2B")

    ax.axhline(534, color="#E15759", linestyle="--", linewidth=1.6, label="Paper Reported Finished Tanks (534)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=18, ha="right")
    ax.set_ylabel("Nominal Capacity (tanks / 364 h)")
    ax.set_title("Figure 1: Analytical Nominal Station Capacity Before vs. After Laser Upgrade")
    ax.set_ylim(0, 920)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="upper left", frameon=True)

    for bar in b1:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 8, f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=7.5)
    for bar in b2:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 8, f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=7.5)
    _save(fig, "fig1_analytical_station_capacity")


def fig2_baseline_vs_laser_vs_paper(data: dict) -> None:
    inv = data["investment_comparison"]
    labels = [
        "Baseline\n(SimPy, 52.2m)",
        "Laser-Only\n(SimPy, 39.03m)",
        "Paper Reported\nFinished Tanks",
        "Fin Folding Nominal\nCap (39.03m)*",
    ]
    vals = [
        inv["baseline_throughput_364h"],
        inv["laser_only_throughput_364h"],
        534,
        559.57,
    ]
    colors = ["#4E79A7", "#F28E2B", "#E15759", "#B07AA1"]

    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    bars = ax.bar(labels, vals, color=colors, width=0.58, edgecolor="#222222", linewidth=0.6)
    bars[-1].set_hatch("//")
    ax.set_ylabel("Tanks per 364 Operating Hours")
    ax.set_title("Figure 2: Baseline vs. Laser-Only Throughput vs. Paper Prediction")
    ax.set_ylim(0, 640)
    ax.grid(axis="y", alpha=0.25)

    for bar, v in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 10, f"{v:.1f}" if v % 1 else f"{int(v)}", ha="center", va="bottom", fontweight="bold")
    ax.text(0.5, -0.18, "*Nominal single-station capacity is NOT finished-product system throughput.", transform=ax.transAxes, ha="center", fontsize=8.5, style="italic", color="#555555")
    _save(fig, "fig2_baseline_vs_laser_vs_paper")


def fig3_bottleneck_migration_roadmap(data: dict) -> None:
    inv = data["investment_comparison"]
    steps = [
        "A: Baseline\n(52.2m)",
        "B: Laser Only\n(39.03m)",
        "C: +Rib Welding\n(cap 1→2)",
        "D: +Shot Blasting\n(cap 1→2)",
        "E: +Welding Pool\n(+1 on W1)",
    ]
    vals = [
        inv["baseline_throughput_364h"],
        inv["laser_only_throughput_364h"],
        inv["after_rib_x2_throughput_364h"],
        inv["after_shot_blasting_x2_throughput_364h"],
        inv["after_welding_w1_x2_throughput_364h"],
    ]
    constraints = [
        "Constraint:\nFin Folding",
        "Constraint:\nRib Welding",
        "Constraint:\nShot Blasting",
        "Constraint:\nWelding Pool",
        "After W1\nExpansion",
    ]
    colors = ["#4E79A7", "#F28E2B", "#59A14F", "#76B7B2", "#EDC948"]

    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    bars = ax.bar(steps, vals, color=colors, width=0.58, edgecolor="#222222", linewidth=0.6)
    ax.axhline(534, color="#E15759", linestyle="--", linewidth=1.6, label="Paper Reported Finished Tanks (534)")
    ax.set_ylabel("Finished Tanks / 364 Operating Hours")
    ax.set_title("Figure 3: Sequential Bottleneck Migration Roadmap (SimPy Results)")
    ax.set_ylim(0, 620)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="upper left", frameon=True)

    for bar, v, c in zip(bars, vals, constraints):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 8, f"{int(v)}\n{c}", ha="center", va="bottom", fontsize=8)
    _save(fig, "fig3_bottleneck_migration_roadmap")


def fig4_sensitivity_sweep(sweep_df: pd.DataFrame) -> None:
    df = sweep_df.sort_values("fin_folding_time_min")
    fig, ax = plt.subplots(figsize=(9.0, 4.8))

    ax.plot(df["fin_folding_time_min"], df["throughput_364h"], marker="o", linewidth=2.2, color="#4E79A7", label="Simulated Throughput (364 h)")
    ax.plot(df["fin_folding_time_min"], df["fin_folding_nominal_cap"], linestyle="--", linewidth=1.6, color="#F28E2B", label="Analytical Fin Folding Capacity (21,840 / t)")
    ax.axhline(435.93, color="#59A14F", linestyle=":", linewidth=1.8, label="Downstream Rib Welding Ceiling (435.93)")
    ax.axhline(534, color="#E15759", linestyle="--", linewidth=1.5, label="Paper Reported Finished Tanks (534)")

    ax.axvline(52.2, color="#666666", linestyle="-.", linewidth=1.0, alpha=0.7)
    ax.text(52.5, 360, "Baseline\n52.2 m", fontsize=8, color="#444444")
    ax.axvline(39.03, color="#B07AA1", linestyle="-.", linewidth=1.1, alpha=0.8)
    ax.text(39.3, 360, "Laser\n39.03 m", fontsize=8, color="#7A4988")

    ax.invert_xaxis()
    ax.set_xlabel("Fin Folding Processing Time (minutes / tank)  [faster →]")
    ax.set_ylabel("Tanks per 364 Operating Hours")
    ax.set_title("Figure 4: Fin Folding Processing-Time Sensitivity & Throughput Plateau")
    ax.set_ylim(330, 760)
    ax.grid(alpha=0.25)
    ax.legend(loc="upper left", frameon=True, fontsize=8.5)
    _save(fig, "fig4_fin_folding_sensitivity")


def fig5_utilization_comparison(data: dict) -> None:
    exps = {e["name"]: e["station_metrics"] for e in data["experiments"]}
    base = exps["exp_a_baseline_52_2"]
    laser = exps["exp_b_laser_39_03"]
    stations = ["fin_folding", "rib_welding", "assembly", "shot_blasting", "testing", "tank_welding_pool", "chemical_treatment_1"]
    labels = [s.replace("_", " ").title() for s in stations]
    b_vals = [base.get(s, {}).get("utilization_pct", 0.0) for s in stations]
    l_vals = [laser.get(s, {}).get("utilization_pct", 0.0) for s in stations]

    x = np.arange(len(stations))
    w = 0.36
    fig, ax = plt.subplots(figsize=(9.5, 4.7))
    ax.bar(x - w / 2, b_vals, w, label="Baseline (52.2 min)", color="#4E79A7")
    ax.bar(x + w / 2, l_vals, w, label="Laser-Only (39.03 min)", color="#F28E2B")
    ax.axhline(100, color="#E15759", linestyle=":", linewidth=1.2, alpha=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=18, ha="right")
    ax.set_ylabel("Utilization (%)")
    ax.set_title("Figure 5: Resource Utilization — Baseline vs. Laser-Only")
    ax.set_ylim(0, 112)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="upper right", frameon=True)
    _save(fig, "fig5_resource_utilization_comparison")


def fig6_queue_accumulation(q_base: pd.DataFrame, q_laser: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.5), sharey=True)
    for ax, df, title in [
        (axes[0], q_base, "Baseline (Fin Folding = 52.2 min)"),
        (axes[1], q_laser, "Laser-Only (Fin Folding = 39.03 min)"),
    ]:
        ax.plot(df["time_hours"], df["fin_folding"], label="Fin Folding", linewidth=1.6, color="#4E79A7")
        ax.plot(df["time_hours"], df["rib_welding"], label="Rib Welding", linewidth=2.0, color="#E15759")
        ax.plot(df["time_hours"], df["shot_blasting"], label="Shot Blasting", linewidth=1.4, color="#59A14F")
        ax.plot(df["time_hours"], df["tank_welding_pool"], label="Welding Pool", linewidth=1.4, color="#B07AA1")
        ax.axvline(140, color="#333333", linestyle="--", linewidth=1.0, alpha=0.7)
        ax.text(145, ax.get_ylim()[1] * 0.9 if ax.get_ylim()[1] > 10 else 10, "Meas.\nStart", fontsize=7.5, color="#333333")
        ax.set_title(title)
        ax.set_xlabel("Operating Time (hours)")
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("Instantaneous Queue Length (tanks)")
    axes[1].legend(loc="upper left", frameon=True, fontsize=8.5)
    fig.suptitle("Figure 6: Queue Accumulation Migrating from Balanced Line to Rib Welding", fontweight="bold", y=1.02)
    _save(fig, "fig6_queue_accumulation")


def fig7_perturbation_results(pert_df: pd.DataFrame) -> None:
    stage_order = ["exp_a_baseline", "exp_b_laser", "exp_c_rib_x2", "exp_d_shot_x2"]
    stage_titles = {
        "exp_a_baseline": "A: Baseline (52.2m)",
        "exp_b_laser": "B: Laser Only (39.03m)",
        "exp_c_rib_x2": "C: +Rib Welding x2",
        "exp_d_shot_x2": "D: +Shot Blasting x2",
    }
    fig, axes = plt.subplots(2, 2, figsize=(11.0, 6.8), sharex=True)
    for ax, st in zip(axes.flat, stage_order):
        sub = pert_df[pert_df["stage"] == st].copy()
        labels = sub["candidate"].str.replace("tank_welding_pool_", "weld_pool_")
        colors = ["#E15759" if d >= 2 else "#9BAEC2" for d in sub["delta_throughput"]]
        bars = ax.bar(labels, sub["delta_throughput"], color=colors, edgecolor="#222222", linewidth=0.5)
        ax.axhline(0, color="#333333", linewidth=0.8)
        ax.set_title(stage_titles[st])
        ax.set_ylabel("Δ Throughput (+1 server)")
        ax.tick_params(axis="x", rotation=22)
        ax.grid(axis="y", alpha=0.25)
        for bar, d in zip(bars, sub["delta_throughput"]):
            ax.text(bar.get_x() + bar.get_width() / 2, d + 0.8, f"+{d}" if d > 0 else f"{d}", ha="center", va="bottom", fontsize=8, fontweight="bold")
    fig.suptitle("Figure 7: Controlled Capacity Perturbation Test (+1 Server per Candidate)", fontweight="bold", y=1.01)
    _save(fig, "fig7_bottleneck_perturbations")


def main() -> None:
    data = json.loads((OUT_DIR / "analysis_results.json").read_text(encoding="utf-8"))
    cap_df = pd.read_csv(OUT_DIR / "station_capacity_before_after.csv")
    sweep_df = pd.read_csv(OUT_DIR / "fin_folding_sensitivity_sweep.csv")
    q_base = pd.read_csv(OUT_DIR / "queue_timeseries_exp_a_baseline.csv")
    q_laser = pd.read_csv(OUT_DIR / "queue_timeseries_exp_b_laser.csv")
    pert_df = pd.read_csv(OUT_DIR / "bottleneck_perturbations.csv")

    fig1_station_capacity(cap_df)
    fig2_baseline_vs_laser_vs_paper(data)
    fig3_bottleneck_migration_roadmap(data)
    fig4_sensitivity_sweep(sweep_df)
    fig5_utilization_comparison(data)
    fig6_queue_accumulation(q_base, q_laser)
    fig7_perturbation_results(pert_df)
    print(f"Generated 7 PNG + 7 SVG figures in {FIG_DIR}")


if __name__ == "__main__":
    main()
