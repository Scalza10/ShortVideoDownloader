# Failure log: why a link couldn't be grabbed

Status: implemented (2026-11-18).

## 1. Why

When a download fails, the job's code and friendly message stay in memory only until the
sweep (`RETENTION_HOURS`) or the next restart, and `/health` shows them only as counts.
yt-dlp's own error text, which says *why*, went only to the container log, which a deploy
wipes. So "that link didn't work" left nothing to debug with.

## 2. The reason travels with the error

`JobError` takes an optional `detail`: the technical reason, kept apart from the friendly
`message`.

- The downloader sets it to yt-dlp's error text (for a failed download, or a failed
  redirect of a share link), to `"share link … led to …"` when a share link ends somewhere
  unusable, and to `"yt-dlp returned no info"`.
- `JobManager._fail` stores it as `Job.error_detail`. A timeout gets
  `"no result after <n>s, last status <downloading|processing>"` (read before `_fail`
  overwrites the status), and an unexpected exception gets `"<Type>: <text>"`.
- ffmpeg errors already carry their stderr in `message`, so they need no `detail`.

`error_detail` is not in the job JSON (`job_to_dict`) and never shows in the player or the
paste error. It only goes to the failure log.

## 3. The file

`STORAGE_DIR/failures.jsonl` (`failure_log.py`) holds one JSON object per line, oldest
first, and keeps the newest 500 (`MAX_ENTRIES`). After each failed job, `_run_job` appends:

`at`, `id`, `url`, `item`, `source`, `error`, `message`, `detail`, `seconds` (paste to
failure), `ytdlp_version`, `cookies` (whether `COOKIES_FILE` was set).

- Writes go one at a time under `JobManager._failure_lock`, in a thread. Each one rewrites
  the file with the jobs_file helper (temp file + `os.replace`).
- A write that fails is logged and ignored, because the job's outcome stands.
- The file belongs to no job, so its suffix is not in `STORED_SUFFIXES` and the orphan
  cleanup leaves it alone. Restarts and deploys keep it.
- Reading skips lines that aren't JSON objects. Unlike `jobs.json`, the file is never moved
  aside: losing one line costs nothing.

Only jobs that failed in the pipeline are logged. A paste refused at once (`unsupported_url`,
`too_many_jobs`) never became a job and already got its answer.

## 4. API

`GET /failures?limit=50` (`limit` 1 to 500) returns `{"failures": [...]}`, newest first.
Like `/jobs`, it needs the API key or the login cookie. A share key never opens it.

## 5. The failed tab

The board gets a third tab, **failed**, after pile and favorites.

- `board.js` treats it as a tab with no reels: `getShown()` is `[]`. It hides the grid and
  the board's empty states, sets `body.on-failed` (search is hidden there) and calls
  `onTab(name)`.
- `failures.js`, wired in by `app.js`, loads `GET /failures?limit=100` when the tab opens
  and at each board refresh while it is open. It draws one card per failure: age · source
  (· video n), the error code, the friendly message, the link, and a collapsed "what went
  wrong" holding `detail`.
- Links and yt-dlp's text are untrusted, so everything is set with `textContent`, and a
  link is only clickable when it starts with `https://`.
- "copy for debugging" copies the loaded list as JSON. "nothing failed" is the empty state.
- A paste switches back to pile, as before.

The list is shared by everyone logged in, like the pile.
