from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from predator_prey.config import SimulationConfig


def default_runs_dir() -> Path:
    return Path("data") / "runs"


class CsvRunRecorder:
    def __init__(self, output_dir: Path | None = None) -> None:
        self._dir = output_dir or default_runs_dir()
        self._fp: Any = None
        self._writer: csv.DictWriter | None = None
        self.csv_path: Path | None = None

    # Добавляем поддержку 'with CsvRunRecorder() as rec:'
    def __enter__(self) -> CsvRunRecorder:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def start_run(
        self,
        world_width: int,
        world_height: int,
        initial_prey: int,
        initial_predators: int,
        cfg: SimulationConfig | None = None,
    ) -> None:
        self._close_file()
        self._dir.mkdir(parents=True, exist_ok=True)
        
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_path = self._dir / f"run_{stamp}.csv"
        
        self._fp = self.csv_path.open("w", newline="", encoding="utf-8")
        fields = ["step", "prey", "predators", "total"]
        self._writer = csv.DictWriter(self._fp, fieldnames=fields)
        self._writer.writeheader()

        meta = {
            "started_local": stamp,
            "world_width": world_width,
            "world_height": world_height,
            "initial_prey": initial_prey,
            "initial_predators": initial_predators,
            "config": asdict(cfg) if cfg is not None else {},
            "csv_file": self.csv_path.name,
        }
        meta_path = self.csv_path.with_suffix(".meta.json")
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    def record_step(self, stats: dict[str, int]) -> None:
        if self._writer is None:
            return
        self._writer.writerow(stats)
        

    def end_run(self) -> None:
        self._close_file()

    def _close_file(self) -> None:
        if self._fp is not None:
            self._fp.flush()
            self._fp.close()
            self._fp = None
            self._writer = None

    def close(self) -> None:
        self._close_file()