"""Application settings.

All paths and tunable constants live here so the rest of the code never
hard-codes environment details.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    app_name: str = "CAD Generator"
    version: str = "1.0.0"
    static_dir: Path = PROJECT_ROOT / "static"
    output_dir: Path = field(
        default_factory=lambda: Path(os.getenv("CADGEN_OUTPUT_DIR", PROJECT_ROOT / "output"))
    )
    # Empty means "cadgen.db inside output_dir", so history and ZIP archives always live together.
    database_url: str = field(default_factory=lambda: os.getenv("CADGEN_DATABASE_URL", ""))
    engraving_font: str = "Arial"
    history_limit: int = 50

    def __post_init__(self) -> None:
        if not self.database_url:
            default_db = f"sqlite:///{(Path(self.output_dir) / 'cadgen.db').as_posix()}"
            object.__setattr__(self, "database_url", default_db)  # frozen dataclass


def get_settings() -> Settings:
    return Settings()
