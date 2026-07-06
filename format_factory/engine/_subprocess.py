"""Run an ffmpeg subprocess with concurrent stdout / stderr draining.

Why this exists: reading stdout line-by-line while the stderr pipe is full
will deadlock ffmpeg on long conversions (Windows pipe buffer ~4KB; ffmpeg
writes encoder info to stderr at -loglevel info). The fix is to drain stderr
in a background thread so the encoder never blocks on stderr writes.

This module also exposes ``parse_progress_line`` shared by video / audio.
"""
import os
import re
import subprocess
import threading
from typing import Callable, List, Optional, Tuple

# Windows: prevent the ffmpeg console window from flashing.
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# FFmpeg's -progress pipe:1 emits:
#   out_time_ms=<microseconds>     ← end timestamp of the last encoded frame
#   total_size=<bytes>
#   speed=<Nx>
#   progress={continue|end}
_PROGRESS_TIME = re.compile(r"^out_time_ms=(\d+)$")
_PROGRESS_END = re.compile(r"^progress=end$")
# libx264 (and most encoders) write a single line to stderr per ~500ms:
#   frame= 1234 fps= 28 q=27.0 size=    4096kB time=00:00:42.00 bitrate=...
# Fall back to parsing time=HH:MM:SS.ms when duration is unknown.
_STDERR_TIME = re.compile(r"time=(\d+):(\d+):(\d+\.\d+)")


def _stderr_drain_thread(proc: subprocess.Popen, sink: List[str], log_cb: Optional[Callable[[str], None]]) -> None:
    """Drain stderr to a shared list. Runs until ffmpeg closes stderr.

    Forwarding to log_cb shows encoder chatter in the GUI log panel in
    real time so the user can see something is happening.
    """
    assert proc.stderr is not None
    for line in proc.stderr:
        text = line.rstrip()
        sink.append(text)
        if log_cb is not None:
            log_cb(text)
    try:
        proc.stderr.close()
    except Exception:
        pass


def spawn(
    cmd: list,
    log_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[subprocess.Popen, threading.Thread, List[str]]:
    """Spawn ffmpeg, start a stderr drain thread, return (proc, drain_thread, stderr_buf).

    Caller MUST call :func:`finish` after iterating stdout to completion.
    """
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        bufsize=1,
        universal_newlines=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_NO_WINDOW,
    )
    stderr_buf: List[str] = []
    t = threading.Thread(
        target=_stderr_drain_thread,
        args=(proc, stderr_buf, log_cb),
        name="ffmpeg-stderr-drain",
        daemon=True,
    )
    t.start()
    return proc, t, stderr_buf


def finish(
    proc: subprocess.Popen,
    drain_thread: threading.Thread,
    stderr_buf: List[str],
    cancel_flag: Optional[threading.Event] = None,
    stderr_tail: int = 20,
) -> int:
    """Tear down a process spawned by :func:`spawn`. Returns the exit code.

    Cancels the process if ``cancel_flag`` is set. Always joins the stderr
    drain thread (so stderr_buf is fully populated) and ensures the process
    is reaped.
    """
    try:
        if cancel_flag is not None and cancel_flag.is_set():
            _terminate(proc)
        ret = proc.wait()
    finally:
        drain_thread.join(timeout=5)
        if proc.poll() is None:
            _terminate(proc, kill=True)
        try:
            if proc.stdout:
                proc.stdout.close()
        except Exception:
            pass
    # Return last N lines; useful for the error path.
    if len(stderr_buf) > stderr_tail:
        del stderr_buf[:-stderr_tail]
    return ret if ret is not None else -1


def _terminate(proc: subprocess.Popen, kill: bool = False) -> None:
    if proc.poll() is not None:
        return
    try:
        if kill:
            proc.kill()
        else:
            proc.terminate()
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        if not kill:
            try:
                proc.kill()
                proc.wait(timeout=2)
            except Exception:
                pass


def parse_progress_pct(line: str, duration: float) -> Optional[float]:
    """Return 0.0-1.0 from an ffmpeg -progress stdout line, or None.

    If duration is unknown (<=0), returns None — caller should use
    :func:`parse_stderr_time_pct` as a fallback.
    """
    if duration <= 0:
        return None
    m = _PROGRESS_TIME.match(line)
    if not m:
        return None
    us = int(m.group(1))
    return min(1.0, us / 1_000_000.0 / duration)


def parse_stderr_time_pct(line: str, duration: float) -> Optional[float]:
    """Fallback: parse libx264's `time=HH:MM:SS.ms` from stderr."""
    if duration <= 0:
        return None
    m = _STDERR_TIME.search(line)
    if not m:
        return None
    h, mm, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    cur = h * 3600 + mm * 60 + s
    return min(1.0, cur / duration)


def is_progress_end(line: str) -> bool:
    return bool(_PROGRESS_END.match(line))
