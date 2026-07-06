"""QRunnable wrapper that runs one ConversionTask in a thread pool thread."""
import logging
import os
import traceback
from typing import Optional

from PyQt5.QtCore import QObject, QRunnable, pyqtSignal

from format_factory.core.task_manager import ConversionTask, TaskState

log = logging.getLogger(__name__)


class _WorkerSignals(QObject):
    progress = pyqtSignal(str, float)              # task_id, pct
    finished = pyqtSignal(str, bool, str)          # task_id, success, message


class ConversionWorker(QRunnable):
    def __init__(self, task: ConversionTask):
        super().__init__()
        self.task = task
        self.signals = _WorkerSignals()

    def run(self) -> None:  # type: ignore[override]
        t = self.task
        try:
            os.makedirs(os.path.dirname(os.path.abspath(t.dst)) or ".", exist_ok=True)
            cb_prog = lambda pct: self.signals.progress.emit(t.id, pct)
            cb_log = lambda line: log.info("[%s] %s", t.id, line)

            if t.kind == "video":
                from format_factory.engine.video import convert
            elif t.kind == "audio":
                from format_factory.engine.audio import convert
            elif t.kind == "image":
                from format_factory.engine.image import convert
            else:
                raise ValueError(f"unknown task kind: {t.kind}")

            convert(t.src, t.dst, t.params, cb_prog, cb_log, t.cancel_flag)
            if t.cancel_flag.is_set():
                if t.state != TaskState.PAUSED:
                    t.state = TaskState.CANCELLED
                self.signals.finished.emit(t.id, False, "cancelled")
            else:
                self.signals.finished.emit(t.id, True, "ok")
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
            log.error("task %s failed: %s\n%s", t.id, err, traceback.format_exc())
            self.signals.finished.emit(t.id, False, err)
