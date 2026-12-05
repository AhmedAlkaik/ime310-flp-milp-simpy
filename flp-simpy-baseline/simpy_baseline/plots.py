"""Generate the 7 engineering presentation charts for the baseline simulation."""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .statistics import SimulationOutputs


def _apply_style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.size": 9,
        }
    )


def plot_routing_diagram(output_path: Path) -> None:
    """1. Production routing diagram (nominal path, parallel welding, disabled rework, unmapped spot welding)."""
    _apply_style()
    fig, ax = plt.subplots(figsize=(14, 7.5))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8.5)
    ax.axis("off")

    def box(x: float, y: float, w: float, h: float, text: str, fc: str, ec: str = "#1f2937", ls: str = "-") -> None:
        rect = patches.FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.06,rounding_size=0.12",
            facecolor=fc,
            edgecolor=ec,
            linewidth=1.3,
            linestyle=ls,
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=7.5, fontweight="bold", color="#111827")

    def arrow(x1: float, y1: float, x2: float, y2: float, color: str = "#1f2937", ls: str = "-", label: str = "") -> None:
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(arrowstyle="->", color=color, lw=1.3, linestyle=ls),
        )
        if label:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.14, label, ha="center", va="bottom", fontsize=6.8, color=color)

    ax.text(
        7.0,
        8.15,
        "Nominal Tank Manufacturing Route (Figure 5 & Figures 8-9 Candidate Sequence)",
        ha="center",
        fontsize=12,
        fontweight="bold",
    )

    # Row 1: Input -> Preassembly -> Assembly -> Welding Pool
    box(0.3, 6.2, 1.5, 0.8, "Raw Material\nInput", "#e5e7eb")
    box(2.2, 6.2, 1.5, 0.8, "Warehouse\nBuffer", "#dbeafe")
    box(4.1, 6.2, 1.6, 0.8, "Raw Material\nArea (D1)", "#dbeafe")
    box(6.1, 6.2, 1.5, 0.8, "Fin Folding\n(52.2 min)", "#dcfce7")
    box(8.0, 6.2, 1.5, 0.8, "Rib Welding\n(50.1 min)", "#dcfce7")
    box(9.9, 6.2, 1.6, 0.8, "Tank Assembly\n(36.80 min)", "#fef3c7")
    box(11.9, 5.8, 1.8, 1.6, "Tank Welding Pool\n(Parallel Assumed)\nW1:179.5 | W2:181.1\nW3:90.8 min", "#fde68a")

    arrow(1.8, 6.6, 2.2, 6.6)
    arrow(3.7, 6.6, 4.1, 6.6)
    arrow(5.7, 6.6, 6.1, 6.6)
    arrow(7.6, 6.6, 8.0, 6.6)
    arrow(9.5, 6.6, 9.9, 6.6)
    arrow(11.5, 6.6, 11.9, 6.6)

    # Optional Welded Ribs staging
    box(8.8, 4.8, 1.8, 0.65, "Welded Ribs (D3)\n[Optional: Disabled]", "#f3f4f6", ec="#9ca3af", ls="--")
    arrow(8.75, 6.2, 9.3, 5.45, color="#9ca3af", ls="--")
    arrow(10.0, 5.45, 10.7, 6.2, color="#9ca3af", ls="--")

    # Row 2 (right to left): Shot Blasting -> Rust Check -> Testing Waiting -> Testing -> Defect Check
    box(9.9, 3.3, 1.6, 0.8, "Shot Blasting\n(46.2 min)", "#dcfce7")
    box(7.8, 3.3, 1.6, 0.8, "Rust Check\n(No Rust=1.0)", "#fef9c3")
    box(5.6, 3.3, 1.7, 0.8, "Testing Waiting\nArea (D7)", "#dbeafe")
    box(3.5, 3.3, 1.6, 0.8, "Tank Weld\nTesting (27.3 min)", "#fef3c7")
    box(1.3, 3.3, 1.7, 0.8, "Defect Check\n(No Defect=1.0)", "#fef9c3")

    arrow(12.8, 5.8, 10.7, 4.1)
    arrow(9.9, 3.7, 9.4, 3.7)
    arrow(7.8, 3.7, 7.3, 3.7)
    arrow(5.6, 3.7, 5.1, 3.7)
    arrow(3.5, 3.7, 3.0, 3.7)

    # Disabled rework nodes
    box(7.7, 4.8, 1.0, 0.55, "Manual\nSanding", "#fee2e2", ec="#ef4444", ls="--")
    arrow(8.6, 4.1, 8.2, 4.8, color="#ef4444", ls="--", label="Disabled")
    box(1.4, 4.8, 1.5, 0.55, "Re-Welding\n[Disabled]", "#fee2e2", ec="#ef4444", ls="--")
    arrow(2.15, 4.1, 2.15, 4.8, color="#ef4444", ls="--", label="Disabled")

    # Row 3 (left to right): 6-step Painting Line -> Painted Tanks Storage
    paint_labels = [
        "Washing M/C\n(3.56 min)",
        "Furnace\n(12.19 min)",
        "1st Powder\n(3.95 min)",
        "1st Chem.\n(29.74 min)",
        "2nd Powder\n(3.85 min)",
        "2nd Chem.\n(29.74 min)",
    ]
    px = 0.4
    for i, lbl in enumerate(paint_labels):
        box(px, 1.1, 1.6, 0.85, lbl, "#e0e7ff")
        if i > 0:
            arrow(px - 0.3, 1.52, px, 1.52)
        px += 1.9
    arrow(2.15, 3.3, 1.2, 1.95)

    box(11.8, 1.1, 1.9, 0.85, "Painted Tanks\nStorage (D10)\n[Output Sink]", "#bbf7d0", ec="#15803d")
    arrow(px - 0.3, 1.52, 11.8, 1.52)

    # Unmapped Spot Welding callout
    box(0.4, 4.8, 0.9, 0.55, "Spot Weld\n(Unmapped)", "#fce7f3", ec="#be185d", ls=":")

    # Legend
    legend_items = [
        patches.Patch(facecolor="#dcfce7", edgecolor="#1f2937", label="Table 4 Published Time"),
        patches.Patch(facecolor="#fef3c7", edgecolor="#1f2937", label="Fig 9/10 Derived Time"),
        patches.Patch(facecolor="#e0e7ff", edgecolor="#1f2937", label="Inferred Painting Sequence"),
        patches.Patch(facecolor="#dbeafe", edgecolor="#1f2937", label="Buffer / Storage Area"),
        patches.Patch(facecolor="#fee2e2", edgecolor="#ef4444", linestyle="--", label="Disabled Rework (No Data)"),
        patches.Patch(facecolor="#fce7f3", edgecolor="#be185d", linestyle=":", label="Unmapped Station (Excluded)"),
    ]
    ax.legend(handles=legend_items, loc="lower center", ncol=3, frameon=True, fontsize=7.5, bbox_to_anchor=(0.5, -0.02))

    fig.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)


def plot_station_throughput(outputs: SimulationOutputs, output_path: Path) -> None:
    """2. Station throughput comparison (SimPy vs Figure 9 FlexSim output)."""
    _apply_style()
    df = outputs.station_results[outputs.station_results["route_status"] == "ACTIVE_IN_NOMINAL_ROUTE"].copy()
    x = np.arange(len(df))
    w = 0.38

    fig, ax = plt.subplots(figsize=(12, 5.2))
    ax.bar(x - w / 2, df["simpy_output_units"], width=w, label="SimPy Baseline Output", color="#2563eb")
    ax.bar(x + w / 2, df["flexsim_output_figure9"], width=w, label="Figure 9 FlexSim Output", color="#94a3b8")

    ax.set_xticks(x)
    ax.set_xticklabels(df["paper_station_name"], rotation=38, ha="right")
    ax.set_ylabel("Throughput (tanks / 364 h)")
    ax.set_title("Station Throughput: SimPy Baseline vs. Figure 9 FlexSim Reference")
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)


def plot_station_utilization(outputs: SimulationOutputs, output_path: Path) -> None:
    """3. Station utilization comparison (SimPy vs Figure 10 FlexSim)."""
    _apply_style()
    df = outputs.station_results[outputs.station_results["route_status"] == "ACTIVE_IN_NOMINAL_ROUTE"].copy()
    x = np.arange(len(df))
    w = 0.38

    fig, ax = plt.subplots(figsize=(12, 5.2))
    ax.bar(x - w / 2, df["utilization_pct"], width=w, label="SimPy Utilization (%)", color="#059669")
    ax.bar(x + w / 2, df["fig10_flexsim_utilization_pct"], width=w, label="Figure 10 FlexSim (%)", color="#cbd5e1")
    ax.axhline(100.0, color="#dc2626", linestyle="--", linewidth=1.0, label="100% Capacity Limit")

    ax.set_xticks(x)
    ax.set_xticklabels(df["paper_station_name"], rotation=38, ha="right")
    ax.set_ylabel("Utilization (%)")
    ax.set_ylim(0, 110)
    ax.set_title("Workstation Utilization: SimPy vs. Figure 10 Reference")
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)


def plot_average_wip(outputs: SimulationOutputs, output_path: Path) -> None:
    """4. Time-weighted average WIP by buffer and production zone."""
    _apply_style()
    sys_row = outputs.system_results.iloc[0]
    labels = [
        "Raw Material\nInventory",
        "Warehouse\nBuffer",
        "Raw Material\nArea (D1)",
        "Welding/Assy\nQueues",
        "Testing\nWaiting (D7)",
        "Painting\nLine (D9)",
        "Total Production\nWIP",
    ]
    values = [
        float(sys_row["avg_raw_material_inventory_wip"]),
        float(sys_row["avg_warehouse_wip"]),
        float(sys_row["avg_raw_material_area_wip"]),
        float(sys_row["avg_welding_assembly_queue_wip"]),
        float(sys_row["avg_testing_waiting_wip"]),
        float(sys_row["avg_painting_line_wip"]),
        float(sys_row["avg_total_in_process_wip"]),
    ]
    colors = ["#94a3b8", "#cbd5e1", "#cbd5e1", "#f59e0b", "#3b82f6", "#6366f1", "#1d4ed8"]

    fig, ax = plt.subplots(figsize=(10, 4.8))
    bars = ax.bar(labels, values, color=colors)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.08, f"{val:.2f}", ha="center", va="bottom", fontsize=8.5)

    ax.set_ylabel("Time-Weighted Average WIP (tanks)")
    ax.set_title("Time-Weighted Average WIP (Raw Inventory Kept Distinct from Production WIP)")
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)


def plot_queue_waiting_times(outputs: SimulationOutputs, output_path: Path) -> None:
    """5. Queue waiting-time chart (average and max wait per resource)."""
    _apply_style()
    df = outputs.queue_statistics.copy()
    x = np.arange(len(df))
    w = 0.38

    fig, ax = plt.subplots(figsize=(12, 5.0))
    ax.bar(x - w / 2, df["avg_wait_min"], width=w, label="Avg Wait (min)", color="#f59e0b")
    ax.bar(x + w / 2, df["max_wait_min"], width=w, label="Max Wait (min)", color="#b45309", alpha=0.8)

    ax.set_xticks(x)
    ax.set_xticklabels(df["resource_id"], rotation=40, ha="right")
    ax.set_ylabel("Queue Wait Time (minutes)")
    ax.set_title("Queue Waiting Time by Resource (Measurement Window)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)


def plot_cycle_time_summary(outputs: SimulationOutputs, output_path: Path) -> None:
    """6. Cycle-time summary across cohorts and time components."""
    _apply_style()
    ent = outputs.entity_log
    meas = ent[ent["cohort"].isin(["warmup_carryover", "fully_observed_measurement"])]
    fully = ent[ent["cohort"] == "fully_observed_measurement"]

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6))

    # Left: Cohort comparison (System vs Production Cycle Time)
    cohort_labels = ["Measurement Window\n(All Completed)", "Fully Observed\nCohort"]
    sys_means = [
        float(meas["system_cycle_time_min"].mean()) if not meas.empty else 0.0,
        float(fully["system_cycle_time_min"].mean()) if not fully.empty else 0.0,
    ]
    prod_means = [
        float(meas["production_cycle_time_min"].mean()) if not meas.empty else 0.0,
        float(fully["production_cycle_time_min"].mean()) if not fully.empty else 0.0,
    ]
    x = np.arange(2)
    w = 0.34
    axes[0].bar(x - w / 2, sys_means, width=w, label="System Cycle Time", color="#2563eb")
    axes[0].bar(x + w / 2, prod_means, width=w, label="Production Cycle Time", color="#10b981")
    for xi, (s_v, p_v) in enumerate(zip(sys_means, prod_means)):
        axes[0].text(xi - w / 2, s_v + 4, f"{s_v:.1f}", ha="center", fontsize=8)
        axes[0].text(xi + w / 2, p_v + 4, f"{p_v:.1f}", ha="center", fontsize=8)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(cohort_labels)
    axes[0].set_ylabel("Cycle Time (minutes)")
    axes[0].set_title("Cycle Time by Entity Cohort")
    axes[0].legend()

    # Right: Average time breakdown for fully observed cohort (or measurement)
    ref_df = fully if not fully.empty else meas
    parts = [
        float(ref_df["total_service_time_min"].mean()) if not ref_df.empty else 0.0,
        float(ref_df["total_wait_time_min"].mean()) if not ref_df.empty else 0.0,
        float(ref_df["total_transport_time_min"].mean()) if not ref_df.empty else 0.0,
    ]
    part_names = ["Processing\n(Value-Added)", "Queue Wait", "Transport\n(Table A4)"]
    bars = axes[1].bar(part_names, parts, color=["#10b981", "#f59e0b", "#6366f1"])
    for b, v in zip(bars, parts):
        axes[1].text(b.get_x() + b.get_width() / 2, v + 3, f"{v:.1f} min", ha="center", fontsize=8.5)
    axes[1].set_ylabel("Minutes per Tank")
    axes[1].set_title("Average Cycle Time Decomposition")

    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)


def plot_actual_vs_simpy_validation(outputs: SimulationOutputs, output_path: Path) -> None:
    """7. Actual Factory Output (Table 4) vs SimPy & FlexSim validation chart."""
    _apply_style()
    df = outputs.validation_comparison[outputs.validation_comparison["actual_factory_output_table4"].notna()].copy()

    x = np.arange(len(df))
    w = 0.26

    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    actuals = df["actual_factory_output_table4"].astype(float).values
    simpy_vals = df["simpy_output"].fillna(0.0).astype(float).values
    flex_vals = df["flexsim_output_table5"].astype(float).values

    ax.bar(x - w, actuals, width=w, label="Table 4 Actual Factory", color="#0f172a")
    ax.bar(x, simpy_vals, width=w, label="SimPy Output (0 if unmapped)", color="#2563eb")
    ax.bar(x + w, flex_vals, width=w, label="Table 5 FlexSim Output", color="#94a3b8")

    # +/- 10% tolerance error bars on Actual Factory bars
    ax.errorbar(
        x - w,
        actuals,
        yerr=0.10 * actuals,
        fmt="none",
        ecolor="#dc2626",
        elinewidth=1.5,
        capsize=5,
        label="±10% Target Band",
    )

    for xi, row in enumerate(df.itertuples()):
        if pd.notna(row.error_vs_table4_pct):
            ax.text(xi, float(row.simpy_output) + 8, f"Err: {row.error_vs_table4_pct:.2f}%", ha="center", fontsize=8)
        else:
            ax.text(xi, 15, "Excluded\n(Unmapped)", ha="center", fontsize=7.5, color="#be185d")

    ax.set_xticks(x)
    ax.set_xticklabels(df["paper_station_name"])
    ax.set_ylabel("Monthly Output (units / 364 h)")
    ax.set_title("Validation: Table 4 Actual Factory vs. SimPy & Table 5 FlexSim")
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)


def generate_all_charts(outputs: SimulationOutputs, visualization_dir: Path) -> list[Path]:
    """Create all 7 required presentation charts and return their file paths."""
    vis_dir = Path(visualization_dir)
    vis_dir.mkdir(parents=True, exist_ok=True)

    paths = [
        vis_dir / "01_production_routing_diagram.png",
        vis_dir / "02_station_throughput_comparison.png",
        vis_dir / "03_station_utilization_chart.png",
        vis_dir / "04_average_wip_by_buffer.png",
        vis_dir / "05_queue_waiting_time_chart.png",
        vis_dir / "06_cycle_time_summary.png",
        vis_dir / "07_actual_vs_simpy_validation.png",
    ]
    plot_routing_diagram(paths[0])
    plot_station_throughput(outputs, paths[1])
    plot_station_utilization(outputs, paths[2])
    plot_average_wip(outputs, paths[3])
    plot_queue_waiting_times(outputs, paths[4])
    plot_cycle_time_summary(outputs, paths[5])
    plot_actual_vs_simpy_validation(outputs, paths[6])
    return paths
