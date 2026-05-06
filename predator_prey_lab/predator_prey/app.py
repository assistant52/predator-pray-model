from __future__ import annotations

import argparse
from typing import Literal

import pygame

from predator_prey.config import DEFAULT_SIMULATION, DEFAULT_VISUAL, SimulationConfig, VisualConfig
from predator_prey.persistence_csv import CsvRunRecorder
from predator_prey.setup_screen import LaunchResult, SetupScreen, fit_visual_to_world
from predator_prey.visualizer import PygameVisualizer
from predator_prey.world import World

try:
    from predator_prey.persistence_db import PostgresRunRecorder
    _DB_AVAILABLE = True
except ImportError:
    _DB_AVAILABLE = False


def _configure_stdio_utf8() -> None:
    import sys
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if reconf:
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def run_simulation(
    sim_cfg: SimulationConfig | None = None,
    vis_cfg: VisualConfig | None = None,
    *,
    save_csv: bool = True,
    save_db: bool = False,
) -> Literal["quit", "menu"]:
    sim_cfg = sim_cfg or DEFAULT_SIMULATION
    vis_cfg = vis_cfg or DEFAULT_VISUAL
    _configure_stdio_utf8()

   
    outcome: Literal["quit", "menu"] = "quit"
    
    world: World | None = None
    csv_log: CsvRunRecorder | None = None
    db_log: PostgresRunRecorder | None = None 
    visualizer: PygameVisualizer | None = None

    def _start_recorders() -> None:
        nonlocal csv_log, db_log
        if save_csv:
            if csv_log is None:
                csv_log = CsvRunRecorder()
            csv_log.start_run(
                sim_cfg.world_width, sim_cfg.world_height,
                sim_cfg.initial_prey, sim_cfg.initial_predators,
                cfg=sim_cfg,
            )
            if csv_log.csv_path:
                print("CSV:", csv_log.csv_path.resolve())

        if save_db and _DB_AVAILABLE:
            if db_log is None:
                db_log = PostgresRunRecorder()
            db_log.start_run(
                sim_cfg.world_width, sim_cfg.world_height,
                sim_cfg.initial_prey, sim_cfg.initial_predators,
                cfg=sim_cfg,
            )
            print("DB: run started")

    def _end_recorders() -> None:
        if csv_log is not None:
            csv_log.end_run()
        if db_log is not None:
            db_log.end_run()

    def _record_step(stats: dict) -> None:
        if csv_log is not None:
            csv_log.record_step(stats)
        if db_log is not None:
            db_log.record_step(stats)

    try:
        world = World(
            sim_cfg.world_width, sim_cfg.world_height,
            sim_cfg.initial_prey, sim_cfg.initial_predators,
            cfg=sim_cfg,
            history_maxlen=vis_cfg.history_maxlen,
        )
        visualizer = PygameVisualizer(world, vis_cfg)
        _start_recorders()

        running = True
        paused = False

        while running:
            assert world is not None and visualizer is not None
            result = visualizer.handle_events()
            if result is False:
                running = False
            elif result == "menu":
                running = False
                outcome = "menu"
            elif result == "pause":
                paused = not paused
            elif result == "reset":
                _end_recorders()
                _start_recorders()
                world = World(
                    sim_cfg.world_width, sim_cfg.world_height,
                    sim_cfg.initial_prey, sim_cfg.initial_predators,
                    cfg=sim_cfg,
                    history_maxlen=vis_cfg.history_maxlen,
                )
                visualizer.world = world

            if not paused:
                for _ in range(visualizer.effective_steps_per_frame()):
                    world.update_with_callback(_record_step)

            visualizer.draw(paused=paused)
            visualizer.clock.tick(visualizer.current_fps)

        return outcome
    finally:
        if visualizer is not None:
            visualizer.close()
        
       
        try:
            _end_recorders()
        except Exception:
            pass
            
        for logger in (csv_log, db_log):
            if logger is not None:
                try:
                    logger.close()
                except Exception:
                    pass


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-setup", action="store_true")
    parser.add_argument("--fps", type=int, default=None)
    parser.add_argument("--no-csv", action="store_true")
    parser.add_argument("--db", action="store_true")
    args = parser.parse_args()

    _configure_stdio_utf8()

    vis = DEFAULT_VISUAL
    if args.fps is not None:
        from dataclasses import replace
        vis = replace(vis, fps=max(1, min(60, args.fps)))

    try:
        if args.skip_setup:
            run_simulation(
                DEFAULT_SIMULATION,
                fit_visual_to_world(DEFAULT_SIMULATION, vis),
                save_csv=not args.no_csv,
                save_db=args.db,
            )
            return
            
        while True:
            setup = SetupScreen()
            lr: LaunchResult | None = setup.run()
            if lr is None:
                break
                
            if run_simulation(
                lr.simulation, lr.visual,
                save_csv=lr.save_csv,
                save_db=getattr(lr, 'save_db', False), 
            ) != "menu":
                break
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()