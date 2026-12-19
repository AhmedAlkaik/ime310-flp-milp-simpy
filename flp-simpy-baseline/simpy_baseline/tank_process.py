"""SimPy process representing a single transformer tank flowing through the factory."""

from __future__ import annotations

from typing import TYPE_CHECKING, Generator

import simpy

if TYPE_CHECKING:
    from .factory import TransformerTankFactory


def run_tank_process(
    env: simpy.Environment,
    tank_id: int,
    factory: "TransformerTankFactory",
) -> Generator[simpy.Event, None, None]:
    """Simulate one tank from raw_material_input to painted_tanks_storage."""
    mon = factory.monitor
    cfg = factory.config
    rec = mon.register_entity(tank_id=tank_id, created_time=env.now)
    rec.route_history.append("raw_material_input")
    if cfg.event_logger is not None:
        cfg.event_logger.log(env.now, "entity_created", entity_id=tank_id, station_id="raw_material_input")

    # 1. Warehouse -> Raw Material Area (raw-material inventory, kept separate from production WIP)
    mon.wip_enter("raw_material_inventory_wip", env.now)
    mon.wip_enter("warehouse_wip", env.now)
    rec.warehouse_enter_time = env.now
    rec.route_history.append("warehouse_buffer")
    mon.wip_exit("warehouse_wip", env.now)

    t_tr = yield env.process(factory.transport.transfer(tank_id, "warehouse_buffer", "raw_material_buffer"))
    rec.total_transport_time_min += t_tr

    mon.wip_enter("raw_material_area_wip", env.now)
    rec.raw_area_enter_time = env.now
    rec.route_history.append("raw_material_buffer")
    mon.wip_exit("raw_material_area_wip", env.now)

    t_tr = yield env.process(factory.transport.transfer(tank_id, "raw_material_buffer", "fin_folding"))
    rec.total_transport_time_min += t_tr
    mon.wip_exit("raw_material_inventory_wip", env.now)

    # 2. Enter Production WIP at Fin Folding
    mon.wip_enter("total_in_process_wip", env.now)
    mon.wip_enter("preassembly_wip", env.now)

    # Notify pull-source ONLY when this tank actually begins processing on fin_folding (Scenario A)
    on_ff_start = (
        factory.pull_trigger.notify
        if (factory.pull_trigger is not None and cfg.arrival_scenario == "unlimited_supply")
        else None
    )

    rec.production_release_time = env.now
    rec.route_history.append("fin_folding")
    wait_t, svc_t = yield env.process(
        factory.stations["fin_folding"].process_tank(tank_id, on_service_start=on_ff_start)
    )
    rec.total_wait_time_min += wait_t
    rec.total_service_time_min += svc_t

    # 3. Rib Welding
    rec.route_history.append("rib_welding")
    wait_t, svc_t = yield env.process(factory.stations["rib_welding"].process_tank(tank_id))
    rec.total_wait_time_min += wait_t
    rec.total_service_time_min += svc_t
    mon.wip_exit("preassembly_wip", env.now)

    # Optional Welded Ribs staging (D3) - disabled in nominal pilot
    if cfg.enable_welded_ribs_staging:
        t_tr = yield env.process(factory.transport.transfer(tank_id, "rib_welding", "welded_ribs_buffer"))
        rec.total_transport_time_min += t_tr
        mon.wip_enter("welded_ribs_wip", env.now)
        rec.route_history.append("welded_ribs_buffer")
        mon.wip_exit("welded_ribs_wip", env.now)
        t_tr = yield env.process(factory.transport.transfer(tank_id, "welded_ribs_buffer", "assembly"))
        rec.total_transport_time_min += t_tr
    else:
        t_tr = yield env.process(factory.transport.transfer(tank_id, "rib_welding", "assembly"))
        rec.total_transport_time_min += t_tr

    # 4. Tank Assembly + Parallel Tank Welding Pool
    mon.wip_enter("welding_assembly_wip", env.now)
    rec.route_history.append("assembly")
    wait_t, svc_t = yield env.process(factory.stations["assembly"].process_tank(tank_id))
    rec.total_wait_time_min += wait_t
    rec.total_service_time_min += svc_t

    t_tr = yield env.process(factory.transport.transfer(tank_id, "assembly", "tank_welding_pool"))
    rec.total_transport_time_min += t_tr

    rec.route_history.append("tank_welding_pool")
    welder_id, wait_t, svc_t = yield env.process(factory.welding_pool.process_tank(tank_id))
    rec.assigned_welder = welder_id
    rec.total_wait_time_min += wait_t
    rec.total_service_time_min += svc_t
    mon.wip_exit("welding_assembly_wip", env.now)

    t_tr = yield env.process(factory.transport.transfer(tank_id, "tank_welding_pool", "shot_blasting"))
    rec.total_transport_time_min += t_tr

    # 5. Shot Blasting + Rust Check (no-rust nominal pilot)
    rec.route_history.append("shot_blasting")
    wait_t, svc_t = yield env.process(factory.stations["shot_blasting"].process_tank(tank_id))
    rec.total_wait_time_min += wait_t
    rec.total_service_time_min += svc_t

    rec.route_history.append("rust_check")
    if cfg.rust_present_probability > 0.0:
        raise NotImplementedError(
            "Rust rework branches cannot be activated without calibrated probabilities and manual sanding times."
        )

    t_tr = yield env.process(factory.transport.transfer(tank_id, "rust_check", "testing_waiting_buffer"))
    rec.total_transport_time_min += t_tr

    # 6. Testing Waiting Buffer + Tank Weld Testing + Defect Check
    mon.wip_enter("testing_area_wip", env.now)
    mon.wip_enter("testing_waiting_wip", env.now)
    rec.route_history.append("testing_waiting_buffer")
    mon.wip_exit("testing_waiting_wip", env.now)

    t_tr = yield env.process(factory.transport.transfer(tank_id, "testing_waiting_buffer", "testing"))
    rec.total_transport_time_min += t_tr

    rec.route_history.append("testing")
    wait_t, svc_t = yield env.process(factory.stations["testing"].process_tank(tank_id))
    rec.total_wait_time_min += wait_t
    rec.total_service_time_min += svc_t
    mon.wip_exit("testing_area_wip", env.now)

    rec.route_history.append("weld_defect_check")
    if cfg.welding_defect_probability > 0.0:
        raise NotImplementedError(
            "Welding-defect rework branches cannot be activated without calibrated probabilities and repair times."
        )

    t_tr = yield env.process(factory.transport.transfer(tank_id, "weld_defect_check", cfg.painting_sequence[0]))
    rec.total_transport_time_min += t_tr

    # 7. Candidate Painting Line Sequence (Figures 8 & 9)
    mon.wip_enter("painting_line_wip", env.now)
    for idx, p_station in enumerate(cfg.painting_sequence):
        rec.route_history.append(p_station)
        wait_t, svc_t = yield env.process(factory.stations[p_station].process_tank(tank_id))
        rec.total_wait_time_min += wait_t
        rec.total_service_time_min += svc_t
        if idx < len(cfg.painting_sequence) - 1:
            t_tr = yield env.process(factory.transport.transfer(tank_id, p_station, cfg.painting_sequence[idx + 1]))
            rec.total_transport_time_min += t_tr
    mon.wip_exit("painting_line_wip", env.now)

    # 8. Exit to Painted Tanks Storage (Simulation Boundary)
    last_paint = cfg.painting_sequence[-1]
    t_tr = yield env.process(factory.transport.transfer(tank_id, last_paint, "painted_tanks_storage"))
    rec.total_transport_time_min += t_tr

    mon.wip_exit("total_in_process_wip", env.now)
    mon.wip_enter("painted_tanks_storage_wip", env.now)

    rec.route_history.append("painted_tanks_storage")
    rec.completion_time = env.now
    rec.terminal_node = "painted_tanks_storage"
    mon.completed_tank_ids.append(tank_id)
    if cfg.event_logger is not None:
        cfg.event_logger.log(env.now, "entity_completed", entity_id=tank_id, station_id="painted_tanks_storage")
