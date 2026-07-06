"""Resolve path to bundled ffmpeg binary.

Priority:
  1. PyInstaller temp dir:  sys._MEIPASS/bin/<exe>
  2. Dev:                 <repo>/bin/<exe>
"""
import os
import sys
import platform
from typing import Optional


def _exe_name() -> str:
    return "ffmpeg.exe" if platform.system() == "Windows" else "ffmpeg"


def get_ffmpeg_path() -> str:
    name = _exe_name()
    # 1. PyInstaller onefile temp dir
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = os.path.join(meipass, "bin", name)
        if os.path.isfile(candidate):
            return candidate
    # 2. Dev / onedir: <repo>/bin
    # main.py is at repo root, so go up from format_factory/utils to repo root
    here = os.path.abspath(os.path.dirname(__file__))
    repo_root = os.path.abspath(os.path.join(here, "..", ".."))
    candidate = os.path.join(repo_root, "bin", name)
    if os.path.isfile(candidate):
        # Make executable on POSIX
        if platform.system() != "Windows":
            try:
                os.chmod(candidate, 0o755)
            except OSError:
                pass
        return candidate
    raise FileNotFoundError(
        f"ffmpeg binary not found. Expected at {candidate}. "
        f"Download from https://www.gyan.dev/ffmpeg/builds/ "
        f"and place ffmpeg.exe in bin/."
    )


def get_ffprobe_path() -> Optional[str]:
    """Return path to ffprobe, or None if not bundled.

    Caller should handle None gracefully (e.g. skip the duration probe and
    fall back to ffmpeg's own stderr "Duration:" line, which the engine
    already supports).

    The previous implementation fell back to the ffmpeg binary, which is
    wrong: ffmpeg with ffprobe-style arguments either errors out with a
    large exit code (e.g. 2880417800 on Windows) or — worse — succeeds
    with a meaningless duration. Always return None when ffprobe is
    actually missing.
    """
    try:
        ffmpeg = get_ffmpeg_path()
    except FileNotFoundError:
        return None
    name = "ffprobe.exe" if platform.system() == "Windows" else "ffprobe"
    # Try alongside ffmpeg
    here = os.path.dirname(ffmpeg)
    candidate = os.path.join(here, name)
    if os.path.isfile(candidate):
        if platform.system() != "Windows":
            try:
                os.chmod(candidate, 0o755)
            except OSError:
                pass
        return candidate
    return None
