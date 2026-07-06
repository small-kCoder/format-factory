"""Application bootstrap: load config, show main window, wire signals."""
import logging
import sys

from PyQt5.QtWidgets import QApplication, QMessageBox

from format_factory.ui.main_window import MainWindow
from format_factory.utils.config import AppConfig
from format_factory.utils.ffmpeg_helper import get_ffmpeg_path
from format_factory.utils.logger import setup_logging


def main() -> int:
    setup_logging()
    log = logging.getLogger("format_factory.app")

    # Verify ffmpeg binary exists; show clear error if not.
    try:
        ffmpeg = get_ffmpeg_path()
        log.info("ffmpeg resolved: %s", ffmpeg)
    except FileNotFoundError as e:
        app = QApplication(sys.argv)
        QMessageBox.critical(
            None, "FFmpeg 缺失",
            f"{e}\n\n请从 https://www.gyan.dev/ffmpeg/builds/ 下载 ffmpeg.exe，"
            f"解压后放到 bin/ 目录后重新启动。",
        )
        return 2

    app = QApplication(sys.argv)
    app.setApplicationName("自制格式工厂")
    app.setOrganizationName("FormatFactory")

    config = AppConfig.load()
    window = MainWindow(config=config)
    window.show()
    return app.exec_()
