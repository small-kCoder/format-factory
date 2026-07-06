"""Audio transcoding engine using bundled ffmpeg binary.

Same subprocess pattern as video.py: background stderr-drain thread to
prevent pipe-buffer deadlock, and Duration-recovery from ffmpeg's own
stderr when ffprobe fails.
"""
import logging
import re
import subprocess
import threading
from typing import Callable, Optional

from format_factory.engine import _subprocess as _sp
from format_factory.utils.ffmpeg_helper import get_ffmpeg_path, get_ffprobe_path

log = logging.getLogger(__name__)

ProgressCb = Callable[[float], None]
LogCb = Callable[[str], None]
CancelFlag = threading.Event

_AUDIO_CODEC = {
    "mp3": "libmp3lame",
    "wav": "pcm_s16le",
    "flac": "flac",
    "aac": "aac",
    "ogg": "libvorbis",
    "m4a": "aac",
}

_DURATION_STDERR = re.compile(r"^\s*Duration:\s*(\d+):(\d+):(\d+\.\d+)")


def _probe_duration(src: str) -> float:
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
    for line in stderr_buf:
        m = _DURATION_STDERR.match(line)
        if m:
            h, mm, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
            return h * 3600 + mm * 60 + s
    return 0.0


def _build_cmd(ffmpeg: str, src: str, dst: str, params: dict) -> list:
    ext = dst.rsplit(".", 1)[-1].lower()
    codec = _AUDIO_CODEC.get(ext, "aac")
    cmd = [ffmpeg, "-y", "-hide_banner", "-nostats", "-i", src,
           "-vn",
           "-c:a", codec,
           "-b:a", params.get("audio_bitrate", "192k")]
    sr = params.get("audio_sample_rate", "")
    if sr:
        cmd += ["-ar", str(sr)]
    ch = params.get("audio_channels", "")
    if ch == "mono":
        cmd += ["-ac", "1"]
    elif ch == "stereo":
        cmd += ["-ac", "2"]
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
    """Transcode an audio file. params: audio_bitrate, audio_sample_rate, audio_channels."""
    ffmpeg = get_ffmpeg_path()
    duration = _probe_duration(src)
    cmd = _build_cmd(ffmpeg, src, dst, params)
    cmd_text = " ".join(cmd)
    log.info("ffmpeg audio cmd: %s", cmd_text)
    if log_cb:
        log_cb(f"ffmpeg audio cmd: {cmd_text}")

    if progress_cb:
        progress_cb(0.0)
    if duration > 0 and log_cb:
        log_cb(f"duration: {duration:.2f}s")
    elif duration <= 0 and log_cb:
        log_cb("ffprobe failed, will recover duration from ffmpeg stderr")

    proc, drain_t, stderr_buf = _sp.spawn(cmd, log_cb=None)

    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            if cancel_flag is not None and cancel_flag.is_set():
                proc.terminate()
                break
            line = line.rstrip()
            if not line:
                continue
            if duration <= 0:
                d = _recover_duration_from_stderr(stderr_buf)
                if d > 0:
                    duration = d
                    log.info("recovered duration: %.2fs", duration)
                    if log_cb:
                        log_cb(f"recovered duration: {d:.2f}s")
            pct = _sp.parse_progress_pct(line, duration)
            if pct is not None and progress_cb is not None:
                progress_cb(pct)
                continue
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
        log.error("ffmpeg audio failed (code=%s)", ret)
        raise RuntimeError(f"ffmpeg audio failed with code {ret}")
    if progress_cb:
        progress_cb(1.0)
    log.info("audio convert done: %s -> %s", src, dst)
