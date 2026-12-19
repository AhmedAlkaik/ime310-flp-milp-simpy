"""Reproducible IME310 Research Extension: Laser Cutting Investment & Bottleneck Migration.

Reuses the verified `flp-simpy-baseline/simpy_baseline` engine directly without
modifying baseline CSV inputs or any 3D/frontend components.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SIMPY_ROOT = REPO_ROOT / "flp-simpy-baseline"
DATA_DIR = SIMPY_ROOT / "data"
OUT_DIR = Path(__file__).resolve().parent / "outputs"
TMP_DIR = OUT_DIR / "_tmp"

for p in (str(REPO_ROOT), str(SIMPY_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from final_defense.event_logger import EventLogger
from simpy_baseline.config import SimulationConfig
from simpy_baseline.data_loader import load_data_pack
from simpy_baseline.simulation import run_simulation

# ---------------------------------------------------------------------------
# Authoritative constants from paper (DOI: 10.3390/asi9070156) & model
# ---------------------------------------------------------------------------
OPERATING_HOURS_PER_MONTH = 364.0
OPERATING_MINUTES_PER_MONTH = 21840.0  # 2 shifts/day * 7 h/shift * 26 days * 60 min/h
WARMUP_HOURS = 140.0
WARMUP_MINUTES = 8400.0  # 10 days * 14 h/day * 60 min/h
TOTAL_MINUTES = WARMUP_MINUTES + OPERATING_MINUTES_PER_MONTH  # 30240 min (504 h)

PAPER_REPORTED_FINISHED_TANKS = 534
PAPER_REPORTED_RIB_WELDING_UNITS = 541
PAPER_REPORTED_FIN_FOLDING_UNITS = 541
PAPER_REPORTED_SPOT_WELDING_UNITS = 541
PAPER_INVESTMENT_USD = 1_525_000.0
PAPER_PROJECTED_ANNUAL_REVENUE_USD = 451_200.0

PAPER_FIN_FOLDING_ACTIVITY_BASE_MIN = 53.38
PAPER_FIN_FOLDING_MANUAL_CUT_MIN = 22.5
PAPER_FIN_FOLDING_AUTO_LASER_MIN = 8.19
PAPER_FIN_FOLDING_LASER_MIN = 39.03
PROJECT_BASELINE_FIN_FOLDING_MIN = 52.2
DELTA_SENSITIVITY_FIN_FOLDING_MIN = round(
    PROJECT_BASELINE_FIN_FOLDING_MIN - (PAPER_FIN_FOLDING_ACTIVITY_BASE_MIN - PAPER_FIN_FOLDING_LASER_MIN),
    4,
)  # 37.85 min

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

SENSITIVITY_TIMES_MIN = [60.0, 53.38, 52.2, 50.1, 48.0, 46.2, 45.0, 42.0, 39.03, 37.85, 35.0, 30.0]


# ---------------------------------------------------------------------------
# Analytical capacity model
# ---------------------------------------------------------------------------
def compute_station_capacities(
    data_pack: Any,
    station_overrides: dict[str, dict[str, Any]] | None = None,
    operating_minutes: float = OPERATING_MINUTES_PER_MONTH,
) -> list[dict[str, Any]]:
    """Compute nominal monthly capacity for every mandatory single station and the welding pool."""
    ov = station_overrides or {}
    svc_map = {
        str(r["station_id"]): float(r["runtime_time_provisional_min"])
        for _, r in data_pack.stations.iterrows()
    }
    cap_map = {
        str(r["station_id"]): int(r["provisional_capacity"])
        for _, r in data_pack.resources.iterrows()
    }

    rows: list[dict[str, Any]] = []
    for sid in ACTIVE_SINGLE_STATIONS:
        svc = float(ov.get(sid, {}).get("service_time_min", svc_map[sid]))
        m = int(ov.get(sid, {}).get("capacity", cap_map.get(sid, 1)))
        rows.append(
            {
                "station_id": sid,
                "resource_type": "single_station",
                "servers": m,
                "operating_minutes": operating_minutes,
                "service_time_min": round(svc, 4),
                "nominal_capacity": round((m * operating_minutes) / svc, 2),
            }
        )

    pool_cap = 0.0
    pool_servers = 0
    for wid in WELDING_POOL_STATIONS:
        svc = float(ov.get(wid, {}).get("service_time_min", svc_map[wid]))
        m = int(ov.get(wid, {}).get("capacity", cap_map.get(wid, 1)))
        c = (m * operating_minutes) / svc
        pool_cap += c
        pool_servers += m
        rows.append(
            {
                "station_id": wid,
                "resource_type": "parallel_pool_member",
                "servers": m,
                "operating_minutes": operating_minutes,
                "service_time_min": round(svc, 4),
                "nominal_capacity": round(c, 2),
            }
        )

    rows.append(
        {
            "station_id": "tank_welding_pool",
            "resource_type": "heterogeneous_pool_total",
            "servers": pool_servers,
            "operating_minutes": operating_minutes,
            "service_time_min": round(operating_minutes / (pool_cap / pool_servers), 4),
            "nominal_capacity": round(pool_cap, 2),
        }
    )
    return rows


def line_nominal_ceiling(capacity_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the minimum effective nominal capacity across mandatory operations (excluding pool members)."""
    mandatory = [r for r in capacity_rows if r["resource_type"] != "parallel_pool_member"]
    return min(mandatory, key=lambda r: r["nominal_capacity"])


# ---------------------------------------------------------------------------
# Simulation execution helper
# ---------------------------------------------------------------------------
def build_config(
    raw_json: dict[str, Any],
    arrival_scenario: str = "unlimited_supply",
    station_overrides: dict[str, dict[str, Any]] | None = None,
    warmup_minutes: float | None = None,
    measurement_minutes: float | None = None,
    event_logger: EventLogger | None = None,
) -> SimulationConfig:
    """Create a SimulationConfig from baseline JSON with explicit controlled overrides."""
    rj = json.loads(json.dumps(raw_json))
    if warmup_minutes is not None:
        rj["warmup"]["warmup_minutes"] = float(warmup_minutes)
        rj["warmup"]["warmup_operating_hours"] = float(warmup_minutes) / 60.0
    if measurement_minutes is not None:
        rj["run_horizon"]["measurement_minutes"] = float(measurement_minutes)
        rj["run_horizon"]["measurement_operating_hours"] = float(measurement_minutes) / 60.0
        total_m = float(rj["warmup"]["warmup_minutes"]) + float(measurement_minutes)
        rj["run_horizon"]["total_minutes"] = total_m
        rj["run_horizon"]["total_operating_hours"] = total_m / 60.0

    return SimulationConfig.from_json_config(
        raw_json=rj,
        data_dir=DATA_DIR,
        results_dir=TMP_DIR,
        visualization_dir=TMP_DIR,
        arrival_scenario=arrival_scenario,
        transport_mode="TABLE_A4",
        handling_speed_m_per_min=40.0,
        crane_required_links=[],
        verbose_warnings=False,
        event_logger=event_logger,
        station_overrides=station_overrides or None,
    )


def run_sim_metrics(
    name: str,
    raw_json: dict[str, Any],
    data_pack: Any,
    arrival_scenario: str = "unlimited_supply",
    station_overrides: dict[str, dict[str, Any]] | None = None,
    warmup_minutes: float | None = None,
    measurement_minutes: float | None = None,
    capture_queue_ts: bool = False,
) -> dict[str, Any]:
    """Run one deterministic SimPy experiment and extract rich scientific metrics."""
    logger = EventLogger(max_time=TOTAL_MINUTES) if capture_queue_ts else None
    cfg = build_config(
        raw_json=raw_json,
        arrival_scenario=arrival_scenario,
        station_overrides=station_overrides,
        warmup_minutes=warmup_minutes,
        measurement_minutes=measurement_minutes,
        event_logger=logger,
    )
    res = run_simulation(config=cfg, data_pack=data_pack)
    sys_row = res.outputs.system_results.iloc[0].to_dict()
    st_df = res.outputs.station_results

    eff_meas_min = float(measurement_minutes) if measurement_minutes is not None else OPERATING_MINUTES_PER_MONTH
    eff_warm_min = float(warmup_minutes) if warmup_minutes is not None else WARMUP_MINUTES
    cap_rows = compute_station_capacities(data_pack, station_overrides, operating_minutes=eff_meas_min)
    cap_map = {r["station_id"]: r for r in cap_rows}
    ceiling = line_nominal_ceiling(cap_rows)

    station_metrics: dict[str, dict[str, Any]] = {}
    for _, row in st_df.iterrows():
        sid = str(row["station_id"])
        station_metrics[sid] = {
            "completed_measurement": int(row.get("completed_measurement", 0)),
            "utilization_pct": round(float(row.get("utilization_pct", 0.0)), 4),
            "avg_wait_time_min": round(float(row.get("avg_wait_time_min", 0.0)), 4),
            "avg_queue_length": round(float(row.get("avg_queue_length", 0.0)), 4),
            "max_queue_length": int(row.get("max_queue_length", 0)) if "max_queue_length" in row else 0,
        }

    final_wip = int(res.factory.monitor.wip["total_in_process_wip"].current_count)
    created_total = len(res.factory.monitor.entities)
    completed_total = len(res.factory.monitor.completed_tank_ids)

    queue_ts: list[dict[str, Any]] = []
    if logger is not None:
        queue_ts = extract_queue_timeseries(logger.to_list(), bin_minutes=600.0, max_time=eff_warm_min + eff_meas_min)

    return {
        "name": name,
        "arrival_scenario": arrival_scenario,
        "warmup_hours": round(eff_warm_min / 60.0, 2),
        "measurement_hours": round(eff_meas_min / 60.0, 2),
        "total_hours": round((eff_warm_min + eff_meas_min) / 60.0, 2),
        "fin_folding_time_min": cap_map["fin_folding"]["service_time_min"],
        "fin_folding_nominal_cap": cap_map["fin_folding"]["nominal_capacity"],
        "throughput_meas": int(sys_row["system_throughput_units"]),
        "total_completed": completed_total,
        "total_created": created_total,
        "final_wip": final_wip,
        "entity_conservation_ok": (created_total == completed_total + final_wip),
        "avg_wip": round(float(sys_row["avg_total_in_process_wip"]), 4),
        "avg_system_ct_min": round(float(sys_row["avg_system_cycle_time_meas_min"]), 2),
        "avg_prod_ct_min": round(float(sys_row["avg_production_cycle_time_meas_min"]), 2),
        "analytical_ceiling_station": ceiling["station_id"],
        "analytical_ceiling_cap": ceiling["nominal_capacity"],
        "station_metrics": station_metrics,
        "station_overrides": station_overrides or {},
        "queue_timeseries": queue_ts,
    }


def extract_queue_timeseries(
    events: list[dict[str, Any]],
    bin_minutes: float = 600.0,
    max_time: float = TOTAL_MINUTES,
) -> list[dict[str, Any]]:
    """Reconstruct instantaneous queue lengths at regular time bins from event log."""
    tracked = ["fin_folding", "rib_welding", "shot_blasting", "assembly", "tank_welding_pool"]
    queues: dict[str, set[int]] = {s: set() for s in tracked}
    rows: list[dict[str, Any]] = []
    next_sample = 0.0

    for ev in events:
        t = float(ev.get("t", 0.0))
        while next_sample <= t and next_sample <= max_time:
            rows.append(
                {
                    "time_min": round(next_sample, 1),
                    "time_hours": round(next_sample / 60.0, 2),
                    **{s: len(queues[s]) for s in tracked},
                }
            )
            next_sample += bin_minutes

        etype = ev.get("type")
        st = ev.get("station")
        eid = ev.get("id")
        if eid is None:
            continue
        if etype == "queue_enter" and st in queues:
            queues[st].add(int(eid))
        elif etype == "processing_start":
            q_key = (ev.get("extra") or {}).get("pool") or st
            if q_key in queues:
                queues[q_key].discard(int(eid))

    while next_sample <= max_time:
        rows.append(
            {
                "time_min": round(next_sample, 1),
                "time_hours": round(next_sample / 60.0, 2),
                **{s: len(queues[s]) for s in tracked},
            }
        )
        next_sample += bin_minutes
    return rows


# ---------------------------------------------------------------------------
# Improved perturbation-based bottleneck diagnosis
# ---------------------------------------------------------------------------
def diagnose_bottleneck_by_perturbation(
    ref_metrics: dict[str, Any],
    raw_json: dict[str, Any],
    data_pack: Any,
    base_overrides: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Diagnose system constraints using controlled +1 server capacity perturbations."""
    ref_out = ref_metrics["throughput_meas"]
    ov_base = json.loads(json.dumps(base_overrides or {}))

    candidates = [
        ("fin_folding", {"fin_folding": {"capacity": int(ov_base.get("fin_folding", {}).get("capacity", 1)) + 1}}),
        ("rib_welding", {"rib_welding": {"capacity": int(ov_base.get("rib_welding", {}).get("capacity", 1)) + 1}}),
        ("shot_blasting", {"shot_blasting": {"capacity": int(ov_base.get("shot_blasting", {}).get("capacity", 1)) + 1}}),
        ("assembly", {"assembly": {"capacity": int(ov_base.get("assembly", {}).get("capacity", 1)) + 1}}),
        ("testing", {"testing": {"capacity": int(ov_base.get("testing", {}).get("capacity", 1)) + 1}}),
        ("tank_welding_pool_w1", {"welding_1": {"capacity": int(ov_base.get("welding_1", {}).get("capacity", 1)) + 1}}),
        ("tank_welding_pool_w3", {"welding_3": {"capacity": int(ov_base.get("welding_3", {}).get("capacity", 1)) + 1}}),
    ]

    perturbation_results: list[dict[str, Any]] = []
    for label, delta_ov in candidates:
        test_ov = json.loads(json.dumps(ov_base))
        for sid, vals in delta_ov.items():
            test_ov[sid] = {**test_ov.get(sid, {}), **vals}

        m = run_sim_metrics(
            name=f"perturb_{label}",
            raw_json=raw_json,
            data_pack=data_pack,
            arrival_scenario=ref_metrics["arrival_scenario"],
            station_overrides=test_ov,
        )
        delta_t = m["throughput_meas"] - ref_out
        sm_key = "tank_welding_pool" if label.startswith("tank_welding_pool") else label
        util = ref_metrics["station_metrics"].get(sm_key, {}).get("utilization_pct", 0.0)
        wait = ref_metrics["station_metrics"].get(sm_key, {}).get("avg_wait_time_min", 0.0)

        if ref_metrics["arrival_scenario"] != "unlimited_supply" and delta_t == 0 and ref_out <= 530:
            classification = "DEMAND_LIMITED"
        elif delta_t >= 2:
            classification = "CONFIRMED_SYSTEM_CONSTRAINT"
        elif util >= 95.0 and delta_t <= 1:
            classification = "HIGHLY_UTILIZED_NON_LIMITING"
        else:
            classification = "NON_LIMITING"

        perturbation_results.append(
            {
                "candidate": label,
                "reference_throughput": ref_out,
                "perturbed_throughput": m["throughput_meas"],
                "delta_throughput": delta_t,
                "reference_utilization_pct": round(util, 2),
                "reference_avg_wait_min": round(wait, 2),
                "classification": classification,
            }
        )

    confirmed = [r for r in perturbation_results if r["classification"] == "CONFIRMED_SYSTEM_CONSTRAINT"]
    if len(confirmed) == 1:
        primary = confirmed[0]["candidate"]
        diagnosis_type = "CONFIRMED_SYSTEM_CONSTRAINT"
    elif len(confirmed) > 1:
        confirmed_sorted = sorted(confirmed, key=lambda r: (-r["delta_throughput"], -r["reference_utilization_pct"]))
        primary = confirmed_sorted[0]["candidate"]
        diagnosis_type = "CO_CONSTRAINING" if confirmed_sorted[0]["delta_throughput"] == confirmed_sorted[1]["delta_throughput"] else "CONFIRMED_SYSTEM_CONSTRAINT"
    else:
        primary = "NONE_OR_DEMAND_LIMITED"
        diagnosis_type = "DEMAND_LIMITED" if ref_metrics["arrival_scenario"] != "unlimited_supply" else "INCONCLUSIVE"

    return {
        "primary_constraint": primary,
        "diagnosis_type": diagnosis_type,
        "perturbations": perturbation_results,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    raw_json = json.loads((DATA_DIR / "simulation_config.json").read_text(encoding="utf-8"))
    data_pack = load_data_pack(DATA_DIR)

    # 1. Analytical station capacity table (before vs after laser)
    caps_before = compute_station_capacities(data_pack, None)
    caps_after = compute_station_capacities(data_pack, {"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}})
    after_map = {r["station_id"]: r for r in caps_after}
    cap_compare = []
    for r in caps_before:
        sid = r["station_id"]
        a = after_map[sid]
        cap_compare.append(
            {
                "station_id": sid,
                "resource_type": r["resource_type"],
                "servers": r["servers"],
                "service_time_before_min": r["service_time_min"],
                "nominal_cap_before": r["nominal_capacity"],
                "service_time_after_laser_min": a["service_time_min"],
                "nominal_cap_after_laser": a["nominal_capacity"],
                "delta_capacity": round(a["nominal_capacity"] - r["nominal_capacity"], 2),
            }
        )
    pd.DataFrame(cap_compare).to_csv(OUT_DIR / "station_capacity_before_after.csv", index=False)

    # 2. Main controlled experiments (A, B, C, D, E + baseline discrepancy sensitivities)
    exp_a = run_sim_metrics("exp_a_baseline_52_2", raw_json, data_pack, capture_queue_ts=True)
    exp_b = run_sim_metrics(
        "exp_b_laser_39_03",
        raw_json,
        data_pack,
        station_overrides={"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}},
        capture_queue_ts=True,
    )
    exp_c = run_sim_metrics(
        "exp_c_rib_welding_x2",
        raw_json,
        data_pack,
        station_overrides={
            "fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN},
            "rib_welding": {"capacity": 2},
        },
        capture_queue_ts=True,
    )
    exp_d = run_sim_metrics(
        "exp_d_shot_blasting_x2",
        raw_json,
        data_pack,
        station_overrides={
            "fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN},
            "rib_welding": {"capacity": 2},
            "shot_blasting": {"capacity": 2},
        },
        capture_queue_ts=True,
    )
    exp_e = run_sim_metrics(
        "exp_e_welding_pool_plus_w1",
        raw_json,
        data_pack,
        station_overrides={
            "fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN},
            "rib_welding": {"capacity": 2},
            "shot_blasting": {"capacity": 2},
            "welding_1": {"capacity": 2},
        },
    )

    exp_paper_base = run_sim_metrics(
        "sensitivity_paper_base_53_38",
        raw_json,
        data_pack,
        station_overrides={"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_ACTIVITY_BASE_MIN}},
    )
    exp_delta_37_85 = run_sim_metrics(
        "sensitivity_delta_37_85",
        raw_json,
        data_pack,
        station_overrides={"fin_folding": {"service_time_min": DELTA_SENSITIVITY_FIN_FOLDING_MIN}},
    )

    # Demand/release policy comparison (unlimited vs charter 530/mo)
    exp_base_530 = run_sim_metrics(
        "policy_baseline_530",
        raw_json,
        data_pack,
        arrival_scenario="charter_530_per_month",
    )
    exp_laser_530 = run_sim_metrics(
        "policy_laser_530",
        raw_json,
        data_pack,
        arrival_scenario="charter_530_per_month",
        station_overrides={"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}},
    )

    # Warm-up convention sensitivity (0 h warm-up vs 140 h warm-up, both 364 h measurement)
    exp_laser_no_warmup = run_sim_metrics(
        "warmup_0h_laser_364h",
        raw_json,
        data_pack,
        station_overrides={"fin_folding": {"service_time_min": PAPER_FIN_FOLDING_LASER_MIN}},
        warmup_minutes=0.0,
        measurement_minutes=OPERATING_MINUTES_PER_MONTH,
    )

    # Save queue time-series for A and B
    pd.DataFrame(exp_a["queue_timeseries"]).to_csv(OUT_DIR / "queue_timeseries_exp_a_baseline.csv", index=False)
    pd.DataFrame(exp_b["queue_timeseries"]).to_csv(OUT_DIR / "queue_timeseries_exp_b_laser.csv", index=False)

    # 3. Perturbation-based bottleneck diagnosis at A, B, C, D
    diag_a = diagnose_bottleneck_by_perturbation(exp_a, raw_json, data_pack, None)
    diag_b = diagnose_bottleneck_by_perturbation(exp_b, raw_json, data_pack, exp_b["station_overrides"])
    diag_c = diagnose_bottleneck_by_perturbation(exp_c, raw_json, data_pack, exp_c["station_overrides"])
    diag_d = diagnose_bottleneck_by_perturbation(exp_d, raw_json, data_pack, exp_d["station_overrides"])

    perturb_all = []
    for stage, d in [("exp_a_baseline", diag_a), ("exp_b_laser", diag_b), ("exp_c_rib_x2", diag_c), ("exp_d_shot_x2", diag_d)]:
        for p in d["perturbations"]:
            perturb_all.append({"stage": stage, "primary_constraint": d["primary_constraint"], "diagnosis_type": d["diagnosis_type"], **p})
    pd.DataFrame(perturb_all).to_csv(OUT_DIR / "bottleneck_perturbations.csv", index=False)

    # 4. Fin Folding processing-time sensitivity sweep
    sweep_rows = []
    for t_min in SENSITIVITY_TIMES_MIN:
        m = run_sim_metrics(
            name=f"sweep_ff_{t_min}",
            raw_json=raw_json,
            data_pack=data_pack,
            station_overrides={"fin_folding": {"service_time_min": t_min}},
        )
        sm = m["station_metrics"]
        sweep_rows.append(
            {
                "fin_folding_time_min": t_min,
                "fin_folding_nominal_cap": m["fin_folding_nominal_cap"],
                "throughput_364h": m["throughput_meas"],
                "analytical_ceiling_station": m["analytical_ceiling_station"],
                "analytical_ceiling_cap": m["analytical_ceiling_cap"],
                "fin_folding_util_pct": sm.get("fin_folding", {}).get("utilization_pct", 0.0),
                "rib_welding_util_pct": sm.get("rib_welding", {}).get("utilization_pct", 0.0),
                "shot_blasting_util_pct": sm.get("shot_blasting", {}).get("utilization_pct", 0.0),
                "avg_wip": m["avg_wip"],
                "final_wip": m["final_wip"],
                "avg_prod_ct_min": m["avg_prod_ct_min"],
            }
        )
    pd.DataFrame(sweep_rows).to_csv(OUT_DIR / "fin_folding_sensitivity_sweep.csv", index=False)

    # 5. Summary JSON & CSV of main experiments (without huge queue_timeseries arrays)
    all_exps = [
        exp_a, exp_b, exp_c, exp_d, exp_e,
        exp_paper_base, exp_delta_37_85,
        exp_base_530, exp_laser_530, exp_laser_no_warmup,
    ]
    compact_exps = []
    for e in all_exps:
        c = {k: v for k, v in e.items() if k not in ("queue_timeseries", "station_metrics")}
        compact_exps.append(c)
    pd.DataFrame(compact_exps).to_csv(OUT_DIR / "experiment_summary.csv", index=False)

    # Station-level completion counts for main experiments
    comp_rows = []
    for e in (exp_a, exp_b, exp_c, exp_d, exp_e):
        for sid, sm in e["station_metrics"].items():
            comp_rows.append({"experiment": e["name"], "station_id": sid, **sm})
    pd.DataFrame(comp_rows).to_csv(OUT_DIR / "station_completion_counts.csv", index=False)

    # 6. Investment implication metrics
    base_out = exp_a["throughput_meas"]
    laser_out = exp_b["throughput_meas"]
    abs_gain = laser_out - base_out
    pct_gain = (abs_gain / base_out) * 100.0
    gap_to_paper = PAPER_REPORTED_FINISHED_TANKS - laser_out
    shortfall_pct = (gap_to_paper / PAPER_REPORTED_FINISHED_TANKS) * 100.0
    implied_rib_t_for_541 = OPERATING_MINUTES_PER_MONTH / PAPER_REPORTED_RIB_WELDING_UNITS
    implied_sb_t_for_534 = OPERATING_MINUTES_PER_MONTH / PAPER_REPORTED_FINISHED_TANKS

    full_payload = {
        "paper_reference": {
            "doi": "10.3390/asi9070156",
            "reported_finished_tanks": PAPER_REPORTED_FINISHED_TANKS,
            "reported_rib_welding_units": PAPER_REPORTED_RIB_WELDING_UNITS,
            "reported_fin_folding_units": PAPER_REPORTED_FIN_FOLDING_UNITS,
            "reported_spot_welding_units": PAPER_REPORTED_SPOT_WELDING_UNITS,
            "machine_cost_usd_excl_install": PAPER_INVESTMENT_USD,
            "projected_annual_revenue_usd": PAPER_PROJECTED_ANNUAL_REVENUE_USD,
            "implied_rib_welding_min_per_unit_for_541": round(implied_rib_t_for_541, 2),
            "implied_shot_blasting_min_per_unit_for_534": round(implied_sb_t_for_534, 2),
        },
        "investment_comparison": {
            "baseline_throughput_364h": base_out,
            "laser_only_throughput_364h": laser_out,
            "absolute_gain_units_per_month": abs_gain,
            "percentage_gain_pct": round(pct_gain, 2),
            "annualized_additional_units_12mo": abs_gain * 12,
            "gap_to_paper_534_units": gap_to_paper,
            "shortfall_vs_paper_pct": round(shortfall_pct, 2),
            "after_rib_x2_throughput_364h": exp_c["throughput_meas"],
            "after_shot_blasting_x2_throughput_364h": exp_d["throughput_meas"],
            "after_welding_w1_x2_throughput_364h": exp_e["throughput_meas"],
        },
        "diagnoses": {
            "exp_a_baseline": diag_a,
            "exp_b_laser": diag_b,
            "exp_c_rib_x2": diag_c,
            "exp_d_shot_x2": diag_d,
        },
        "experiments": [{k: v for k, v in e.items() if k != "queue_timeseries"} for e in all_exps],
        "sensitivity_sweep": sweep_rows,
        "station_capacity_before_after": cap_compare,
    }
    (OUT_DIR / "analysis_results.json").write_text(json.dumps(full_payload, indent=2), encoding="utf-8")

    print("=== Laser Investment Analysis Complete ===")
    print(f"Baseline (52.2 min):          {base_out} tanks/364h | Constraint: {diag_a['primary_constraint']}")
    print(f"Laser-only (39.03 min):       {laser_out} tanks/364h (+{abs_gain}, +{pct_gain:.2f}%) | Constraint: {diag_b['primary_constraint']}")
    print(f"Gap to paper 534 tanks:       {gap_to_paper} tanks ({shortfall_pct:.2f}% shortfall)")
    print(f"Rib Welding x2:               {exp_c['throughput_meas']} tanks/364h | Constraint: {diag_c['primary_constraint']}")
    print(f"Shot Blasting x2:             {exp_d['throughput_meas']} tanks/364h | Constraint: {diag_d['primary_constraint']}")
    print(f"Welding Pool (+w1 server):    {exp_e['throughput_meas']} tanks/364h")
    print(f"Implied Rib time for 541:     {implied_rib_t_for_541:.2f} min/unit (vs 50.1 min Table 4)")


if __name__ == "__main__":
    main()
