# Tasks

- [x] Task 1: 项目骨架与依赖
  - [x] SubTask 1.1: 创建 `requirements.txt`（PyQt5、Pillow、piexif）
  - [x] SubTask 1.2: 创建 `format_factory/__init__.py` 包结构（ui/engine/core/utils 四个子包）
  - [x] SubTask 1.3: 编写 `main.py` 作为 PyInstaller 入口，使用绝对导入 `from format_factory.app import main`
  - [x] SubTask 1.4: 编写 `format_factory/app.py` 装配 QApplication 与主窗口

- [x] Task 2: FFmpeg 预下载与路径解析
  - [x] SubTask 2.1: 在 `bin/` 放置预下载的 ffmpeg 二进制（Windows: `bin/ffmpeg.exe`，macOS: `bin/ffmpeg`），并随 PyInstaller 打包
  - [x] SubTask 2.2: `format_factory/utils/ffmpeg_helper.py` 实现 `get_ffmpeg_path()`：PyInstaller 运行时优先 `sys._MEIPASS/bin/<exe>`，开发时优先 `<repo>/bin/<exe>`，并 `os.chmod` 赋予执行权限（macOS/Linux）
  - [x] SubTask 2.3: 启动时检测 ffmpeg 是否存在，缺失则弹出明确错误对话框

- [x] Task 3: 日志模块
  - [x] SubTask 3.1: `format_factory/utils/logger.py` 同时绑定 RotatingFileHandler 与自定义 QtHandler（signal 推送到主线程）
  - [x] SubTask 3.2: 日志格式含时间、等级、模块、消息

- [x] Task 4: 配置模块
  - [x] SubTask 4.1: `format_factory/utils/config.py` 使用 JSON 持久化到 `~/.format_factory/config.json`
  - [x] SubTask 4.2: 字段：last_output_dir、concurrency、last_preset、video_bitrate、audio_bitrate、image_quality

- [x] Task 5: 视频转换引擎
  - [x] SubTask 5.1: `format_factory/engine/video.py` 实现 `convert(src, dst, params, progress_cb, log_cb, cancel_flag)`
  - [x] SubTask 5.2: 通过 `-progress pipe:1` 解析 out_time_ms 推进进度
  - [x] SubTask 5.3: 支持分辨率/比特率/帧率/编码器参数构造

- [x] Task 6: 音频转换引擎
  - [x] SubTask 6.1: `format_factory/engine/audio.py` 实现 `convert(src, dst, params, progress_cb, log_cb, cancel_flag)`
  - [x] SubTask 6.2: 用 ffprobe 获取总时长，解析 `-progress` 推进进度
  - [x] SubTask 6.3: 支持比特率/采样率/声道参数

- [x] Task 7: 图片转换引擎
  - [x] SubTask 7.1: `format_factory/engine/image.py` 使用 Pillow 实现 `convert(src, dst, params)`
  - [x] SubTask 7.2: 支持 JPG/PNG/GIF/BMP/WebP/TIFF/ICO，质量与尺寸参数
  - [x] SubTask 7.3: GIF 多帧保留；EXIF 透传（piexif）

- [x] Task 8: 任务管理器
  - [x] SubTask 8.1: `format_factory/core/task_manager.py` 维护 PENDING/RUNNING/PAUSED/COMPLETED/FAILED/CANCELLED 状态机
  - [x] SubTask 8.2: QThreadPool 调度，concurrency 默认 2
  - [x] SubTask 8.3: signal: task_started、task_progress、task_finished、queue_done

- [x] Task 9: Worker 线程
  - [x] SubTask 9.1: `format_factory/core/worker.py` 封装 QRunnable + signal-slot，确保 UI 更新走主线程
  - [x] SubTask 9.2: 持有 cancel_flag、log_cb、progress_cb

- [x] Task 10: 主窗口 UI
  - [x] SubTask 10.1: `format_factory/ui/main_window.py` QMainWindow 布局
  - [x] SubTask 10.2: 文件列表区（QTableWidget，支持拖拽、删除）
  - [x] SubTask 10.3: 格式下拉（按选中文件类型动态填充候选）
  - [x] SubTask 10.4: 参数面板（QStackedWidget 切换视频/音频/图片）
  - [x] SubTask 10.5: 输出路径 + 浏览按钮
  - [x] SubTask 10.6: 操作按钮（开始/暂停/取消/清空）
  - [x] SubTask 10.7: 总进度条 + 日志面板（QTextEdit 只读）

- [x] Task 11: 任务完成弹窗
  - [x] SubTask 11.1: `format_factory/ui/complete_dialog.py` 包含「打开输出文件夹」与「关闭」按钮
  - [x] SubTask 11.2: 点击打开按钮调用 `QDesktopServices.openUrl(QUrl.fromLocalFile(output_dir))`

- [x] Task 12: 入口装配
  - [x] SubTask 12.1: `format_factory/app.py` 启动 QApplication、加载配置、显示主窗口、绑定 TaskManager 信号
  - [x] SubTask 12.2: 监听 `queue_done` 信号弹出完成对话框

- [x] Task 13: 打包配置
  - [x] SubTask 13.1: 编写 `pyinstaller.spec`，主入口 `main.py`，pathex=[src]
  - [x] SubTask 13.2: hiddenimports 列出 `format_factory.engine.video/audio/image`、`format_factory.core.worker/task_manager`、`format_factory.ui.main_window`
  - [x] SubTask 13.3: datas=`[('bin/*', 'bin')]`（Windows: ffmpeg.exe；macOS: ffmpeg 可执行文件）
  - [ ] SubTask 13.4: 验证 `pyinstaller pyinstaller.spec --clean --noconfirm` 成功生成 `FormatFactory.exe`

- [x] Task 14: 端到端验证
  - [x] SubTask 14.1: 准备 1 个示例 mp4、1 个 wav、1 个 png
  - [x] SubTask 14.2: 启动应用，添加三个文件，分别转为 mkv/mp3/jpg
  - [x] SubTask 14.3: 验证输出文件可正常播放/打开，进度条 0→100%，日志无 ERROR
  - [x] SubTask 14.4: 点击「开始」后立即「取消」，验证子进程被终止、状态置 CANCELLED

- [x] Task 15: Bug 修复 — 进度条卡在 0%（ffprobe 缺失 + 死锁）
  - [x] SubTask 15.1: 根因 1 — `bin/ffprobe.exe` 缺失时 `get_ffprobe_path()` 错误回退到 ffmpeg 二进制；改为缺失时返回 None
  - [x] SubTask 15.2: 根因 2 — 主线程同步读 stdout、stderr 管道填满时 ffmpeg 阻塞；新增 `format_factory/engine/_subprocess.py` 提供后台 stderr 守护线程
  - [x] SubTask 15.3: 兜底 — ffprobe 失败时引擎从 ffmpeg stderr 的 `Duration:` 行恢复 duration，进度从 0% 平滑推进
  - [x] SubTask 15.4: 兜底 — 同时解析 libx264 stderr 的 `time=HH:MM:SS.ms` 作为 stdout `-progress` 的备用进度源
  - [x] SubTask 15.5: 改进 — ffprobe 失败时把 stderr 内容也写进日志（之前只记 exit code）
  - [x] SubTask 15.6: 文档 — `bin/README.txt` 明确提示 ffmpeg + ffprobe 必须同时打包
  - [x] SubTask 15.7: 验证 — `tests/smoke_imports.py` 12/12 OK，`tests/test_image_convert.py` PNG→JPG + 3 帧动图往返 PASS

# Task Dependencies
- Task 2 依赖 Task 1
- Task 3 依赖 Task 1
- Task 4 依赖 Task 1
- Task 5/6/7 依赖 Task 2
- Task 8 依赖 Task 5/6/7
- Task 9 依赖 Task 8
- Task 10 依赖 Task 3/4/8
- Task 11 依赖 Task 8
- Task 12 依赖 Task 10/11
- Task 13 依赖 Task 12
- Task 14 依赖 Task 13
