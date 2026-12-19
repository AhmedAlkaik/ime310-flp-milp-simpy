"""Minimally invasive chronological event logger for deterministic SimPy replay."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SimEvent:
    """Single discrete simulation event captured without altering scheduling."""

    seq: int
    t: float
    event_type: str
    entity_id: int | None = None
    station_id: str | None = None
    from_node: str | None = None
    to_node: str | None = None
    duration: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "seq": self.seq,
            "t": round(self.t, 4),
            "type": self.event_type,
        }
        if self.entity_id is not None:
            d["id"] = self.entity_id
        if self.station_id is not None:
            d["station"] = self.station_id
        if self.from_node is not None:
            d["from"] = self.from_node
        if self.to_node is not None:
            d["to"] = self.to_node
        if self.duration is not None:
            d["dur"] = round(self.duration, 4)
        if self.extra:
            d["extra"] = self.extra
        return d


class EventLogger:
    """Collects simulation events in strict chronological emission order."""

    def __init__(self, max_time: float | None = None) -> None:
        self.max_time = max_time
        self.events: list[SimEvent] = []
        self._seq: int = 0

    def log(
        self,
        t: float,
        event_type: str,
        entity_id: int | None = None,
        station_id: str | None = None,
        from_node: str | None = None,
        to_node: str | None = None,
        duration: float | None = None,
        **extra: Any,
    ) -> None:
        if self.max_time is not None and t > self.max_time:
            return
        self._seq += 1
        self.events.append(
            SimEvent(
                seq=self._seq,
                t=float(t),
                event_type=event_type,
                entity_id=entity_id,
                station_id=station_id,
                from_node=from_node,
                to_node=to_node,
                duration=duration,
                extra=extra,
            )
        )

    def to_list(self) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self.events]
