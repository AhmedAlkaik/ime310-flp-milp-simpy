"""Exact continuous Mixed-Integer Linear Programming (MILP) FLP formulation."""

from __future__ import annotations

import time
from itertools import combinations
from typing import Any

import pandas as pd
import pulp


def _add_variable(
    prob: pulp.LpProblem,
    name: str,
    low_bound: float | None = None,
    up_bound: float | None = None,
    cat: str = pulp.LpContinuous,
) -> pulp.LpVariable:
    """Create a PuLP decision variable across both PuLP 4.x and PuLP 2.x/3.x."""
    if hasattr(prob, "add_variable"):
        return prob.add_variable(name, lowBound=low_bound, upBound=up_bound, cat=cat)
    return pulp.LpVariable(name, lowBound=low_bound, upBound=up_bound, cat=cat)


def solve_flp_milp(
    departments_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    geometry: dict[str, Any],
    allow_rotation: bool = False,
    clearance_m: float = 0.0,
    time_limit_s: int = 180,
) -> dict[str, Any]:
    """Solve the continuous unequal-area facility layout problem via PuLP + HiGHS.

    Args:
        departments_df: DataFrame with id, app_id, name, width_m, height_m.
        edges_df: DataFrame with from_id, to_id, effective_weight_le_per_m.
        geometry: Dict parsed from aisles.json containing factory and T-aisle bounds.
        allow_rotation: If True, permit 90-degree rotation per department.
        clearance_m: Minimum pairwise gap (meters) enforced between departments.
        time_limit_s: HiGHS solver wall-clock time limit in seconds.

    Returns:
        Dictionary containing solver status, optimal TMHC, solve time,
        optimal department coordinates DataFrame, and per-link TMHC breakdown.
    """
    W = float(geometry["factory"]["width_m"])
    H = float(geometry["factory"]["height_m"])
    X_V = float(geometry["vertical_aisle"]["x"])
    W_V = float(geometry["vertical_aisle"]["width"])
    Y_T = float(geometry["horizontal_aisle"]["y"])
    H_T = float(geometry["horizontal_aisle"]["height"])

    Mx = W + float(clearance_m)
    My = H + float(clearance_m)

    dept_ids = list(departments_df["id"])
    dept_meta = departments_df.set_index("id").to_dict(orient="index")

    prob = pulp.LpProblem(
        f"FLP_Continuous_MILP_rot_{int(allow_rotation)}_clr_{clearance_m}",
        pulp.LpMinimize,
    )

    # 1. Decision variables: centroids, optional 90-degree rotation, effective dimensions
    x = {
        i: _add_variable(prob, f"x_{i}", low_bound=0.0, up_bound=W, cat=pulp.LpContinuous)
        for i in dept_ids
    }
    y = {
        i: _add_variable(prob, f"y_{i}", low_bound=0.0, up_bound=H, cat=pulp.LpContinuous)
        for i in dept_ids
    }

    r: dict[str, pulp.LpVariable] = {}
    w_eff: dict[str, pulp.LpAffineExpression | float] = {}
    h_eff: dict[str, pulp.LpAffineExpression | float] = {}

    for i in dept_ids:
        w_i = float(dept_meta[i]["width_m"])
        h_i = float(dept_meta[i]["height_m"])
        if allow_rotation:
            r[i] = _add_variable(prob, f"r_{i}", cat=pulp.LpBinary)
            w_eff[i] = w_i * (1 - r[i]) + h_i * r[i]
            h_eff[i] = h_i * (1 - r[i]) + w_i * r[i]
        else:
            w_eff[i] = w_i
            h_eff[i] = h_i

    # Linearized rectilinear (Manhattan) distances for active material-flow links
    dx: dict[tuple[str, str], pulp.LpVariable] = {}
    dy: dict[tuple[str, str], pulp.LpVariable] = {}
    edge_weights: dict[tuple[str, str], float] = {}

    for row in edges_df.itertuples(index=False):
        key = (row.from_id, row.to_id)
        edge_weights[key] = float(row.effective_weight_le_per_m)
        dx[key] = _add_variable(prob, f"dx_{row.from_id}_{row.to_id}", low_bound=0.0)
        dy[key] = _add_variable(prob, f"dy_{row.from_id}_{row.to_id}", low_bound=0.0)

        prob += dx[key] >= x[row.from_id] - x[row.to_id], f"dx_pos_{row.from_id}_{row.to_id}"
        prob += dx[key] >= x[row.to_id] - x[row.from_id], f"dx_neg_{row.from_id}_{row.to_id}"
        prob += dy[key] >= y[row.from_id] - y[row.to_id], f"dy_pos_{row.from_id}_{row.to_id}"
        prob += dy[key] >= y[row.to_id] - y[row.from_id], f"dy_neg_{row.from_id}_{row.to_id}"

    # 2. Objective: Minimize Total Material Handling Cost (TMHC in L.E.)
    prob += pulp.lpSum(
        edge_weights[key] * (dx[key] + dy[key]) for key in edge_weights
    ), "Total_Material_Handling_Cost"

    # 3. Factory boundary constraints
    for i in dept_ids:
        prob += x[i] >= 0.5 * w_eff[i], f"bound_left_{i}"
        prob += x[i] <= W - 0.5 * w_eff[i], f"bound_right_{i}"
        prob += y[i] >= 0.5 * h_eff[i], f"bound_bottom_{i}"
        prob += y[i] <= H - 0.5 * h_eff[i], f"bound_top_{i}"

    # 4. Pairwise non-overlap constraints with tight Big-M
    for i, j in combinations(dept_ids, 2):
        L_ij = _add_variable(prob, f"L_{i}_{j}", cat=pulp.LpBinary)
        R_ij = _add_variable(prob, f"R_{i}_{j}", cat=pulp.LpBinary)
        B_ij = _add_variable(prob, f"B_{i}_{j}", cat=pulp.LpBinary)
        A_ij = _add_variable(prob, f"A_{i}_{j}", cat=pulp.LpBinary)

        prob += (
            x[i] + 0.5 * w_eff[i] + clearance_m
            <= x[j] - 0.5 * w_eff[j] + Mx * (1 - L_ij),
            f"nonoverlap_L_{i}_{j}",
        )
        prob += (
            x[j] + 0.5 * w_eff[j] + clearance_m
            <= x[i] - 0.5 * w_eff[i] + Mx * (1 - R_ij),
            f"nonoverlap_R_{i}_{j}",
        )
        prob += (
            y[i] + 0.5 * h_eff[i] + clearance_m
            <= y[j] - 0.5 * h_eff[j] + My * (1 - B_ij),
            f"nonoverlap_B_{i}_{j}",
        )
        prob += (
            y[j] + 0.5 * h_eff[j] + clearance_m
            <= y[i] - 0.5 * h_eff[i] + My * (1 - A_ij),
            f"nonoverlap_A_{i}_{j}",
        )
        prob += L_ij + R_ij + B_ij + A_ij >= 1, f"disjunction_{i}_{j}"

    # 5. T-aisle restriction constraints (vertical and horizontal corridors)
    for i in dept_ids:
        v_i = _add_variable(prob, f"v_aisle_{i}", cat=pulp.LpBinary)
        u_i = _add_variable(prob, f"h_aisle_{i}", cat=pulp.LpBinary)

        prob += x[i] + 0.5 * w_eff[i] <= X_V + Mx * v_i, f"vaisle_left_{i}"
        prob += x[i] - 0.5 * w_eff[i] >= (X_V + W_V) - Mx * (1 - v_i), f"vaisle_right_{i}"

        prob += y[i] + 0.5 * h_eff[i] <= Y_T + My * u_i, f"haisle_below_{i}"
        prob += y[i] - 0.5 * h_eff[i] >= (Y_T + H_T) - My * (1 - u_i), f"haisle_above_{i}"

    # Solve with HiGHS
    solver = pulp.HiGHS(timeLimit=time_limit_s, msg=True)
    t_start = time.perf_counter()
    solve_result = prob.solve(solver)
    solve_time_s = time.perf_counter() - t_start

    if hasattr(solve_result, "status_str"):
        status = str(solve_result.status.name if hasattr(solve_result.status, "name") else solve_result.status_str)
        has_solution = bool(solve_result.has_solution)
    else:
        status = pulp.LpStatus[prob.status]
        has_solution = status in ("Optimal", "Feasible")

    if not has_solution:
        raise RuntimeError(f"MILP failed with status={status}")

    coord_rows = []
    for i in dept_ids:
        x_val = float(pulp.value(x[i]))
        y_val = float(pulp.value(y[i]))
        rot_val = int(round(float(pulp.value(r[i])))) if allow_rotation else 0
        w_val = float(pulp.value(w_eff[i])) if allow_rotation else float(w_eff[i])
        h_val = float(pulp.value(h_eff[i])) if allow_rotation else float(h_eff[i])

        coord_rows.append(
            {
                "id": i,
                "app_id": int(dept_meta[i]["app_id"]),
                "name": str(dept_meta[i]["name"]),
                "x": x_val,
                "y": y_val,
                "w_eff": w_val,
                "h_eff": h_val,
                "rotated": rot_val,
            }
        )

    coordinates_df = pd.DataFrame(coord_rows)

    link_rows = []
    for key, weight in edge_weights.items():
        dx_val = float(pulp.value(dx[key]))
        dy_val = float(pulp.value(dy[key]))
        dist_val = dx_val + dy_val
        link_rows.append(
            {
                "from_id": key[0],
                "to_id": key[1],
                "dx_m": dx_val,
                "dy_m": dy_val,
                "manhattan_distance_m": dist_val,
                "effective_weight_le_per_m": weight,
                "tmhc_le": weight * dist_val,
            }
        )

    links_df = pd.DataFrame(link_rows)
    optimal_tmhc_le = float(pulp.value(prob.objective))

    return {
        "status": status,
        "optimal_tmhc_le": optimal_tmhc_le,
        "solve_time_s": solve_time_s,
        "coordinates_df": coordinates_df,
        "links_df": links_df,
    }
