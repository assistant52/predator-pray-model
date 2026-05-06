from __future__ import annotations

import random
from collections import deque
from typing import Callable

from predator_prey.config import SimulationConfig
from predator_prey.entities import Animal, Predator, Prey


class World:
    def __init__(
        self,
        width: int,
        height: int,
        num_prey: int,
        num_predators: int,
        cfg: SimulationConfig | None = None,
        history_maxlen: int = 200,
    ) -> None:
        self.cfg = cfg or SimulationConfig()
        self.width = width
        self.height = height
        self.animals: list[Animal] = []
        
        
        gi = min(self.cfg.grass_initial, self.cfg.grass_cap)
        self.grass_grid = [[gi for _ in range(width)] for _ in range(height)]
        
        self.step_count = 0
        self.prey_history: deque[int] = deque(maxlen=history_maxlen)
        self.predator_history: deque[int] = deque(maxlen=history_maxlen)

       
        for _ in range(min(num_prey, self.cfg.max_prey)):
            self.spawn_prey()
        for _ in range(min(num_predators, self.cfg.max_predators)):
            self.spawn_predator()

    def spawn_prey(self) -> None:
        x = random.uniform(0, self.width - 1)
        y = random.uniform(0, self.height - 1)
        self.add_animal(Prey(x, y, cfg=self.cfg))

    def spawn_predator(self) -> None:
        x = random.uniform(0, self.width - 1)
        y = random.uniform(0, self.height - 1)
        self.add_animal(Predator(x, y, cfg=self.cfg))

    def add_animal(self, animal: Animal) -> None:
        self.animals.append(animal)

    def update(self, on_step: Callable[[dict[str, int]], None] | None = None) -> None:
        self.step_count += 1

       
        if self.step_count % self.cfg.grass_regrow_every_steps == 0:
            cap = self.cfg.grass_cap
            for y in range(self.height):
                for x in range(self.width):
                    if self.grass_grid[y][x] < cap:
                        self.grass_grid[y][x] += 1

     
        new_borns = []
        for animal in self.animals:
            if not animal.alive:
                continue
                
            animal.move(self)
            animal.eat(self)
            
           
            child = animal.reproduce(self)
            if child:
                new_borns.append(child)
                
            animal.age += 1
           
            if animal.energy <= 0 or animal.age > self.cfg.max_age:
                animal.die()

        self.animals.extend(new_borns)
        self.animals = [a for a in self.animals if a.alive]
        
        
        self._enforce_population_caps()

       
        stats = self.get_stats()
        self.prey_history.append(stats["prey"])
        self.predator_history.append(stats["predators"])

        if on_step is not None:
            on_step(stats)

    def _enforce_population_caps(self) -> None:
       
        prey_list = [a for a in self.animals if isinstance(a, Prey) and a.alive]
        if len(prey_list) > self.cfg.max_prey:
            to_remove = len(prey_list) - self.cfg.max_prey
            random.shuffle(prey_list)
            for p in prey_list[:to_remove]:
                p.die()

        pred_list = [a for a in self.animals if isinstance(a, Predator) and a.alive]
        if len(pred_list) > self.cfg.max_predators:
            to_remove = len(pred_list) - self.cfg.max_predators
            random.shuffle(pred_list)
            for p in pred_list[:to_remove]:
                p.die()

        
        self.animals = [a for a in self.animals if a.alive]

    def get_stats(self) -> dict[str, int]:
        prey_count = sum(1 for a in self.animals if isinstance(a, Prey))
        predator_count = sum(1 for a in self.animals if isinstance(a, Predator))
        return {
            "step": self.step_count,
            "prey": prey_count,
            "predators": predator_count,
            "total": len(self.animals),
        }
    def update_with_callback(self, callback) -> None:
        
        self.update()
        
        p_count = sum(1 for a in self.animals if a.__class__.__name__ == 'Prey')
        d_count = sum(1 for a in self.animals if a.__class__.__name__ == 'Predator')
        
        stats = {
            "step": self.step_count,
            "prey": p_count,
            "predators": d_count,
        }
        
        callback(stats)