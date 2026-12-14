"""Stores generated ZIP packages on disk, one file per job."""

from __future__ import annotations

import re
from pathlib import Path

from cadgen.domain.errors import NotFoundError

_JOB_ID = re.compile(r"^[0-9a-f]{32}$")


class FileArchiveStore:
    def __init__(self, root: Path):
        self._root = root
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, job_id: str) -> Path:
        if not _JOB_ID.match(job_id):
            raise NotFoundError(f"Job {job_id} not found.")
        return self._root / f"{job_id}.zip"

    def save(self, job_id: str, content: bytes) -> None:
        self._path(job_id).write_bytes(content)

    def load(self, job_id: str) -> bytes:
        path = self._path(job_id)
        if not path.exists():
            raise NotFoundError(f"Archive for job {job_id} is missing.")
        return path.read_bytes()

    def delete(self, job_id: str) -> None:
        self._path(job_id).unlink(missing_ok=True)
