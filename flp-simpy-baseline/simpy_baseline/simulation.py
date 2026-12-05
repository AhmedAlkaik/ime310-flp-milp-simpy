"""Simulation runner and post-run mathematical integrity assertions."""

from __future__ import annotations

from dataclasses import dataclass

import simpy

from .config import SimulationConfig
from .data_loader import BaselineDataPack, load_data_pack
from .factory import TransformerTankFactory
from .source import run_source_process
from .statistics import SimulationOutputs, build_simulation_outputs
from .tank_process import run_tank_process


@dataclass
class SimulationRunResult:
    """Complete result bundle returned by run_simulation."""

    config: SimulationConfig
    data_pack: BaselineDataPack
    factory: TransformerTankFactory
    outputs: SimulationOutputs


def _validate_post_run(factory: TransformerTankFactory, wip_averages: dict[str, float]) -> None:
    """Assert mathematical invariants after the simulation horizon completes."""
    mon = factory.monitor
    w_end = factory.config.warmup_minutes
    s_end = factory.config.total_minutes

    # 1. No negative WIP anywhere
    for name, tracker in mon.wip.items():
        if tracker.current_count < 0 or wip_averages[name] < 0.0:
            raise AssertionError(f"Negative WIP detected in '{name}'.")

    # 2. No resource utilization > 100%
    for sid, smon in mon.stations.items():
        util = smon.utilization_pct(w_end, s_end)
        if util < 0.0 or util > 100.0 + 1e-6:
            raise AssertionError(f"Invalid utilization {util}% at '{sid}'.")

    # 3. Every completed tank must terminate at painted_tanks_storage and never hit unmapped nodes
    for tid in mon.completed_tank_ids:
        rec = mon.entities[tid]
        if rec.terminal_node != "painted_tanks_storage":
            raise AssertionError(f"Tank {tid} terminated at '{rec.terminal_node}', not painted_tanks_storage.")
        if not factory.config.include_spot_welding and "spot_welding" in rec.route_history:
            raise AssertionError(f"Tank {tid} visited unmapped station spot_welding.")
        if factory.config.rust_present_probability == 0.0 and "manual_sanding" in rec.route_history:
            raise AssertionError(f"Tank {tid} visited disabled manual_sanding.")
        if factory.config.welding_defect_probability == 0.0 and "re_welding_fix" in rec.route_history:
            raise AssertionError(f"Tank {tid} visited disabled re_welding_fix.")


def run_simulation(
    config: SimulationConfig,
    data_pack: BaselineDataPack | None = None,
) -> SimulationRunResult:
    """Execute one deterministic SimPy baseline run and return validated outputs."""
    pack = data_pack if data_pack is not None else load_data_pack(config.data_dir)
    env = simpy.Environment()
    factory = TransformerTankFactory(env=env, data_pack=pack, config=config)

    def spawn_tank(tank_id: int) -> None:
        env.process(run_tank_process(env=env, tank_id=tank_id, factory=factory))

    env.process(
        run_source_process(
            env=env,
            config=config,
            spawn_tank_fn=spawn_tank,
            pull_trigger=factory.pull_trigger,  # type: ignore[arg-type]
        )
    )

    env.run(until=config.total_minutes)
    wip_averages = factory.monitor.finalize_wip()
    _validate_post_run(factory, wip_averages)
    outputs = build_simulation_outputs(
        config=config,
        data_pack=pack,
        monitor=factory.monitor,
        wip_averages=wip_averages,
    )
    return SimulationRunResult(
        config=config,
        data_pack=pack,
        factory=factory,
        outputs=outputs,
    )
