from datetime import timedelta

from reels_api import failure_log
from reels_api.models import ErrorCode, Job, JobStatus, Source, utcnow


def failed_job(**overrides) -> Job:
    job = Job(id="abc", url="https://x.com/u/status/1", source=Source.X, item=2)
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
    record = failure_log.entry(job, "2026.11.01", cookies=True)
    assert record == {
        "at": job.finished_at.isoformat(),
        "id": "abc",
        "url": "https://x.com/u/status/1",
        "item": 2,
        "source": "x",
        "error": "login_required",
        "message": "This needs a login.",
        "detail": "ERROR: [twitter] 1: NsfwLoggedOut",
        "seconds": 3.0,
        "ytdlp_version": "2026.11.01",
        "cookies": True,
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
