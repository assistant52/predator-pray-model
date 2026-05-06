from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from predator_prey.world import World

from predator_prey.config import SimulationConfig

PREY_VARIANT_COUNT = 4
PREDATOR_VARIANT_COUNT = 4


class Animal(ABC):
    def __init__(
        self,
        x: float,
        y: float,
        energy: float,
        cfg: SimulationConfig,
    ) -> None:
        self.cfg = cfg
        self.x = float(x)
        self.y = float(y)
        self.energy = energy
        self.max_energy = 100.0
        self.alive = True
        self.age = 0
        self.target_x = float(x)
        self.target_y = float(y)

    @abstractmethod
    def move(self, world: World) -> None: ...

    @abstractmethod
    def eat(self, world: World) -> None: ...

    def reproduce(self, world: World) -> Animal | None:
       
        if self.energy > self.cfg.reproduce_energy_threshold and random.random() < self.cfg.reproduce_chance:
            
            for _ in range(5):
                offset_x = random.randint(-1, 1)
                offset_y = random.randint(-1, 1)
                new_x = max(0, min(world.width - 1, int(self.x) + offset_x))
                new_y = max(0, min(world.height - 1, int(self.y) + offset_y))

                
                occupied = any(int(a.x) == new_x and int(a.y) == new_y for a in world.animals)
                
                if not occupied:
                    
                    kw = {
                        "x": float(new_x),
                        "y": float(new_y),
                        "energy": float(self.cfg.reproduce_child_energy),
                        "cfg": self.cfg,
                    }
                    if isinstance(self, Prey):
                        kw["prey_variant"] = self.prey_variant
                    elif isinstance(self, Predator):
                        kw["predator_variant"] = self.predator_variant
                    
                    self.energy -= self.cfg.reproduce_parent_cost
                    return self.__class__(**kw) 
        return None

    def die(self) -> None:
        self.alive = False

    def get_distance(self, other_x: float, other_y: float) -> float:
        return math.sqrt((self.x - other_x) ** 2 + (self.y - other_y) ** 2)

    def get_energy_percent(self) -> float:
        return max(0.0, min(1.0, self.energy / self.max_energy))
    
    @property
    def is_starving(self) -> bool:
        return self.energy < self.cfg.reproduce_energy_threshold / 2


class Prey(Animal):
    def __init__(
        self,
        x: float,
        y: float,
        energy: float = 40.0,
        cfg: SimulationConfig | None = None,
        prey_variant: int | None = None,
    ) -> None:
        super().__init__(x, y, energy, cfg or SimulationConfig())
        if prey_variant is None:
            self.prey_variant = random.randint(0, PREY_VARIANT_COUNT - 1)
        else:
            self.prey_variant = max(0, min(PREY_VARIANT_COUNT - 1, int(prey_variant)))

    def move(self, world: World) -> None:
        self.energy -= self.cfg.prey_energy_cost_move

        dx = random.uniform(-0.8, 0.8)
        dy = random.uniform(-0.8, 0.8)

        nearest_pred: Predator | None = None
        best = float("inf")
        for a in world.animals:
            if isinstance(a, Predator) and a.alive:
                d = self.get_distance(a.x, a.y)
                if d < best:
                    best = d
                    nearest_pred = a

        if nearest_pred is not None and best < self.cfg.prey_flee_radius and best > 1e-6:
            ux = (self.x - nearest_pred.x) / best
            uy = (self.y - nearest_pred.y) / best
            dx += ux * self.cfg.prey_flee_strength
            dy += uy * self.cfg.prey_flee_strength

        self.target_x = max(0, min(world.width - 1, self.x + dx))
        self.target_y = max(0, min(world.height - 1, self.y + dy))
        self.x += (self.target_x - self.x) * 0.3
        self.y += (self.target_y - self.y) * 0.3

    def eat(self, world: World) -> None:
        gx = int(round(self.x))
        gy = int(round(self.y))
        if 0 <= gx < world.width and 0 <= gy < world.height:
            if world.grass_grid[gy][gx] > 0:
                world.grass_grid[gy][gx] -= 1
                self.energy = min(self.max_energy, self.energy + self.cfg.prey_grass_gain)
            else:
                self.energy -= self.cfg.prey_energy_no_grass


class Predator(Animal):
    def __init__(
        self,
        x: float,
        y: float,
        energy: float = 92.0,
        cfg: SimulationConfig | None = None,
        predator_variant: int | None = None,
    ) -> None:
        super().__init__(x, y, energy, cfg or SimulationConfig())
        self.hunger = 0
        if predator_variant is None:
            self.predator_variant = random.randint(0, PREDATOR_VARIANT_COUNT - 1)
        else:
            self.predator_variant = max(0, min(PREDATOR_VARIANT_COUNT - 1, int(predator_variant)))

    def move(self, world: World) -> None:
        self.energy -= self.cfg.predator_energy_cost_move
        self.hunger += 1

        nearest: Prey | None = None
        min_dist = float("inf")
        for animal in world.animals:
            if isinstance(animal, Prey) and animal.alive:
                d = self.get_distance(animal.x, animal.y)
                if d < min_dist:
                    min_dist = d
                    nearest = animal

        vision = self.cfg.predator_vision_range
        chase = self.cfg.predator_chase_speed

        if nearest is not None and min_dist < vision and min_dist > 1e-6:
            ux = (nearest.x - self.x) / min_dist
            uy = (nearest.y - self.y) / min_dist
            self.target_x = self.x + ux * chase
            self.target_y = self.y + uy * chase
        else:
            self.target_x = self.x + random.uniform(-0.8, 0.8)
            self.target_y = self.y + random.uniform(-0.8, 0.8)

        self.target_x = max(0, min(world.width - 1, self.target_x))
        self.target_y = max(0, min(world.height - 1, self.target_y))
        self.x += (self.target_x - self.x) * 0.24
        self.y += (self.target_y - self.y) * 0.24

    def eat(self, world: World) -> None:
        for animal in world.animals:
            if isinstance(animal, Prey) and animal.alive:
                if self.get_distance(animal.x, animal.y) < 1.2:
                    animal.die()
                    self.energy = min(self.max_energy, self.energy + self.cfg.predator_kill_gain)
                    self.hunger = 0
                    return 
        
       
        self.energy -= self.cfg.predator_energy_no_kill
