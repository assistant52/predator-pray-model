from dataclasses import dataclass


@dataclass(frozen=True)
class SimulationConfig:
    world_width: int = 80
    world_height: int = 60
    initial_prey: int = 30
    initial_predators: int = 8
    max_prey: int = 500
    max_predators: int = 50
    grass_cap: int = 20
    grass_initial: int = 15
    grass_regrow_every_steps: int = 3
    prey_energy_cost_move: float = 0.3
    prey_energy_no_grass: float = 0.5
    prey_grass_gain: int = 15
    predator_energy_cost_move: float = 0.22
    predator_energy_no_kill: float = 0.32
    predator_kill_gain: int = 52
    reproduce_energy_threshold: float = 60.0
    reproduce_chance: float = 0.02
    reproduce_child_energy: int = 30
    reproduce_parent_cost: int = 25
    max_age: int = 260
    predator_vision_range: float = 24.0
    predator_chase_speed: float = 0.86
    prey_flee_radius: float = 10.0
    prey_flee_strength: float = 0.88
    save_db: bool = True


@dataclass(frozen=True)
class VisualConfig:
    cell_size: int = 14
    steps_per_frame: int = 1
    fps: int = 7
    graph_width: int = 320
    graph_height: int = 220
    history_maxlen: int = 250
    speed_min: int = 1
    speed_max: int = 8


@dataclass(frozen=True)
class DatabaseConfig:
    host: str = "localhost"
    port: int = 5432
    dbname: str = "predator_prey"
    user: str = "postgres"
    password: str = "qwertybog"


DEFAULT_SIMULATION = SimulationConfig()
DEFAULT_VISUAL = VisualConfig()
