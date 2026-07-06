"""Dialog shown when all queued tasks reach a terminal state."""
try:
    from PyQt5.QtCore import QUrl
    from PyQt5.QtGui import QDesktopServices
except ImportError:  # PyQt5 exposes QDesktopServices under QtGui on some builds
    from PyQt5.QtCore import QUrl
    from PyQt5.QtWidgets import QDesktopServices  # type: ignore[attr-defined]

from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


class CompleteDialog(QDialog):
    def __init__(self, succeeded: int = 0, failed: int = 0,
                 output_dir: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("转换完成")
        self.output_dir = output_dir
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"成功 {succeeded} 个，失败 {failed} 个。"))
        btns = QHBoxLayout()
        self.btn_open = QPushButton("打开输出文件夹")
        self.btn_close = QPushButton("关闭")
        btns.addStretch(1)
        btns.addWidget(self.btn_open)
        btns.addWidget(self.btn_close)
        layout.addLayout(btns)
        self.btn_open.clicked.connect(self._open)
        self.btn_close.clicked.connect(self.reject)

    def _open(self) -> None:
        if self.output_dir:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.output_dir))
        self.accept()
