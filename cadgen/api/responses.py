"""Shared HTTP response builders."""

from __future__ import annotations

from fastapi.responses import Response


def zip_response(filename: str, content: bytes, job_id: str) -> Response:
    return Response(
        content=content,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Job-Id": job_id,
        },
    )
