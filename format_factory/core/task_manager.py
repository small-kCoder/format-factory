"""Task queue & state machine, scheduled via QThreadPool."""
import logging
import os
import threading
import time
import uuid
from enum import Enum
from typing import Optional

from PyQt5.QtCore import QObject, pyqtSignal, QThreadPool

log = logging.getLogger(__name__)


class TaskState(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ConversionTask:
    """One file-conversion job."""

    def __init__(self, src: str, dst: str, kind: str, params: dict):
        self.id = uuid.uuid4().hex[:8]
        self.src = src
        self.dst = dst
        self.kind = kind  # 'video' | 'audio' | 'image'
        self.params = params or {}
        self.state = TaskState.PENDING
        self.progress = 0.0
        self.error: Optional[str] = None
        self.cancel_flag = threading.Event()
        self._worker: Optional[ConversionWorker] = None

    @property
    def basename(self) -> str:
        return os.path.basename(self.src)


class TaskManager(QObject):
    task_added = pyqtSignal(str)            # task_id
    task_started = pyqtSignal(str)          # task_id
    task_progress = pyqtSignal(str, float)  # task_id, 0-1
    task_finished = pyqtSignal(str, bool, str)  # task_id, success, message
    queue_done = pyqtSignal()               # all terminal

    def __init__(self, concurrency: int = 2, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._tasks: list = []
        self._pool = QThreadPool()
        self._pool.setMaxThreadCount(max(1, concurrency))
        self._running = False
        self._inflight = 0

    def set_concurrency(self, n: int) -> None:
        self._pool.setMaxThreadCount(max(1, n))

    def add(self, task: ConversionTask) -> None:
        self._tasks.append(task)
        self.task_added.emit(task.id)
        log.info("task added: %s (%s -> %s)", task.id, task.src, task.dst)

    def add_many(self, tasks: list) -> None:
        for t in tasks:
            self.add(t)

    def clear(self) -> None:
        """Remove pending tasks only. Running ones continue."""
        self._tasks = [t for t in self._tasks if t.state in (TaskState.RUNNING, TaskState.PAUSED)]
        self._dispatch()

    def start(self) -> None:
        self._running = True
        self._dispatch()

    def pause(self) -> None:
        """Signal all RUNNING tasks to pause (terminate subprocess)."""
        for t in self._tasks:
            if t.state == TaskState.RUNNING:
                t.cancel_flag.set()
                t.state = TaskState.PAUSED

    def cancel_all(self) -> None:
        for t in self._tasks:
            if t.state in (TaskState.PENDING, TaskState.RUNNING, TaskState.PAUSED):
                t.cancel_flag.set()
                if t.state != TaskState.PAUSED:
                    t.state = TaskState.CANCELLED

    def tasks(self) -> list:
        return list(self._tasks)

    def _dispatch(self) -> None:
        if not self._running:
            return
        max_n = self._pool.maxThreadCount()
        for t in self._tasks:
            if self._inflight >= max_n:
                break
            if t.state != TaskState.PENDING:
                continue
            t.state = TaskState.RUNNING
            self._inflight += 1
            self.task_started.emit(t.id)
            from format_factory.core.worker import ConversionWorker
            worker = ConversionWorker(t)
            t._worker = worker
            worker.signals.progress.connect(self._on_progress)
            worker.signals.finished.connect(self._on_finished)
            self._pool.start(worker)
        if self._inflight == 0 and self._all_terminal():
            self._running = False
            self.queue_done.emit()

    def _on_progress(self, task_id: str, pct: float) -> None:
        self.task_progress.emit(task_id, pct)

    def _on_finished(self, task_id: str, success: bool, message: str) -> None:
        t = self._find(task_id)
        if t is None:
            return
        if not success:
            if t.state != TaskState.PAUSED and t.state != TaskState.CANCELLED:
                t.state = TaskState.FAILED
            t.error = message
        else:
            t.state = TaskState.COMPLETED
            t.progress = 1.0
        self._inflight -= 1
        self.task_finished.emit(t.id, success, message)
        # Clean up cancelled partial output
        if t.state == TaskState.CANCELLED and os.path.exists(t.dst):
            try:
                os.remove(t.dst)
            except OSError:
                pass
        self._dispatch()

    def _all_terminal(self) -> bool:
        return all(t.state in (TaskState.COMPLETED, TaskState.FAILED,
                               TaskState.CANCELLED) for t in self._tasks)

    def _find(self, task_id: str) -> Optional[ConversionTask]:
        for t in self._tasks:
            if t.id == task_id:
                return t
        return None
