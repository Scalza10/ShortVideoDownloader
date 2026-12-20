"""Why downloads failed: failures.jsonl next to the videos, so a restart or deploy keeps it (failure log spec).

One JSON object per line, oldest first, at most MAX_ENTRIES lines. It belongs to no job, so its
suffix is not in jobs.STORED_SUFFIXES and the orphan cleanup leaves it alone.
"""
from __future__ import annotations

import functools
import json
from pathlib import Path

from reels_api import jobs_file
from reels_api.models import ERROR_MESSAGES, ErrorCode, Job, Source

FILE_NAME = "failures.jsonl"
MAX_ENTRIES = 500

# Whose cookies count for which source, by the cookie's domain (it or a subdomain).
SITE_DOMAINS: dict[Source, tuple[str, ...]] = {
    Source.INSTAGRAM: ("instagram.com",),
    Source.TIKTOK: ("tiktok.com",),
    Source.X: ("x.com", "twitter.com"),
    Source.YOUTUBE: ("youtube.com", "google.com"),
    Source.REDDIT: ("reddit.com",),
    Source.FACEBOOK: ("facebook.com",),
}

# git archive (deploy.ps1) writes the commit into this file through .gitattributes' export-subst;
# a checkout still holds the placeholder, so a dev run reports no commit.
_COMMIT_FILE = Path(__file__).with_name("COMMIT")


@functools.cache
def app_commit() -> str | None:
    """The git commit this build was archived from, or None outside a deploy."""
    try:
        text = _COMMIT_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return None if not text or text.startswith("$Format") else text


def has_site_cookies(cookies_file: Path | None, source: Source) -> bool | None:
    """Whether the Netscape cookies file has any cookie for source's site; None without a file.

    Blocking (reads the file): call from a thread. An unreadable file has none.
    """
    if cookies_file is None:
        return None
    try:
        text = cookies_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    domains = SITE_DOMAINS.get(source, ())
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#HttpOnly_"):
            line = line[len("#HttpOnly_"):]
        elif not line or line.startswith("#"):
            continue
        host = line.split("\t", 1)[0].lstrip(".").lower()
        if any(host == d or host.endswith("." + d) for d in domains):
            return True
    return False


def entry(
    job: Job,
    ytdlp_version: str,
    cookies: bool,
    site_cookies: bool | None = None,
    commit: str | None = None,
) -> dict:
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
        "items": job.items,
        "source": job.source.value,
        "error": code.value,
        "message": job.message or ERROR_MESSAGES[code],
        "detail": job.error_detail,
        "seconds": seconds,
        "ytdlp_version": ytdlp_version,
        "cookies": cookies,
        "site_cookies": site_cookies,
        "commit": commit,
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
