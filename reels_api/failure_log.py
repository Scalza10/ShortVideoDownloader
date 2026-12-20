"""Why downloads failed: failures.jsonl next to the videos, so a restart or deploy keeps it (failure log spec).

One JSON object per line, oldest first, at most MAX_ENTRIES lines. It belongs to no job, so its
suffix is not in jobs.STORED_SUFFIXES and the orphan cleanup leaves it alone.
"""
from __future__ import annotations

import json
from pathlib import Path

from reels_api import jobs_file
from reels_api.models import ERROR_MESSAGES, ErrorCode, Job

FILE_NAME = "failures.jsonl"
MAX_ENTRIES = 500


def entry(job: Job, ytdlp_version: str, cookies: bool) -> dict:
    """One failed job's record."""
    seconds = None
    if job.finished_at is not None:
        seconds = round((job.finished_at - job.created_at).total_seconds(), 1)
    code = job.error or ErrorCode.PROCESSING_FAILED
    return {
        "at": job.finished_at.isoformat() if job.finished_at else None,
        "id": job.id,
        "url": job.url,
        "item": job.item,
        "source": job.source.value,
        "error": code.value,
        "message": job.message or ERROR_MESSAGES[code],
        "detail": job.error_detail,
        "seconds": seconds,
        "ytdlp_version": ytdlp_version,
        "cookies": cookies,
    }


def _lines(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    return [line for line in text.splitlines() if line.strip()]


def append(path: Path, record: dict, keep: int = MAX_ENTRIES) -> None:
    """Add a record, dropping the oldest past keep. Blocking: call from a thread, one at a time."""
    lines = _lines(path)[-(keep - 1):] if keep > 1 else []
    lines.append(json.dumps(record, ensure_ascii=False))
    jobs_file.write(path, "\n".join(lines) + "\n")


def read(path: Path, limit: int = MAX_ENTRIES) -> list[dict]:
    """The newest records first. No file gives []; a line that isn't a JSON object is skipped."""
    records = []
    for line in reversed(_lines(path)):
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            records.append(record)
            if len(records) >= limit:
                break
    return records
