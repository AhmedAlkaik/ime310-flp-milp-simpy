"""Integrated Gate 3 Runner: MILP Layouts x SimPy Transport & Crane Sensitivity."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent
MILP_DIR = ROOT / "flp-milp-benchmark"
SIMPY_DIR = ROOT / "flp-simpy-baseline"

if str(SIMPY_DIR) not in sys.path:
    sys.path.insert(0, str(SIMPY_DIR))

from simpy_baseline.config import SimulationConfig  # noqa: E402
from simpy_baseline.data_loader import load_data_pack  # noqa: E402
from simpy_baseline.simulation import run_simulation  # noqa: E402

CRANE_LINKS_D4_D9: list[tuple[str, str]] = [
    ("D4", "D5"),
    ("D5", "D6"),
    ("D6", "D7"),
    ("D7", "D8"),
    ("D8", "D9"),
]

LINK_SEQUENCE: list[tuple[str, str]] = [
    ("WAREHOUSE", "D1"),
    ("D1", "D2"),
    ("D2", "D3"),
    ("D3", "D4"),
    ("D4", "D5"),
    ("D5", "D6"),
    ("D6", "D7"),
    ("D7", "D8"),
    ("D8", "D9"),
    ("D9", "D10"),
]


def _build_config(
    raw_json: dict,
    data_dir: Path,
    out_dir: Path,
    **overrides,
) -> SimulationConfig:
    return SimulationConfig.from_json_config(
        raw_json=raw_json,
        data_dir=data_dir,
        results_dir=out_dir,
        visualization_dir=out_dir,
        verbose_warnings=False,
        **overrides,
    )


def _extract_run_row(
    run_id: str,
    layout: str,
    transport_mode: str,
    speed_m_per_min: float | str,
    crane_mode: str,
    arrival_scenario: str,
    service_time_mode: str,
    res,
) -> dict:
    sys_row = res.outputs.system_results.iloc[0]

    return {
        "run_id": run_id,
        "layout": layout,
        "transport_mode": transport_mode,
        "handling_speed_m_per_min": speed_m_per_min,
        "crane_mode": crane_mode,
        "arrival_scenario": arrival_scenario,
        "service_time_mode": service_time_mode,
        "throughput_tanks": float(sys_row["system_throughput_units"]),
        "avg_cycle_time_min": float(sys_row["avg_system_cycle_time_meas_min"]),
        "avg_wip_tanks": float(sys_row["avg_total_in_process_wip"]),
        "crane_utilization_pct": float(sys_row["crane_utilization_pct"]),
        "crane_avg_wait_min": float(sys_row["crane_avg_wait_min"]),
    }


def main() -> None:
    data_dir = SIMPY_DIR / "data"
    raw_json = json.loads((data_dir / "simulation_config.json").read_text(encoding="utf-8"))
    data_pack = load_data_pack(data_dir)
    out_dir = ROOT / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    charts_dir = out_dir / "gate3_charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    simpy_rows: list[dict] = []
    station_rows: list[pd.DataFrame] = []

    # 1. 18 Integrated MILP runs: 3 zero-clearance layouts x 3 speeds x 2 crane modes
    milp_layouts = ["S1_Fixed_0m", "S3_Rotated_0m", "S1_Fixed_0m_40m_per_min"]
    speeds = [10.0, 25.0, 40.0]
    crane_modes = [("OFF", []), ("ON", CRANE_LINKS_D4_D9)]

    for layout in milp_layouts:
        coord_csv = MILP_DIR / "outputs" / "coordinates" / f"{layout}.csv"
        for spd in speeds:
            for crane_label, crane_links in crane_modes:
                run_id = f"{layout}_spd{int(spd)}_crane{crane_label}"
                cfg = _build_config(
                    raw_json,
                    data_dir,
                    out_dir / "gate3_simpy_tmp",
                    transport_mode="MANHATTAN_PARAMETERIZED",
                    milp_coordinates_csv=coord_csv,
                    handling_speed_m_per_min=spd,
                    crane_required_links=crane_links,
                )
                res = run_simulation(cfg, data_pack=data_pack)
                simpy_rows.append(
                    _extract_run_row(
                        run_id=run_id,
                        layout=layout,
                        transport_mode="MANHATTAN_PARAMETERIZED",
                        speed_m_per_min=spd,
                        crane_mode=crane_label,
                        arrival_scenario=cfg.arrival_scenario,
                        service_time_mode=cfg.service_time_mode,
                        res=res,
                    )
                )
                st_df = res.outputs.station_results.copy()
                st_df.insert(0, "run_id", run_id)
                station_rows.append(st_df)

    # 2. 6 S0 Baseline runs
    s0_specs = [
        ("S0_TABLE_A4_CraneOFF", "TABLE_A4", "A4", "OFF", [], "unlimited_supply", "provisional_hybrid"),
        ("S0_TABLE_A4_CraneON", "TABLE_A4", "A4", "ON", CRANE_LINKS_D4_D9, "unlimited_supply", "provisional_hybrid"),
        ("S0_SPEED_40_CraneOFF", "SPEED_40", 40.0, "OFF", [], "unlimited_supply", "provisional_hybrid"),
        ("S0_SPEED_40_CraneON", "SPEED_40", 40.0, "ON", CRANE_LINKS_D4_D9, "unlimited_supply", "provisional_hybrid"),
        ("S0_ScenarioB_530_mo", "TABLE_A4", "A4", "OFF", [], "charter_530_per_month", "provisional_hybrid"),
        ("S0_FullyDerived", "TABLE_A4", "A4", "OFF", [], "unlimited_supply", "fully_derived"),
    ]
    for run_id, t_mode, spd_label, crane_label, crane_links, arr_scen, svc_mode in s0_specs:
        cfg = _build_config(
            raw_json,
            data_dir,
            out_dir / "gate3_simpy_tmp",
            transport_mode=t_mode,
            crane_required_links=crane_links,
            arrival_scenario=arr_scen,
            service_time_mode=svc_mode,
        )
        res = run_simulation(cfg, data_pack=data_pack)
        simpy_rows.append(
            _extract_run_row(
                run_id=run_id,
                layout="S0_Baseline",
                transport_mode=t_mode,
                speed_m_per_min=spd_label,
                crane_mode=crane_label,
                arrival_scenario=arr_scen,
                service_time_mode=svc_mode,
                res=res,
            )
        )
        st_df = res.outputs.station_results.copy()
        st_df.insert(0, "run_id", run_id)
        station_rows.append(st_df)

    simpy_df = pd.DataFrame(simpy_rows)
    assert len(simpy_df) == 24, f"Expected 24 SimPy runs, got {len(simpy_df)}"

    # 3. Build Excel tabs
    milp_master_df = pd.read_csv(MILP_DIR / "outputs" / "benchmark_summary.csv")
    toy_df = pd.read_csv(MILP_DIR / "outputs" / "verification_toy_summary.csv")

    coord_frames = []
    for cname in ["S1_Fixed_0m", "S2_Fixed_2m", "S3_Rotated_0m", "S4_Rotated_2m", "S1_Fixed_0m_40m_per_min"]:
        cdf = pd.read_csv(MILP_DIR / "outputs" / "coordinates" / f"{cname}.csv")
        cdf.insert(0, "scenario", cname)
        coord_frames.append(cdf)
    coords_all_df = pd.concat(coord_frames, ignore_index=True)

    # Distance matrices
    a3_map = {
        (str(r["from_area_id"]), str(r["to_area_id"])): float(r["distance_table_A3_m"])
        for _, r in data_pack.transport_links.iterrows()
    }
    dist_rows = []
    for u, v in LINK_SEQUENCE:
        row = {"from_id": u, "to_id": v, "S0_Appendix_A3_m": a3_map.get((u, v), 0.0)}
        for layout in milp_layouts:
            cdf = coords_all_df[coords_all_df["scenario"] == layout].set_index("id")
            if u == "WAREHOUSE":
                row[f"{layout}_m"] = a3_map.get((u, v), 0.0)
            else:
                row[f"{layout}_m"] = abs(float(cdf.loc[u, "x"]) - float(cdf.loc[v, "x"])) + abs(
                    float(cdf.loc[u, "y"]) - float(cdf.loc[v, "y"])
                )
        dist_rows.append(row)
    dist_df = pd.DataFrame(dist_rows)

    station_all_df = pd.concat(station_rows, ignore_index=True)

    xlsx_path = out_dir / "IME310_Gate3_Raw_Dataset.xlsx"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        milp_master_df.to_excel(writer, sheet_name="1_MILP_Master", index=False)
        toy_df.to_excel(writer, sheet_name="2_Toy_Verification", index=False)
        coords_all_df.to_excel(writer, sheet_name="3_MILP_Coordinates", index=False)
        dist_df.to_excel(writer, sheet_name="4_Distance_Matrices", index=False)
        simpy_df.to_excel(writer, sheet_name="5_SimPy_Integrated_Runs", index=False)
        station_all_df.to_excel(writer, sheet_name="6_Station_KPIs_and_Gaps", index=False)

    # 4. Generate 2 comparison charts
    milp_runs = simpy_df[simpy_df["layout"].isin(milp_layouts)].copy()
    milp_runs["handling_speed_m_per_min"] = milp_runs["handling_speed_m_per_min"].astype(float)

    # Chart (a): Average Cycle Time & WIP vs. Handling Speed
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    for layout in milp_layouts:
        for crane_mode, ls in [("OFF", "-"), ("ON", "--")]:
            sub = milp_runs[(milp_runs["layout"] == layout) & (milp_runs["crane_mode"] == crane_mode)].sort_values(
                "handling_speed_m_per_min"
            )
            lbl = f"{layout} (Crane {crane_mode})"
            ax1.plot(sub["handling_speed_m_per_min"], sub["avg_cycle_time_min"], marker="o", linestyle=ls, label=lbl)
            ax2.plot(sub["handling_speed_m_per_min"], sub["avg_wip_tanks"], marker="s", linestyle=ls, label=lbl)

    # S0 reference lines at speed 40
    s0_40_off = simpy_df[simpy_df["run_id"] == "S0_SPEED_40_CraneOFF"].iloc[0]
    s0_40_on = simpy_df[simpy_df["run_id"] == "S0_SPEED_40_CraneON"].iloc[0]
    ax1.axhline(s0_40_off["avg_cycle_time_min"], color="black", linestyle=":", label="S0 SPEED_40 (Crane OFF)")
    ax1.axhline(s0_40_on["avg_cycle_time_min"], color="gray", linestyle="-.", label="S0 SPEED_40 (Crane ON)")
    ax2.axhline(s0_40_off["avg_wip_tanks"], color="black", linestyle=":", label="S0 SPEED_40 (Crane OFF)")
    ax2.axhline(s0_40_on["avg_wip_tanks"], color="gray", linestyle="-.", label="S0 SPEED_40 (Crane ON)")

    ax1.set_title("Average Cycle Time vs. Handling Speed", fontweight="bold")
    ax1.set_xlabel("Handling Speed (m/min)")
    ax1.set_ylabel("Avg Cycle Time (min)")
    ax1.grid(True, alpha=0.3)

    ax2.set_title("Average WIP vs. Handling Speed", fontweight="bold")
    ax2.set_xlabel("Handling Speed (m/min)")
    ax2.set_ylabel("Avg WIP (tanks)")
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=7, loc="best")

    fig.suptitle("Gate 3: Cycle Time & WIP Sensitivity (MILP Layouts vs. S0)", fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(charts_dir / "cycle_time_and_wip_vs_speed.png", dpi=180)
    plt.close(fig)

    # Chart (b): Crane Utilization & Queue Wait across layouts and speeds (Crane ON)
    crane_on_df = milp_runs[milp_runs["crane_mode"] == "ON"].copy()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    for layout in milp_layouts:
        sub = crane_on_df[crane_on_df["layout"] == layout].sort_values("handling_speed_m_per_min")
        ax1.plot(sub["handling_speed_m_per_min"], sub["crane_utilization_pct"], marker="o", label=layout)
        ax2.plot(sub["handling_speed_m_per_min"], sub["crane_avg_wait_min"], marker="s", label=layout)

    ax1.axhline(s0_40_on["crane_utilization_pct"], color="black", linestyle=":", label="S0 SPEED_40 (Crane ON)")
    ax2.axhline(s0_40_on["crane_avg_wait_min"], color="black", linestyle=":", label="S0 SPEED_40 (Crane ON)")

    ax1.set_title("Overhead Crane Utilization (%) — Crane ON", fontweight="bold")
    ax1.set_xlabel("Handling Speed (m/min)")
    ax1.set_ylabel("Crane Utilization (%)")
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=8)

    ax2.set_title("Overhead Crane Avg Queue Wait (min) — Crane ON", fontweight="bold")
    ax2.set_xlabel("Handling Speed (m/min)")
    ax2.set_ylabel("Avg Queue Wait (min)")
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=8)

    fig.suptitle("Gate 3: Overhead Crane Bottleneck Analysis (D4->D9)", fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(charts_dir / "crane_utilization_and_wait.png", dpi=180)
    plt.close(fig)

    print(f"Completed {len(simpy_df)} SimPy runs.")
    print(f"Saved Excel workbook: {xlsx_path}")
    print(f"Saved charts in: {charts_dir}")


if __name__ == "__main__":
    main()
