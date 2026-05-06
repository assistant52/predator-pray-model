from __future__ import annotations

from typing import Protocol, runtime_checkable, Any

from predator_prey.config import SimulationConfig

@runtime_checkable
class SimulationRecorder(Protocol):
    def start_run(
        self,
        world_width: int,
        world_height: int,
        initial_prey: int,
        initial_predators: int,
        cfg: SimulationConfig | None = None,
    ) -> None: ...

    def record_step(self, stats: dict[str, int]) -> None: ...

    def end_run(self) -> None: ...


