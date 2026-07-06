"""Main window for the format factory application."""
import logging
import os
from typing import Optional

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QColor, QDesktopServices, QDragEnterEvent, QDropEvent
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QSpinBox, QStackedWidget,
    QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from format_factory.core.task_manager import ConversionTask, TaskManager, TaskState
from format_factory.ui.complete_dialog import CompleteDialog
from format_factory.utils.config import AppConfig
from format_factory.utils.logger import get_qt_signal, setup_logging

log = logging.getLogger(__name__)

VIDEO_EXTS = {".mp4", ".avi", ".mkv", ".mov", ".flv", ".wmv", ".webm", ".m4v"}
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif", ".ico"}

VIDEO_FORMATS = ["MP4", "AVI", "MKV", "MOV", "FLV", "WMV", "WebM"]
AUDIO_FORMATS = ["MP3", "WAV", "FLAC", "AAC", "OGG", "M4A"]
IMAGE_FORMATS = ["JPG", "PNG", "GIF", "BMP", "WebP", "TIFF", "ICO"]

EXT_TO_KIND = {}
for e in VIDEO_EXTS: EXT_TO_KIND[e] = "video"
for e in AUDIO_EXTS: EXT_TO_KIND[e] = "audio"
for e in IMAGE_EXTS: EXT_TO_KIND[e] = "image"

EXT_TO_DEFAULT_OUT = {
    ".mp4": "mp4", ".avi": "avi", ".mkv": "mkv", ".mov": "mov", ".flv": "flv",
    ".wmv": "wmv", ".webm": "webm", ".m4v": "mp4",
    ".mp3": "mp3", ".wav": "wav", ".flac": "flac", ".aac": "aac",
    ".ogg": "ogg", ".m4a": "m4a",
    ".jpg": "jpg", ".jpeg": "jpg", ".png": "png", ".gif": "gif", ".bmp": "bmp",
    ".webp": "webp", ".tiff": "tiff", ".tif": "tiff", ".ico": "ico",
}


def classify(path: str) -> Optional[str]:
    ext = os.path.splitext(path)[1].lower()
    return EXT_TO_KIND.get(ext)


def suggest_target(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return EXT_TO_DEFAULT_OUT.get(ext, ext.lstrip("."))


class MainWindow(QMainWindow):
    def __init__(self, config: Optional[AppConfig] = None):
        super().__init__()
        self.setWindowTitle("自制格式工厂")
        self.resize(960, 720)
        self.config = config or AppConfig.load()
        self.manager = TaskManager(concurrency=self.config.concurrency)
        self._row_to_task: dict = {}
        self._task_to_row: dict = {}

        setup_logging()
        self._build_ui()
        self._wire()
        self.setAcceptDrops(True)

    # ---- UI construction ----
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # File list
        list_group = QGroupBox("文件列表（可拖拽）")
        lv = QVBoxLayout(list_group)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["文件", "类型", "目标格式", "状态", "进度"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        lv.addWidget(self.table)
        btns = QHBoxLayout()
        self.btn_add_files = QPushButton("添加文件")
        self.btn_add_dir = QPushButton("添加文件夹")
        self.btn_remove = QPushButton("删除选中")
        self.btn_clear = QPushButton("清空")
        btns.addWidget(self.btn_add_files)
        btns.addWidget(self.btn_add_dir)
        btns.addWidget(self.btn_remove)
        btns.addWidget(self.btn_clear)
        btns.addStretch(1)
        lv.addLayout(btns)
        root.addWidget(list_group, 3)

        # Format + params
        mid = QHBoxLayout()
        # Format box
        fmt_group = QGroupBox("目标格式")
        fv = QVBoxLayout(fmt_group)
        self.fmt_combo = QComboBox()
        fv.addWidget(QLabel("所有选中文件将转为："))
        fv.addWidget(self.fmt_combo)
        fv.addStretch(1)
        mid.addWidget(fmt_group, 1)
        # Params box
        param_group = QGroupBox("参数设置")
        pv = QVBoxLayout(param_group)
        self.param_stack = QStackedWidget()
        self.param_stack.addWidget(self._build_video_params())
        self.param_stack.addWidget(self._build_audio_params())
        self.param_stack.addWidget(self._build_image_params())
        pv.addWidget(self.param_stack)
        mid.addWidget(param_group, 2)
        root.addLayout(mid)

        # Output dir
        out_group = QGroupBox("输出路径")
        ov = QHBoxLayout(out_group)
        self.out_edit = QLineEdit(self.config.last_output_dir)
        self.out_btn = QPushButton("浏览…")
        ov.addWidget(self.out_edit, 1)
        ov.addWidget(self.out_btn)
        root.addWidget(out_group)

        # Overall progress + actions
        prog = QHBoxLayout()
        self.lbl_overall = QLabel("就绪")
        self.overall_bar = QProgressBar()
        self.overall_bar.setValue(0)
        prog.addWidget(self.lbl_overall, 1)
        prog.addWidget(self.overall_bar, 2)
        self.btn_start = QPushButton("开始")
        self.btn_pause = QPushButton("暂停")
        self.btn_cancel = QPushButton("取消")
        prog.addWidget(self.btn_start)
        prog.addWidget(self.btn_pause)
        prog.addWidget(self.btn_cancel)
        root.addLayout(prog)

        # Log
        log_group = QGroupBox("日志")
        lgv = QVBoxLayout(log_group)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        lgv.addWidget(self.log_view)
        root.addWidget(log_group, 2)

    def _build_video_params(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        self.v_resolution = QComboBox()
        self.v_resolution.addItems(["原始", "480p", "720p", "1080p", "4K"])
        self.v_fps = QComboBox()
        self.v_fps.addItems(["原始", "24", "30", "60"])
        self.v_encoder = QComboBox()
        self.v_encoder.addItems(["libx264", "libx265"])
        self.v_bitrate = QLineEdit("")
        self.v_bitrate.setPlaceholderText("留空=CRF 18 (默认高质量)")
        self.a_bitrate = QComboBox()
        self.a_bitrate.addItems(["128k", "192k", "256k", "320k"])
        self.a_sample = QComboBox()
        self.a_sample.addItems(["", "44100", "48000"])
        self.a_channels = QComboBox()
        self.a_channels.addItems(["", "mono", "stereo"])
        form.addRow("分辨率:", self.v_resolution)
        form.addRow("帧率:", self.v_fps)
        form.addRow("编码器:", self.v_encoder)
        form.addRow("视频比特率:", self.v_bitrate)
        form.addRow("音频比特率:", self.a_bitrate)
        form.addRow("音频采样率:", self.a_sample)
        form.addRow("声道:", self.a_channels)
        return w

    def _build_audio_params(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        self.au_bitrate = QComboBox()
        self.au_bitrate.addItems(["128k", "192k", "256k", "320k"])
        self.au_sample = QComboBox()
        self.au_sample.addItems(["", "44100", "48000"])
        self.au_channels = QComboBox()
        self.au_channels.addItems(["", "mono", "stereo"])
        form.addRow("比特率:", self.au_bitrate)
        form.addRow("采样率:", self.au_sample)
        form.addRow("声道:", self.au_channels)
        return w

    def _build_image_params(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        self.im_quality = QSpinBox()
        self.im_quality.setRange(1, 100)
        self.im_quality.setValue(self.config.image_quality)
        self.im_resize = QComboBox()
        self.im_resize.addItems(["原始", "25%", "50%", "75%"])
        self.im_keep = QCheckBox("保持宽高比")
        self.im_keep.setChecked(self.config.image_keep_aspect)
        form.addRow("质量(1-100):", self.im_quality)
        form.addRow("缩放:", self.im_resize)
        form.addRow("", self.im_keep)
        return w

    # ---- Wire up ----
    def _wire(self) -> None:
        self.btn_add_files.clicked.connect(self._on_add_files)
        self.btn_add_dir.clicked.connect(self._on_add_dir)
        self.btn_remove.clicked.connect(self._on_remove)
        self.btn_clear.clicked.connect(self._on_clear)
        self.btn_start.clicked.connect(self._on_start)
        self.btn_pause.clicked.connect(self._on_pause)
        self.btn_cancel.clicked.connect(self._on_cancel)
        self.out_btn.clicked.connect(self._on_pick_output)
        self.fmt_combo.currentTextChanged.connect(self._on_format_changed)
        self.table.cellChanged.connect(self._on_cell_changed)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)

        self.manager.task_added.connect(self._on_task_added)
        self.manager.task_started.connect(self._on_task_started)
        self.manager.task_progress.connect(self._on_task_progress)
        self.manager.task_finished.connect(self._on_task_finished)
        self.manager.queue_done.connect(self._on_queue_done)

        get_qt_signal().message.connect(self._append_log)

    def _append_log(self, text: str, level: int) -> None:
        color = "#000000"
        if level >= logging.ERROR: color = "#c00000"
        elif level >= logging.WARNING: color = "#bf7f00"
        elif level >= logging.INFO: color = "#1f3b66"
        self.log_view.append(f'<span style="color:{color}">{text}</span>')

    # ---- Drag and drop ----
    def dragEnterEvent(self, e: QDragEnterEvent) -> None:
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self, e: QDropEvent) -> None:
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if os.path.isdir(p):
                self._scan_dir(p)
            elif os.path.isfile(p):
                self._add_file(p)
        e.acceptProposedAction()

    # ---- Slots: file ops ----
    def _on_add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "选择文件", self.out_edit.text())
        for p in files: self._add_file(p)

    def _on_add_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择文件夹", self.out_edit.text())
        if d: self._scan_dir(d)

    def _on_remove(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rows:
            item = self.table.item(r, 0)
            if item:
                tid = item.data(Qt.UserRole)
                if tid in self._task_to_row:
                    self._task_to_row.pop(tid)
                self._row_to_task.pop(r, None)
            self.table.removeRow(r)
        self._reindex_rows()

    def _on_clear(self) -> None:
        self.table.setRowCount(0)
        self._row_to_task.clear()
        self._task_to_row.clear()
        self.manager.clear()

    def _on_pick_output(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择输出文件夹", self.out_edit.text())
        if d:
            self.out_edit.setText(d)
            self.config.last_output_dir = d
            self.config.save()

    def _scan_dir(self, d: str) -> None:
        for root, _, files in os.walk(d):
            for f in files:
                self._add_file(os.path.join(root, f))

    def _add_file(self, p: str) -> None:
        if not classify(p):
            log.warning("skip unsupported file: %s", p)
            return
        ext = os.path.splitext(p)[1].lower()
        kind = classify(p)
        out_ext = EXT_TO_DEFAULT_OUT.get(ext, ext.lstrip("."))
        out_path = os.path.join(self.out_edit.text(), os.path.splitext(os.path.basename(p))[0] + "." + out_ext)
        params = self._collect_params(kind)
        task = ConversionTask(src=p, dst=out_path, kind=kind, params=params)
        self.manager.add(task)
        # add to table; manager.task_added will update progress UI

    def _on_format_changed(self, fmt: str) -> None:
        """When user changes global target format, update each row's target & dst."""
        if not fmt: return
        for r in range(self.table.rowCount()):
            item = self.table.item(r, 2)
            if item:
                item.setText(fmt.lower())
            tid = self.table.item(r, 0).data(Qt.UserRole)
            # update task.dst
            for t in self.manager.tasks():
                if t.id == tid:
                    base = os.path.splitext(os.path.basename(t.src))[0]
                    t.dst = os.path.join(self.out_edit.text(), base + "." + fmt.lower())
                    break

    def _on_cell_changed(self, row: int, col: int) -> None:
        pass  # placeholder; future per-row format override

    def _on_selection_changed(self) -> None:
        # Switch param panel by first selected row's kind
        rows = self.table.selectionModel().selectedRows()
        if not rows: return
        tid = self.table.item(rows[0].row(), 0).data(Qt.UserRole)
        for t in self.manager.tasks():
            if t.id == tid:
                self._switch_param_panel(t.kind)
                return

    def _switch_param_panel(self, kind: str) -> None:
        idx = {"video": 0, "audio": 1, "image": 2}.get(kind, 0)
        self.param_stack.setCurrentIndex(idx)
        # also fill format combo by kind
        self.fmt_combo.blockSignals(True)
        self.fmt_combo.clear()
        if kind == "video":
            self.fmt_combo.addItems(VIDEO_FORMATS)
        elif kind == "audio":
            self.fmt_combo.addItems(AUDIO_FORMATS)
        else:
            self.fmt_combo.addItems(IMAGE_FORMATS)
        self.fmt_combo.blockSignals(False)

    # ---- Action slots ----
    def _collect_params(self, kind: str) -> dict:
        if kind == "video":
            return {
                "resolution": self.v_resolution.currentText(),
                "fps": self.v_fps.currentText(),
                "encoder": self.v_encoder.currentText(),
                "video_bitrate": self.v_bitrate.text().strip(),
                "audio_bitrate": self.a_bitrate.currentText(),
                "audio_sample_rate": self.a_sample.currentText(),
                "audio_channels": self.a_channels.currentText(),
            }
        if kind == "audio":
            return {
                "audio_bitrate": self.au_bitrate.currentText(),
                "audio_sample_rate": self.au_sample.currentText(),
                "audio_channels": self.au_channels.currentText(),
            }
        return {
            "image_quality": self.im_quality.value(),
            "image_resize_mode": self.im_resize.currentText(),
            "image_keep_aspect": self.im_keep.isChecked(),
        }

    def _on_start(self) -> None:
        # Update params on all pending tasks from current UI
        for t in self.manager.tasks():
            if t.state == TaskState.PENDING:
                t.params = self._collect_params(t.kind)
        # Save config
        self.config.last_output_dir = self.out_edit.text()
        self.config.image_quality = self.im_quality.value()
        self.config.image_keep_aspect = self.im_keep.isChecked()
        self.config.save()
        self.manager.start()
        self.lbl_overall.setText("转换中…")

    def _on_pause(self) -> None:
        self.manager.pause()
        self.lbl_overall.setText("已暂停")

    def _on_cancel(self) -> None:
        if QMessageBox.question(self, "确认", "取消所有任务？") == QMessageBox.Yes:
            self.manager.cancel_all()
            self.lbl_overall.setText("已取消")

    # ---- TaskManager slots ----
    def _on_task_added(self, task_id: str) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        for t in self.manager.tasks():
            if t.id == task_id:
                self.table.setItem(r, 0, QTableWidgetItem(t.basename))
                self.table.item(r, 0).setData(Qt.UserRole, task_id)
                self.table.setItem(r, 1, QTableWidgetItem(t.kind))
                out_ext = os.path.splitext(t.dst)[1].lstrip(".")
                self.table.setItem(r, 2, QTableWidgetItem(out_ext))
                self.table.setItem(r, 3, QTableWidgetItem(t.state.value))
                bar = QProgressBar()
                bar.setValue(0)
                self.table.setCellWidget(r, 4, bar)
                self._row_to_task[r] = task_id
                self._task_to_row[task_id] = r
                break

    def _on_task_started(self, task_id: str) -> None:
        r = self._task_to_row.get(task_id)
        if r is None: return
        self.table.item(r, 3).setText("运行中")

    def _on_task_progress(self, task_id: str, pct: float) -> None:
        r = self._task_to_row.get(task_id)
        if r is None: return
        bar = self.table.cellWidget(r, 4)
        if bar: bar.setValue(int(pct * 100))
        # Update overall
        total = len(self.manager.tasks())
        done = sum(1 for t in self.manager.tasks() if t.state in (TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED))
        running = [t for t in self.manager.tasks() if t.state == TaskState.RUNNING]
        avg = sum(t.progress for t in running) / max(1, len(running))
        self.overall_bar.setValue(int((done + avg) / max(1, total) * 100))

    def _on_task_finished(self, task_id: str, success: bool, message: str) -> None:
        r = self._task_to_row.get(task_id)
        if r is None: return
        for t in self.manager.tasks():
            if t.id == task_id:
                self.table.item(r, 3).setText(t.state.value)
                if not success:
                    self.table.item(r, 3).setForeground(QColor("#c00000"))
                else:
                    self.table.item(r, 3).setForeground(QColor("#008000"))
                bar = self.table.cellWidget(r, 4)
                if bar:
                    bar.setValue(100 if success else bar.value())
                break
        # Recompute overall
        total = len(self.manager.tasks())
        done = sum(1 for t in self.manager.tasks() if t.state in (TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED))
        self.overall_bar.setValue(int(done / max(1, total) * 100))

    def _on_queue_done(self) -> None:
        self.lbl_overall.setText("全部完成")
        succeeded = sum(1 for t in self.manager.tasks() if t.state == TaskState.COMPLETED)
        failed = sum(1 for t in self.manager.tasks() if t.state == TaskState.FAILED)
        dlg = CompleteDialog(succeeded=succeeded, failed=failed,
                              output_dir=self.out_edit.text(), parent=self)
        dlg.exec_()

    def _reindex_rows(self) -> None:
        new_map = {}
        for new_r in range(self.table.rowCount()):
            it = self.table.item(new_r, 0)
            if it:
                tid = it.data(Qt.UserRole)
                new_map[new_r] = tid
        self._row_to_task = new_map
        self._task_to_row = {v: k for k, v in new_map.items()}

    def closeEvent(self, e) -> None:
        # Save config snapshot
        self.config.last_output_dir = self.out_edit.text()
        self.config.save()
        super().closeEvent(e)
