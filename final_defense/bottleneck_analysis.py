"""Scientific bottleneck migration analysis and replay generator for IME310 Final Defense.

Uses the existing verified SimPy engine (`flp-simpy-baseline/simpy_baseline`) without
modifying any baseline input CSVs or overwriting `results/S0_baseline/`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
SIMPY_ROOT = REPO_ROOT / "flp-simpy-baseline"
MILP_COORDS = REPO_ROOT / "flp-milp-benchmark" / "outputs" / "coordinates" / "S1_Fixed_0m.csv"
DATA_DIR = SIMPY_ROOT / "data"
OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"
REPLAY_DIR = OUTPUT_DIR / "replays"

for p in (str(REPO_ROOT), str(SIMPY_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from final_defense.event_logger import EventLogger
from simpy_baseline.config import SimulationConfig
from simpy_baseline.data_loader import load_data_pack
from simpy_baseline.simulation import run_simulation

ACTIVE_SINGLE_STATIONS = [
    "fin_folding",
    "rib_welding",
    "assembly",
    "shot_blasting",
    "testing",
    "washing_mc",
    "furnace",
    "first_powder_coating",
    "chemical_treatment_1",
    "second_powder_coating",
    "chemical_treatment_2",
]
WELDING_POOL_STATIONS = ["welding_1", "welding_2", "welding_3"]

# Documented paper values (Fikry & Zamzam 2026)
PAPER_FIN_FOLDING_BASE_MIN = 53.38
PAPER_FIN_FOLDING_LASER_MIN = 39.03
PAPER_REDUCTION_MIN = PAPER_FIN_FOLDING_BASE_MIN - PAPER_FIN_FOLDING_LASER_MIN  # 14.35 min
OUR_BASELINE_FIN_FOLDING_MIN = 52.2
SENSITIVITY_FIN_FOLDING_MIN = round(OUR_BASELINE_FIN_FOLDING_MIN - PAPER_REDUCTION_MIN, 4)  # 37.85 min
OPERATING_MINUTES_PER_MONTH = 21840.0  # 364 h
TARGET_DEMAND_PER_MONTH = 530.0


def compute_nominal_capacities(
    data_pack: Any,
    station_overrides: dict[str, dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Compute nominal monthly capacity for every active station and parallel pool."""
    ov = station_overrides or {}
    caps: dict[str, dict[str, Any]] = {}

    svc_map = {
        str(r["station_id"]): float(r["runtime_time_provisional_min"])
        for _, r in data_pack.stations.iterrows()
    }
    cap_map = {
        str(r["station_id"]): int(r["provisional_capacity"])
        for _, r in data_pack.resources.iterrows()
    }

    for sid in ACTIVE_SINGLE_STATIONS:
        svc = float(ov.get(sid, {}).get("service_time_min", svc_map[sid]))
        c = int(ov.get(sid, {}).get("capacity", cap_map.get(sid, 1)))
        caps[sid] = {
            "station_id": sid,
            "resource_type": "single_station",
            "capacity_servers": c,
            "service_time_min": round(svc, 4),
            "nominal_capacity_per_month": round((OPERATING_MINUTES_PER_MONTH / svc) * c, 2),
        }

    pool_cap_sum = 0.0
    pool_servers = 0
    for wid in WELDING_POOL_STATIONS:
        svc = float(ov.get(wid, {}).get("service_time_min", svc_map[wid]))
        c = int(ov.get(wid, {}).get("capacity", cap_map.get(wid, 1)))
        w_cap = (OPERATING_MINUTES_PER_MONTH / svc) * c
        pool_cap_sum += w_cap
        pool_servers += c
        caps[wid] = {
            "station_id": wid,
            "resource_type": "parallel_pool_member",
            "capacity_servers": c,
            "service_time_min": round(svc, 4),
            "nominal_capacity_per_month": round(w_cap, 2),
        }

    caps["tank_welding_pool"] = {
        "station_id": "tank_welding_pool",
        "resource_type": "parallel_pool_total",
        "capacity_servers": pool_servers,
        "service_time_min": round(OPERATING_MINUTES_PER_MONTH / (pool_cap_sum / pool_servers), 4),
        "nominal_capacity_per_month": round(pool_cap_sum, 2),
    }
    return caps


def identify_bottleneck(
    station_df: pd.DataFrame,
    capacities: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Identify the active limiting resource from computed utilization, wait, and capacity."""
    # Evaluate single stations + aggregate welding pool (exclude individual pool members from competing directly)
    candidates: list[dict[str, Any]] = []
    for _, row in station_df.iterrows():
        sid = str(row["station_id"])
        if sid in WELDING_POOL_STATIONS or sid == "overhead_crane":
            continue
        if sid not in capacities:
            continue
        util = float(row.get("utilization_pct", 0.0))
        avg_wait = float(row.get("avg_wait_time_min", 0.0))
        nom_cap = float(capacities[sid]["nominal_capacity_per_month"])
        candidates.append(
            {
                "station_id": sid,
                "utilization_pct": round(util, 2),
                "avg_wait_time_min": round(avg_wait, 2),
                "nominal_capacity_per_month": nom_cap,
            }
        )

    # Sort primarily by lowest nominal capacity ceiling among heavily utilized stations,
    # breaking ties by highest utilization then highest average wait time.
    candidates.sort(key=lambda c: (-round(c["utilization_pct"], 1), c["nominal_capacity_per_month"], -c["avg_wait_time_min"]))
    top = candidates[0]
    ceiling_station = min(
        [capacities[s] for s in ACTIVE_SINGLE_STATIONS + ["tank_welding_pool"]],
        key=lambda x: x["nominal_capacity_per_month"],
    )
    return {
        "bottleneck_station": top["station_id"],
        "bottleneck_utilization_pct": top["utilization_pct"],
        "bottleneck_avg_wait_min": top["avg_wait_time_min"],
        "bottleneck_nominal_capacity": top["nominal_capacity_per_month"],
        "theoretical_ceiling_station": ceiling_station["station_id"],
        "theoretical_ceiling_per_month": ceiling_station["nominal_capacity_per_month"],
    }


def run_single_experiment(
    name: str,
    label: str,
    description: str,
    evidence_status: str,
    arrival_scenario: str = "unlimited_supply",
    transport_mode: str = "TABLE_A4",
    handling_speed_m_per_min: float = 40.0,
    crane_enabled: bool = False,
    station_overrides: dict[str, dict[str, Any]] | None = None,
    capture_replay: bool = False,
    replay_max_time: float = 2400.0,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Run one deterministic SimPy experiment and return structured KPIs (+ optional replay)."""
    raw_json = json.loads((DATA_DIR / "simulation_config.json").read_text(encoding="utf-8"))
    pack = load_data_pack(DATA_DIR)
    logger = EventLogger(max_time=replay_max_time) if capture_replay else None

    crane_links = (
        [("D4", "D5"), ("D5", "D6")] if crane_enabled else []
    )
    kwargs: dict[str, Any] = {
        "arrival_scenario": arrival_scenario,
        "transport_mode": transport_mode,
        "handling_speed_m_per_min": handling_speed_m_per_min,
        "crane_required_links": crane_links,
        "verbose_warnings": False,
        "event_logger": logger,
        "station_overrides": station_overrides or None,
    }
    if transport_mode == "MANHATTAN_PARAMETERIZED":
        kwargs["milp_coordinates_csv"] = MILP_COORDS

    cfg = SimulationConfig.from_json_config(
        raw_json=raw_json,
        data_dir=DATA_DIR,
        results_dir=OUTPUT_DIR / "_tmp",
        visualization_dir=OUTPUT_DIR / "_tmp",
        **kwargs,
    )
    res = run_simulation(config=cfg, data_pack=pack)
    sys_row = res.outputs.system_results.iloc[0].to_dict()
    st_df = res.outputs.station_results

    caps = compute_nominal_capacities(pack, station_overrides)
    bn = identify_bottleneck(st_df, caps)

    station_metrics: dict[str, dict[str, Any]] = {}
    for _, row in st_df.iterrows():
        sid = str(row["station_id"])
        station_metrics[sid] = {
            "completed_measurement": int(row.get("completed_measurement", 0)),
            "utilization_pct": round(float(row.get("utilization_pct", 0.0)), 2),
            "avg_wait_time_min": round(float(row.get("avg_wait_time_min", 0.0)), 2),
            "max_queue_len": int(row.get("max_queue_length", 0)) if "max_queue_length" in row else 0,
        }

    # Include crane info
    crane_util = station_metrics.get("overhead_crane", {}).get("utilization_pct", 0.0)
    crane_wait = station_metrics.get("overhead_crane", {}).get("avg_wait_time_min", 0.0)

    # Final WIP at horizon end
    final_wip = int(res.factory.monitor.wip["total_in_process_wip"].current_count)
    created_total = len(res.factory.monitor.entities)
    completed_total = len(res.factory.monitor.completed_tank_ids)

    summary: dict[str, Any] = {
        "intervention": name,
        "label": label,
        "description": description,
        "evidence_status": evidence_status,
        "arrival_scenario": arrival_scenario,
        "transport_mode": transport_mode,
        "handling_speed_m_per_min": handling_speed_m_per_min,
        "crane_enabled": crane_enabled,
        "fin_folding_time_min": caps["fin_folding"]["service_time_min"],
        "throughput_364h": int(sys_row["system_throughput_units"]),
        "total_completed_504h": completed_total,
        "total_created_504h": created_total,
        "avg_wip": round(float(sys_row["avg_total_in_process_wip"]), 4),
        "final_wip": final_wip,
        "avg_system_ct_min": round(float(sys_row["avg_system_cycle_time_meas_min"]), 2),
        "avg_prod_ct_min": round(float(sys_row["avg_production_cycle_time_meas_min"]), 2),
        "crane_utilization_pct": crane_util,
        "crane_avg_wait_min": crane_wait,
        "bottleneck_station": bn["bottleneck_station"],
        "bottleneck_utilization_pct": bn["bottleneck_utilization_pct"],
        "bottleneck_avg_wait_min": bn["bottleneck_avg_wait_min"],
        "bottleneck_nominal_capacity": bn["bottleneck_nominal_capacity"],
        "theoretical_ceiling_station": bn["theoretical_ceiling_station"],
        "theoretical_ceiling_per_month": bn["theoretical_ceiling_per_month"],
        "station_metrics": station_metrics,
        "capacities": caps,
        "station_overrides": station_overrides or {},
    }

    replay_payload: dict[str, Any] | None = None
    if logger is not None:
        replay_payload = {
            "meta": {
                "intervention": name,
                "label": label,
                "description": description,
                "evidence_status": evidence_status,
                "replay_max_time": replay_max_time,
                "event_count": len(logger.events),
                "source": "PRECOMPUTED_SIMPY_RUN",
            },
            "summary": {k: v for k, v in summary.items() if k != "capacities"},
            "capacities": {
                k: {
                    "capacity_servers": v["capacity_servers"],
                    "service_time_min": v["service_time_min"],
                    "nominal_capacity_per_month": v["nominal_capacity_per_month"],
                }
                for k, v in caps.items()
            },
            "events": logger.to_list(),
        }

    return summary, replay_payload


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPLAY_DIR.mkdir(parents=True, exist_ok=True)

    pack = load_data_pack(DATA_DIR)
    base_caps = compute_nominal_capacities(pack)
    pd.DataFrame(list(base_caps.values())).to_csv(OUTPUT_DIR / "station_capacity_analysis.csv", index=False)

    experiments: list[dict[str, Any]] = []
    replay_specs = [
        {
            "name": "baseline",
            "label": "Baseline (Table 4: 52.2 min)",
            "description": "Verified deterministic S0 baseline with unlimited raw material supply.",
            "evidence_status": "VERIFIED_BASELINE",
            "capture_replay": True,
        },
        {
            "name": "handling_slow_10",
            "label": "Slow Handling (10 m/min, S1 Layout)",
            "description": "Centroid-based Manhattan transport on MILP S1 layout at 10 m/min.",
            "evidence_status": "CONTROLLED_EXPERIMENT",
            "transport_mode": "MANHATTAN_PARAMETERIZED",
            "handling_speed_m_per_min": 10.0,
            "capture_replay": True,
        },
        {
            "name": "handling_fast_40",
            "label": "Fast Handling (40 m/min, S1 Layout)",
            "description": "Centroid-based Manhattan transport on MILP S1 layout at 40 m/min.",
            "evidence_status": "CONTROLLED_EXPERIMENT",
            "transport_mode": "MANHATTAN_PARAMETERIZED",
            "handling_speed_m_per_min": 40.0,
            "capture_replay": True,
        },
        {
            "name": "demand_stress_530",
            "label": "Demand Stress (530 tanks/mo)",
            "description": "Baseline line fed at charter demand (41.21 min interarrival; rho = 1.267).",
            "evidence_status": "DEMAND_STRESS_EXPERIMENT",
            "arrival_scenario": "charter_530_per_month",
            "capture_replay": True,
        },
        {
            "name": "laser_paper_39_03",
            "label": "Laser Cutting Upgrade (39.03 min)",
            "description": "Paper's proposed final Fin Folding time (39.03 min). All other inputs fixed.",
            "evidence_status": "PAPER_PROPOSED_INTERVENTION",
            "station_overrides": {"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}},
            "capture_replay": True,
        },
        {
            "name": "laser_sensitivity_delta",
            "label": "Laser Sensitivity (52.2 - 14.35 = 37.85 min)",
            "description": "Applies the paper's 14.35 min reduction to our 52.2 min baseline.",
            "evidence_status": "SENSITIVITY_ANALYSIS",
            "station_overrides": {"fin_folding": {"service_time_min": SENSITIVITY_FIN_FOLDING_MIN}},
            "capture_replay": False,
        },
    ]

    for spec in replay_specs:
        summary, replay = run_single_experiment(**spec)
        experiments.append(summary)
        if replay is not None:
            (REPLAY_DIR / f"{spec['name']}.json").write_text(
                json.dumps(replay, separators=(",", ":")), encoding="utf-8"
            )

    # Sequential capacity improvement path starting from paper's 39.03 min laser upgrade
    current_overrides: dict[str, dict[str, Any]] = {
        "fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}
    }
    for step_idx in range(1, 4):
        last_bn = experiments[-1]["bottleneck_station"] if step_idx > 1 else next(
            e["bottleneck_station"] for e in experiments if e["intervention"] == "laser_paper_39_03"
        )
        if last_bn == "tank_welding_pool":
            # Hypothetically add capacity to welding_1 (slowest member) to expand the pool
            w1_cap = int(current_overrides.get("welding_1", {}).get("capacity", 1))
            current_overrides["welding_1"] = {**current_overrides.get("welding_1", {}), "capacity": w1_cap + 1}
            target_label = "Welding Pool (+1 welder on welding_1)"
        else:
            prev_cap = int(current_overrides.get(last_bn, {}).get("capacity", 1))
            current_overrides[last_bn] = {**current_overrides.get(last_bn, {}), "capacity": prev_cap + 1}
            target_label = f"{last_bn} (cap {prev_cap} → {prev_cap + 1})"

        summary, replay = run_single_experiment(
            name=f"seq_step_{step_idx}_{last_bn}",
            label=f"Follow Bottleneck #{step_idx}: {target_label}",
            description=f"Hypothetical capacity expansion (+1 server) at computed bottleneck '{last_bn}' after laser upgrade.",
            evidence_status="HYPOTHETICAL_CAPACITY_EXPANSION",
            station_overrides=json.loads(json.dumps(current_overrides)),
            capture_replay=(step_idx == 1),
        )
        experiments.append(summary)
        if replay is not None:
            (REPLAY_DIR / f"seq_step_1.json").write_text(
                json.dumps(replay, separators=(",", ":")), encoding="utf-8"
            )

    # Save JSON and compact CSV
    (OUTPUT_DIR / "bottleneck_migration_results.json").write_text(
        json.dumps(experiments, indent=2), encoding="utf-8"
    )
    csv_rows = [
        {
            k: v
            for k, v in e.items()
            if k not in ("station_metrics", "capacities", "station_overrides")
        }
        for e in experiments
    ]
    pd.DataFrame(csv_rows).to_csv(OUTPUT_DIR / "bottleneck_migration_results.csv", index=False)

    print("Bottleneck Migration Analysis Complete:")
    print("-" * 92)
    print(f"{'Intervention':<32} {'Out/364h':>9} {'Avg WIP':>9} {'Avg CT':>9} {'Bottleneck':<22} {'Util %':>7}")
    print("-" * 92)
    for e in experiments:
        print(
            f"{e['intervention']:<32} {e['throughput_364h']:>9d} {e['avg_wip']:>9.2f} "
            f"{e['avg_prod_ct_min']:>9.1f} {e['bottleneck_station']:<22} {e['bottleneck_utilization_pct']:>6.1f}%"
        )


if __name__ == "__main__":
    main()
