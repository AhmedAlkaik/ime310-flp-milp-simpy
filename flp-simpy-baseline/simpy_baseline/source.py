"""Raw material arrival scenarios (pull-based unlimited supply vs 530/month charter demand)."""

from __future__ import annotations

from typing import Callable, Generator

import simpy

from .config import SimulationConfig


class PullTrigger:
    """Event-based pull signal so Scenario A replenishes without t=0 infinite pile-up."""

    def __init__(self, env: simpy.Environment) -> None:
        self.env = env
        self._event: simpy.Event = env.event()

    def notify(self) -> None:
        if not self._event.triggered:
            self._event.succeed()
            self._event = self.env.event()

    def wait(self) -> simpy.Event:
        return self._event


def run_source_process(
    env: simpy.Environment,
    config: SimulationConfig,
    spawn_tank_fn: Callable[[int], None],
    pull_trigger: PullTrigger,
) -> Generator[simpy.Event, None, None]:
    """Generate tank entities according to the configured arrival scenario."""
    tank_id = 0
    if config.arrival_scenario == "unlimited_supply":
        # Controlled pull-based release: spawn Tank 1 at t=0, then spawn the next unit
        # whenever the previous tank enters fin_folding (eliminates starvation without infinite queue).
        while env.now <= config.total_minutes:
            tank_id += 1
            spawn_tank_fn(tank_id)
            yield pull_trigger.wait()
    elif config.arrival_scenario == "charter_530_per_month":
        interarrival = float(config.charter_interarrival_minutes)
        if interarrival <= 0:
            raise ValueError(f"Interarrival must be positive, got {interarrival}.")
        if abs(interarrival - (21840.0 / 448.0)) < 1e-3:
            raise ValueError("Refusing to use 448/month output target as an arrival rate.")
        while env.now <= config.total_minutes:
            tank_id += 1
            spawn_tank_fn(tank_id)
            yield env.timeout(interarrival)
    else:
        raise ValueError(
            f"Unknown arrival_scenario '{config.arrival_scenario}'. "
            "Expected 'unlimited_supply' or 'charter_530_per_month'."
        )
