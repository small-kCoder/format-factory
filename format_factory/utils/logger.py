"""Logger that writes to both rotating file and Qt log panel (via signal)."""
import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler
from typing import Optional

from PyQt5.QtCore import QObject, pyqtSignal


class _QtLogSignal(QObject):
    message = pyqtSignal(str, int)  # formatted_text, level


_qt_signal: Optional[_QtLogSignal] = None


def get_qt_signal() -> _QtLogSignal:
    global _qt_signal
    if _qt_signal is None:
        _qt_signal = _QtLogSignal()
    return _qt_signal


class _QtHandler(logging.Handler):
    """Emit formatted log records through a Qt signal (thread-safe)."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = self.format(record)
            get_qt_signal().message.emit(text, record.levelno)
        except Exception:
            self.handleError(record)


def setup_logging(log_dir: Optional[str] = None) -> logging.Logger:
    """Initialize root logger with file + qt handlers. Idempotent."""
    root = logging.getLogger()
    if getattr(setup_logging, "_done", False):
        return root
    root.setLevel(logging.INFO)
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    if log_dir is None:
        log_dir = os.path.join(os.path.expanduser("~"), ".format_factory", "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(
        log_dir, f"format_factory_{datetime.now():%Y%m%d}.log"
    )
    fh = RotatingFileHandler(log_file, maxBytes=2 * 1024 * 1024, backupCount=7, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    qh = _QtHandler()
    qh.setFormatter(fmt)
    root.addHandler(qh)
    setup_logging._done = True  # type: ignore[attr-defined]
    return root
