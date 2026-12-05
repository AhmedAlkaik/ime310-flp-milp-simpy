"""KPI aggregation, validation against Table 4 / Table 5 / Figure 9, and CSV/JSON exports."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import SimulationConfig
from .data_loader import BaselineDataPack
from .monitoring import SimulationMonitor


@dataclass
class SimulationOutputs:
    """Structured DataFrames and summary dict generated from one simulation run."""

    station_results: pd.DataFrame
    system_results: pd.DataFrame
    entity_log: pd.DataFrame
    queue_statistics: pd.DataFrame
    wip_statistics: pd.DataFrame
    utilization_statistics: pd.DataFrame
    assumption_log: pd.DataFrame
    validation_comparison: pd.DataFrame
    run_summary: dict[str, Any]


def build_simulation_outputs(
    config: SimulationConfig,
    data_pack: BaselineDataPack,
    monitor: SimulationMonitor,
    wip_averages: dict[str, float],
) -> SimulationOutputs:
    """Compute all required KPIs while preserving PUBLISHED, DERIVED, and ASSUMED separation."""
    w_end = config.warmup_minutes
    s_end = config.total_minutes
    meas_min = config.measurement_minutes

    # 1. Station-level results + validation against Table 4, Table 5, and Figure 9
    targets_map = {
        str(r["station_id"]): r
        for _, r in data_pack.performance_targets.iterrows()
    }
    station_rows: list[dict[str, Any]] = []
    queue_rows: list[dict[str, Any]] = []
    util_rows: list[dict[str, Any]] = []
    val_rows: list[dict[str, Any]] = []

    for _, st in data_pack.stations.iterrows():
        sid = str(st["station_id"])
        tgt = targets_map[sid]
        mon = monitor.stations.get(sid)

        if mon is not None:
            sim_out = mon.completed_measurement
            warmup_out = mon.completed_warmup
            busy_min = mon.busy_time_in_window(w_end, s_end)
            util_pct = mon.utilization_pct(w_end, s_end)
            waits = mon.wait_times_measurement
            avg_wait = float(np.mean(waits)) if waits else 0.0
            max_wait = float(np.max(waits)) if waits else 0.0
            min_wait = float(np.min(waits)) if waits else 0.0
            status = "ACTIVE_IN_NOMINAL_ROUTE"
        else:
            sim_out = np.nan
            warmup_out = np.nan
            busy_min = np.nan
            util_pct = np.nan
            avg_wait = np.nan
            max_wait = np.nan
            min_wait = np.nan
            status = "EXCLUDED_UNMAPPED"

        runtime_used = (
            float(st["derived_service_time_from_figures_min"])
            if config.service_time_mode == "fully_derived"
            else float(st["runtime_time_provisional_min"])
        )

        act_t4 = tgt["actual_factory_output_table4_units_month"]
        flex_fig9 = tgt["flexsim_baseline_output_figure9_units_month"]
        flex_t5 = tgt["flexsim_model_output_table5_units_month"]

        err_actual_pct = (
            abs(float(sim_out) - float(act_t4)) / float(act_t4) * 100.0
            if pd.notna(act_t4) and pd.notna(sim_out)
            else np.nan
        )
        err_fig9_pct = (
            abs(float(sim_out) - float(flex_fig9)) / float(flex_fig9) * 100.0
            if pd.notna(flex_fig9) and pd.notna(sim_out)
            else np.nan
        )
        err_table5_pct = (
            abs(float(sim_out) - float(flex_t5)) / float(flex_t5) * 100.0
            if pd.notna(flex_t5) and pd.notna(sim_out)
            else np.nan
        )
        fig10_util = st["flexsim_utilization_figure10_pct"]
        diff_util_pts = (
            float(util_pct) - float(fig10_util)
            if pd.notna(fig10_util) and pd.notna(util_pct)
            else np.nan
        )
        err_util_pct = (
            abs(float(util_pct) - float(fig10_util)) / float(fig10_util) * 100.0
            if pd.notna(fig10_util) and float(fig10_util) > 0 and pd.notna(util_pct)
            else np.nan
        )

        station_rows.append(
            {
                "station_id": sid,
                "paper_station_name": st["paper_station_name"],
                "route_status": status,
                "actual_processing_time_table4_min": st["actual_processing_time_table4_min"],
                "derived_service_time_from_figures_min": st["derived_service_time_from_figures_min"],
                "runtime_time_used_min": runtime_used if mon is not None else np.nan,
                "runtime_time_basis": (
                    "DERIVED_FIG9_FIG10"
                    if config.service_time_mode == "fully_derived"
                    else st["runtime_time_basis"]
                ),
                "simpy_output_units": sim_out,
                "simpy_warmup_output_units": warmup_out,
                "actual_factory_output_table4": act_t4,
                "flexsim_output_figure9": flex_fig9,
                "flexsim_output_table5": flex_t5,
                "abs_pct_error_vs_table4_actual": err_actual_pct,
                "abs_pct_error_vs_fig9_flexsim": err_fig9_pct,
                "busy_time_min": busy_min,
                "utilization_pct": util_pct,
                "fig10_flexsim_utilization_pct": st["flexsim_utilization_figure10_pct"],
                "avg_wait_min": avg_wait,
                "max_wait_min": max_wait,
            }
        )

        if mon is not None:
            queue_rows.append(
                {
                    "resource_id": sid,
                    "avg_wait_min": avg_wait,
                    "min_wait_min": min_wait,
                    "max_wait_min": max_wait,
                    "jobs_started_in_window": len(waits),
                    "avg_queue_wip": wip_averages.get(f"{sid}_queue_wip", np.nan),
                }
            )
            util_rows.append(
                {
                    "resource_id": sid,
                    "capacity": mon.capacity,
                    "busy_time_min": busy_min,
                    "available_time_min": mon.capacity * meas_min,
                    "simpy_utilization_pct": util_pct,
                    "fig10_flexsim_utilization_pct": fig10_util,
                    "diff_pct_points_vs_fig10": diff_util_pts,
                    "abs_pct_error_vs_fig10": err_util_pct,
                }
            )

        if pd.notna(act_t4) or pd.notna(flex_fig9):
            theo_cap = (meas_min / runtime_used) if (mon is not None and runtime_used > 0) else np.nan
            if pd.notna(act_t4) and mon is not None:
                val_role = "ACTUAL_FACTORY_VALIDATION"
            elif mon is None:
                val_role = "EXCLUDED_UNMAPPED_STATION"
            else:
                val_role = "FLEXSIM_BENCHMARK_ONLY"
            val_rows.append(
                {
                    "station_id": sid,
                    "paper_station_name": st["paper_station_name"],
                    "route_status": status,
                    "validation_role": val_role,
                    "runtime_time_used_min": runtime_used if mon is not None else np.nan,
                    "runtime_time_basis": (
                        "DERIVED_FIG9_FIG10"
                        if config.service_time_mode == "fully_derived"
                        else st["runtime_time_basis"]
                    ),
                    "theoretical_max_capacity_364h": theo_cap,
                    "simpy_output": sim_out,
                    "actual_factory_output_table4": act_t4,
                    "flexsim_output_table5": flex_t5,
                    "flexsim_output_figure9": flex_fig9,
                    "error_vs_table4_pct": err_actual_pct,
                    "within_10pct_table4_target": (
                        bool(err_actual_pct <= 10.0) if pd.notna(err_actual_pct) else np.nan
                    ),
                    "error_vs_table5_pct": err_table5_pct,
                    "error_vs_figure9_pct": err_fig9_pct,
                }
            )

    # Also add tank_welding_pool aggregate row to queue/util tables and crane row
    pool_mon = monitor.stations["tank_welding_pool"]
    pool_waits = pool_mon.wait_times_measurement
    queue_rows.append(
        {
            "resource_id": "tank_welding_pool",
            "avg_wait_min": float(np.mean(pool_waits)) if pool_waits else 0.0,
            "min_wait_min": float(np.min(pool_waits)) if pool_waits else 0.0,
            "max_wait_min": float(np.max(pool_waits)) if pool_waits else 0.0,
            "jobs_started_in_window": len(pool_waits),
            "avg_queue_wip": wip_averages.get("welding_pool_queue_wip", 0.0),
        }
    )
    util_rows.append(
        {
            "resource_id": "tank_welding_pool",
            "capacity": pool_mon.capacity,
            "busy_time_min": pool_mon.busy_time_in_window(w_end, s_end),
            "available_time_min": pool_mon.capacity * meas_min,
            "simpy_utilization_pct": pool_mon.utilization_pct(w_end, s_end),
            "fig10_flexsim_utilization_pct": np.nan,
        }
    )

    crane_mon = monitor.stations["overhead_crane"]
    crane_waits = crane_mon.wait_times_measurement
    util_rows.append(
        {
            "resource_id": "overhead_crane",
            "capacity": crane_mon.capacity,
            "busy_time_min": crane_mon.busy_time_in_window(w_end, s_end),
            "available_time_min": crane_mon.capacity * meas_min,
            "simpy_utilization_pct": crane_mon.utilization_pct(w_end, s_end),
            "fig10_flexsim_utilization_pct": np.nan,
        }
    )

    # 2. Entity log & cycle time cohorts
    ent_rows: list[dict[str, Any]] = []
    meas_sys_cts: list[float] = []
    meas_prod_cts: list[float] = []
    fully_obs_sys_cts: list[float] = []
    fully_obs_prod_cts: list[float] = []
    sys_completed_in_meas = 0

    for rec in monitor.entities.values():
        coh = rec.cohort(w_end, s_end)
        sys_ct = rec.system_cycle_time_min
        prod_ct = rec.production_cycle_time_min
        if rec.completion_time is not None and w_end <= rec.completion_time <= s_end:
            sys_completed_in_meas += 1
            if sys_ct is not None:
                meas_sys_cts.append(sys_ct)
            if prod_ct is not None:
                meas_prod_cts.append(prod_ct)
            if coh == "fully_observed_measurement":
                if sys_ct is not None:
                    fully_obs_sys_cts.append(sys_ct)
                if prod_ct is not None:
                    fully_obs_prod_cts.append(prod_ct)

        ent_rows.append(
            {
                "tank_id": rec.tank_id,
                "cohort": coh,
                "created_time_min": rec.created_time,
                "production_release_time_min": rec.production_release_time,
                "completion_time_min": rec.completion_time,
                "system_cycle_time_min": sys_ct,
                "production_cycle_time_min": prod_ct,
                "total_wait_time_min": rec.total_wait_time_min,
                "total_service_time_min": rec.total_service_time_min,
                "total_transport_time_min": rec.total_transport_time_min,
                "assigned_welder": rec.assigned_welder,
                "terminal_node": rec.terminal_node,
            }
        )

    # 3. WIP statistics table
    wip_rows = [
        {
            "wip_zone": name,
            "category": monitor.wip[name].category,
            "time_weighted_avg_wip": avg_val,
            "max_wip_in_window": monitor.wip[name].max_count_in_window,
            "ending_wip_count": monitor.wip[name].current_count,
        }
        for name, avg_val in wip_averages.items()
    ]

    # Welding & assembly queue WIP aggregate (Section 9D)
    welding_assembly_queue_wip = wip_averages.get("assembly_queue_wip", 0.0) + wip_averages.get(
        "welding_pool_queue_wip", 0.0
    )

    # 4. System summary row
    charter_ref = 448.0
    sys_err_pct = abs(sys_completed_in_meas - charter_ref) / charter_ref * 100.0
    system_summary = {
        "arrival_scenario": config.arrival_scenario,
        "service_time_mode": config.service_time_mode,
        "transport_mode": config.transport_mode,
        "warmup_minutes": w_end,
        "measurement_minutes": meas_min,
        "total_minutes": s_end,
        "total_completed_tanks_all_horizon": len(monitor.completed_tank_ids),
        "system_throughput_units": sys_completed_in_meas,
        "charter_reference_output_units": charter_ref,
        "abs_pct_error_vs_448_ref": sys_err_pct,
        "avg_system_cycle_time_meas_min": float(np.mean(meas_sys_cts)) if meas_sys_cts else np.nan,
        "min_system_cycle_time_meas_min": float(np.min(meas_sys_cts)) if meas_sys_cts else np.nan,
        "max_system_cycle_time_meas_min": float(np.max(meas_sys_cts)) if meas_sys_cts else np.nan,
        "avg_production_cycle_time_meas_min": float(np.mean(meas_prod_cts)) if meas_prod_cts else np.nan,
        "min_production_cycle_time_meas_min": float(np.min(meas_prod_cts)) if meas_prod_cts else np.nan,
        "max_production_cycle_time_meas_min": float(np.max(meas_prod_cts)) if meas_prod_cts else np.nan,
        "fully_observed_count": len(fully_obs_sys_cts),
        "avg_system_cycle_time_fully_observed_min": (
            float(np.mean(fully_obs_sys_cts)) if fully_obs_sys_cts else np.nan
        ),
        "avg_production_cycle_time_fully_observed_min": (
            float(np.mean(fully_obs_prod_cts)) if fully_obs_prod_cts else np.nan
        ),
        "avg_raw_material_inventory_wip": wip_averages.get("raw_material_inventory_wip", 0.0),
        "avg_warehouse_wip": wip_averages.get("warehouse_wip", 0.0),
        "avg_raw_material_area_wip": wip_averages.get("raw_material_area_wip", 0.0),
        "avg_welding_assembly_queue_wip": welding_assembly_queue_wip,
        "avg_testing_waiting_wip": wip_averages.get("testing_waiting_wip", 0.0),
        "avg_painting_line_wip": wip_averages.get("painting_line_wip", 0.0),
        "avg_total_in_process_wip": wip_averages.get("total_in_process_wip", 0.0),
        "avg_finished_goods_storage_wip": wip_averages.get("painted_tanks_storage_wip", 0.0),
        "crane_jobs_in_window": crane_mon.completed_measurement,
        "crane_busy_time_min": crane_mon.busy_time_in_window(w_end, s_end),
        "crane_utilization_pct": crane_mon.utilization_pct(w_end, s_end),
        "crane_avg_wait_min": float(np.mean(crane_waits)) if crane_waits else 0.0,
    }

    assumption_df = pd.DataFrame([a.__dict__ for a in config.build_assumption_log()])
    station_df = pd.DataFrame(station_rows)
    system_df = pd.DataFrame([system_summary])
    entity_df = pd.DataFrame(ent_rows)
    queue_df = pd.DataFrame(queue_rows)
    wip_df = pd.DataFrame(wip_rows)
    util_df = pd.DataFrame(util_rows)
    validation_df = pd.DataFrame(val_rows)

    run_summary = {
        "system": system_summary,
        "unresolved_data_gaps_count": int(len(data_pack.data_gaps)),
        "assumptions_count": int(len(assumption_df)),
        "validation": validation_df.replace({np.nan: None}).to_dict(orient="records"),
    }

    return SimulationOutputs(
        station_results=station_df,
        system_results=system_df,
        entity_log=entity_df,
        queue_statistics=queue_df,
        wip_statistics=wip_df,
        utilization_statistics=util_df,
        assumption_log=assumption_df,
        validation_comparison=validation_df,
        run_summary=run_summary,
    )


def export_outputs(outputs: SimulationOutputs, results_dir: Path) -> None:
    """Write all required CSV and JSON output artifacts to results_dir."""
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    outputs.station_results.to_csv(results_dir / "station_results.csv", index=False)
    outputs.system_results.to_csv(results_dir / "system_results.csv", index=False)
    outputs.entity_log.to_csv(results_dir / "entity_log.csv", index=False)
    outputs.queue_statistics.to_csv(results_dir / "queue_statistics.csv", index=False)
    outputs.wip_statistics.to_csv(results_dir / "wip_statistics.csv", index=False)
    outputs.utilization_statistics.to_csv(results_dir / "utilization_statistics.csv", index=False)
    outputs.assumption_log.to_csv(results_dir / "assumption_log.csv", index=False)
    outputs.validation_comparison.to_csv(results_dir / "validation_comparison.csv", index=False)

    # Separate validation & sanity tables (preventing calibration vs validation conflation)
    val_df = outputs.validation_comparison
    cap_cols = [
        "station_id",
        "paper_station_name",
        "route_status",
        "runtime_time_used_min",
        "runtime_time_basis",
        "theoretical_max_capacity_364h",
        "simpy_output",
    ]
    val_df[val_df["route_status"] == "ACTIVE_IN_NOMINAL_ROUTE"][cap_cols].to_csv(
        results_dir / "station_capacity_sanity_check.csv", index=False
    )
    val_df[val_df["actual_factory_output_table4"].notna()][
        [
            "station_id",
            "paper_station_name",
            "route_status",
            "simpy_output",
            "actual_factory_output_table4",
            "error_vs_table4_pct",
            "within_10pct_table4_target",
        ]
    ].to_csv(results_dir / "validation_actual_factory.csv", index=False)
    val_df[
        [
            "station_id",
            "paper_station_name",
            "route_status",
            "simpy_output",
            "flexsim_output_figure9",
            "flexsim_output_table5",
            "error_vs_figure9_pct",
            "error_vs_table5_pct",
        ]
    ].to_csv(results_dir / "validation_flexsim_benchmark.csv", index=False)

    with open(results_dir / "run_summary.json", "w", encoding="utf-8") as fh:
        json.dump(outputs.run_summary, fh, indent=2)
