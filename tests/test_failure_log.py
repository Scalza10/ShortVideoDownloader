from datetime import timedelta

import pytest

from reels_api import failure_log
from reels_api.models import ErrorCode, Job, JobStatus, Source, utcnow


def failed_job(**overrides) -> Job:
    job = Job(id="abc", url="https://x.com/u/status/1", source=Source.X, item=2, items=3)
    job.status = JobStatus.FAILED
    job.error = ErrorCode.LOGIN_REQUIRED
    job.message = "This needs a login."
    job.error_detail = "ERROR: [twitter] 1: NsfwLoggedOut"
    job.finished_at = job.created_at + timedelta(seconds=3.04)
    for key, value in overrides.items():
        setattr(job, key, value)
    return job


def test_entry_holds_what_debugging_needs():
    job = failed_job()
    record = failure_log.entry(job, "2026.11.01", cookies=True, site_cookies=False, commit="7afad74")
    assert record == {
        "at": job.finished_at.isoformat(),
        "id": "abc",
        "url": "https://x.com/u/status/1",
        "item": 2,
        "items": 3,
        "source": "x",
        "error": "login_required",
        "message": "This needs a login.",
        "detail": "ERROR: [twitter] 1: NsfwLoggedOut",
        "seconds": 3.0,
        "ytdlp_version": "2026.11.01",
        "cookies": True,
        "site_cookies": False,
        "commit": "7afad74",
    }


def test_entry_without_a_message_uses_the_codes():
    record = failure_log.entry(failed_job(message=None, error=None), "v", cookies=False)
    assert record["error"] == "processing_failed"
    assert record["message"]


def test_append_then_read_gives_newest_first(tmp_path):
    path = tmp_path / "files" / failure_log.FILE_NAME
    for n in range(3):
        failure_log.append(path, {"n": n})
    assert [r["n"] for r in failure_log.read(path)] == [2, 1, 0]
    assert [r["n"] for r in failure_log.read(path, limit=2)] == [2, 1]


def test_append_keeps_only_the_newest(tmp_path):
    path = tmp_path / failure_log.FILE_NAME
    for n in range(7):
        failure_log.append(path, {"n": n}, keep=5)
    assert [r["n"] for r in failure_log.read(path)] == [6, 5, 4, 3, 2]
    assert len(path.read_text(encoding="utf-8").splitlines()) == 5


def test_read_without_a_file_is_empty(tmp_path):
    assert failure_log.read(tmp_path / failure_log.FILE_NAME) == []


def test_read_skips_lines_it_cannot_use(tmp_path):
    path = tmp_path / failure_log.FILE_NAME
    path.write_text('{"n": 1}\nnot json\n[1, 2]\n\n{"n": 2}\n', encoding="utf-8")
    assert [r["n"] for r in failure_log.read(path)] == [2, 1]
    failure_log.append(path, {"n": 3})  # appending past a bad line still works
    assert [r["n"] for r in failure_log.read(path)] == [3, 2, 1]


def test_entry_time_is_aware():
    record = failure_log.entry(failed_job(finished_at=utcnow()), "v", cookies=False)
    assert record["at"].endswith("+00:00")


def test_entry_without_cookies_or_commit_says_none():
    record = failure_log.entry(failed_job(), "v", cookies=False)
    assert record["site_cookies"] is None
    assert record["commit"] is None


COOKIES = (
    "# Netscape HTTP Cookie File\n"
    "# .instagram.com\tTRUE\t/\tTRUE\t0\tcommented\tout\n"
    ".x.com\tTRUE\t/\tTRUE\t0\tauth_token\tabc\n"
    "#HttpOnly_.www.reddit.com\tTRUE\t/\tTRUE\t0\treddit_session\tabc\n"
    "\n"
)


@pytest.mark.parametrize(
    "source,expected",
    [
        (Source.X, True),
        (Source.REDDIT, True),  # an HttpOnly cookie, on a subdomain
        (Source.INSTAGRAM, False),  # only in a comment
        (Source.YOUTUBE, False),
    ],
)
def test_has_site_cookies_reads_the_domains(tmp_path, source, expected):
    cookies = tmp_path / "cookies.txt"
    cookies.write_text(COOKIES, encoding="utf-8")
    assert failure_log.has_site_cookies(cookies, source) is expected


def test_has_site_cookies_without_a_file(tmp_path):
    assert failure_log.has_site_cookies(None, Source.X) is None
    assert failure_log.has_site_cookies(tmp_path / "missing.txt", Source.X) is False


def test_has_site_cookies_does_not_match_lookalike_domains(tmp_path):
    cookies = tmp_path / "cookies.txt"
    cookies.write_text(".notx.com\tTRUE\t/\tTRUE\t0\tn\tv\n", encoding="utf-8")
    assert failure_log.has_site_cookies(cookies, Source.X) is False


def test_app_commit_is_none_in_a_checkout():
    # The repo's reels_api/COMMIT holds git's $Format placeholder until git archive fills it in.
    failure_log.app_commit.cache_clear()
    assert failure_log.app_commit() is None


def test_app_commit_reads_an_archived_file(tmp_path, monkeypatch):
    commit = tmp_path / "COMMIT"
    commit.write_text("7afad74\n", encoding="utf-8")
    monkeypatch.setattr(failure_log, "_COMMIT_FILE", commit)
    failure_log.app_commit.cache_clear()
    try:
        assert failure_log.app_commit() == "7afad74"
    finally:
        failure_log.app_commit.cache_clear()
