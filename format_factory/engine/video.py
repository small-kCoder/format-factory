"""Video transcoding engine using bundled ffmpeg binary.

Notes:
- Spawns ffmpeg with a background stderr-drain thread to avoid pipe-buffer
  deadlock on long encodes (Windows pipe buffer is ~4KB; libx264 writes
  progress lines to stderr at -loglevel info).
- Progress comes from ``-progress pipe:1``'s ``out_time_ms`` key when
  duration is known, with a libx264 ``time=HH:MM:SS.ms`` stderr fallback
  when the primary channel misses a tick.
- If ffprobe fails (e.g. weird container or non-zero exit), duration is
  recovered by parsing ffmpeg's own ``Duration:`` line on stderr.
"""
import logging
import os
import re
import subprocess
import threading
from typing import Callable, Optional

from format_factory.engine import _subprocess as _sp
from format_factory.utils.ffmpeg_helper import get_ffmpeg_path, get_ffprobe_path

log = logging.getLogger(__name__)

ProgressCb = Callable[[float], None]   # 0.0 - 1.0
LogCb = Callable[[str], None]          # line text
CancelFlag = threading.Event

_RES_MAP = {
    "原始": None,
    "480p": "scale=854:480",
    "720p": "scale=1280:720",
    "1080p": "scale=1920:1080",
    "4K": "scale=3840:2160",
}

# ffmpeg prints this line to stderr on every input:
#   Duration: 00:01:23.45, start: 0.000000, bitrate: 1234 kb/s
_DURATION_STDERR = re.compile(r"^\s*Duration:\s*(\d+):(\d+):(\d+\.\d+)")


def _probe_duration(src: str) -> float:
    """Get total duration in seconds via ffprobe.

    Returns 0.0 on failure or when ffprobe is not bundled (caller then
    falls back to ffmpeg's own "Duration:" line on stderr).
    """
    ffprobe = get_ffprobe_path()
    if ffprobe is None:
        log.warning("ffprobe not found in bin/; will recover duration from ffmpeg stderr")
        return 0.0
    try:
        out = subprocess.check_output(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", src],
            stderr=subprocess.PIPE, timeout=30, creationflags=_sp._NO_WINDOW,
        )
        return float(out.decode().strip())
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode("utf-8", errors="replace") if e.stderr else "(no stderr)"
        log.warning("ffprobe failed (code=%s) for %s: %s", e.returncode, src, err.strip() or "(empty stderr)")
        return 0.0
    except (ValueError, subprocess.TimeoutExpired) as e:
        log.warning("ffprobe failed for %s: %s", src, e)
        return 0.0


def _recover_duration_from_stderr(stderr_buf: list) -> float:
    """Scan already-collected stderr lines for ffmpeg's Duration: line."""
    for line in stderr_buf:
        m = _DURATION_STDERR.match(line)
        if m:
            h, mm, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
            return h * 3600 + mm * 60 + s
    return 0.0


def _build_cmd(ffmpeg: str, src: str, dst: str, params: dict) -> list:
    cmd = [ffmpeg, "-y", "-hide_banner", "-nostats", "-i", src]
    vf = _RES_MAP.get(params.get("resolution", "原始"))
    if vf:
        cmd += ["-vf", vf]
    fps = params.get("fps", "原始")
    if fps not in ("", "原始"):
        cmd += ["-r", str(fps)]
    encoder = params.get("encoder", "libx264")
    cmd += ["-c:v", encoder]
    vbr = params.get("video_bitrate", "")
    if vbr:
        cmd += ["-b:v", vbr]
    elif encoder in ("libx264", "libx265"):
        cmd += ["-crf", "18", "-preset", "medium"]
    cmd += ["-c:a", params.get("audio_codec", "aac")]
    cmd += ["-b:a", params.get("audio_bitrate", "192k")]
    sr = params.get("audio_sample_rate", "")
    if sr:
        cmd += ["-ar", str(sr)]
    ch = params.get("audio_channels", "")
    if ch == "mono":
        cmd += ["-ac", "1"]
    elif ch == "stereo":
        cmd += ["-ac", "2"]
    # -progress pipe:1 goes to stdout, encoder chatter to stderr.
    cmd += ["-progress", "pipe:1", "-loglevel", "info", dst]
    return cmd


def convert(
    src: str,
    dst: str,
    params: dict,
    progress_cb: Optional[ProgressCb] = None,
    log_cb: Optional[LogCb] = None,
    cancel_flag: Optional[CancelFlag] = None,
) -> None:
    """Transcode a video file. Raises on failure.

    params keys: resolution, fps, encoder, video_bitrate, audio_codec,
                 audio_bitrate, audio_sample_rate, audio_channels
    """
    ffmpeg = get_ffmpeg_path()
    duration = _probe_duration(src)
    cmd = _build_cmd(ffmpeg, src, dst, params)
    cmd_text = " ".join(cmd)
    log.info("ffmpeg video cmd: %s", cmd_text)
    if log_cb:
        log_cb(f"ffmpeg video cmd: {cmd_text}")

    if progress_cb:
        progress_cb(0.0)
    if duration > 0 and log_cb:
        log_cb(f"duration: {duration:.2f}s")
    elif duration <= 0 and log_cb:
        log_cb("ffprobe failed, will recover duration from ffmpeg stderr")

    proc, drain_t, stderr_buf = _sp.spawn(cmd, log_cb=None)  # don't spam log with every stderr line

    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            if cancel_flag is not None and cancel_flag.is_set():
                proc.terminate()
                break
            line = line.rstrip()
            if not line:
                continue
            # Try to recover duration from ffmpeg's own stderr on the fly.
            if duration <= 0:
                d = _recover_duration_from_stderr(stderr_buf)
                if d > 0:
                    duration = d
                    log.info("recovered duration: %.2fs", duration)
                    if log_cb:
                        log_cb(f"recovered duration: {d:.2f}s")
            # Primary: stdout -progress out_time_ms
            pct = _sp.parse_progress_pct(line, duration)
            if pct is not None and progress_cb is not None:
                progress_cb(pct)
                continue
            # Fallback: stderr time=HH:MM:SS.ms (libx264 writes to stderr too)
            if "=" in line and "time=" in line:
                pct = _sp.parse_stderr_time_pct(line, duration)
                if pct is not None and progress_cb is not None:
                    progress_cb(pct)
    finally:
        ret = _sp.finish(proc, drain_t, stderr_buf, cancel_flag=cancel_flag)

    if ret != 0:
        if log_cb:
            for ln in stderr_buf:
                log_cb(ln)
        log.error("ffmpeg video failed (code=%s)", ret)
        raise RuntimeError(f"ffmpeg video failed with code {ret}")
    if progress_cb:
        progress_cb(1.0)
    log.info("video convert done: %s -> %s", src, dst)
