# 自制格式工厂 Spec

## Why
当前缺少一款集成视频、音频、图片三类媒体格式转换的统一桌面工具。系统通过 FFmpeg（音视频）与 Pillow（图片）作为后端转码引擎，结合 PyQt5/PySide6 GUI，为非技术用户提供一键批量转换、可视化参数配置和实时进度反馈能力，并保持与源文件一致或按用户自定义的输出质量。

## What Changes
- 新增桌面应用 `format_factory`，主入口为 `main.py`
- 新增 GUI 模块 `format_factory.ui.main_window`，实现主窗口布局（文件区、格式选择、参数面板、进度区、日志区、输出路径）
- 新增转换引擎 `format_factory.engine.video`（基于 `bin/ffmpeg.exe` 预打包的 FFmpeg 二进制）
- 新增转换引擎 `format_factory.engine.audio`（基于 `bin/ffmpeg.exe` 预打包的 FFmpeg 二进制）
- 新增转换引擎 `format_factory.engine.image`（基于 Pillow，支持 JPG/PNG/GIF/BMP/WebP/TIFF/ICO）
- 新增任务调度 `format_factory.core.task_manager`（队列、并发、状态机、取消）
- 新增工作线程 `format_factory.core.worker`（QThread + signal-slot，符合主线程更新规范）
- 新增日志模块 `format_factory.utils.logger`（QTextEdit 日志面板 + 旋转文件 handler）
- 新增配置模块 `format_factory.utils.config`（JSON 持久化：上次输出路径、常用参数预设）
- 新增 FFmpeg 路径解析 `format_factory.utils.ffmpeg_helper`：优先 `bin/ffmpeg.exe`（Windows）/ `bin/ffmpeg`（macOS/Linux），其次 `_MEIPASS/bin/`（PyInstaller 临时目录）
- 预下载 FFmpeg 静态二进制至 `bin/` 目录并随 PyInstaller 打包进 exe
- 新增打包配置 `pyinstaller.spec`，主入口 `main.py`，绝对导入，`datas=[('bin/*', 'bin')]`，`hiddenimports` 包含 `format_factory.engine.video/audio/image`、`format_factory.core.worker/task_manager`、`format_factory.ui.main_window`

## Impact
- Affected specs: 无（全新项目）
- Affected code: `main.py`, `format_factory/`, `pyinstaller.spec`, `requirements.txt`, `bin/ffmpeg.exe`（或 `bin/ffmpeg`）
- 受影响运行时：Python 3.10+、随包 FFmpeg 二进制（无需用户安装）、Pillow、PyQt5

## ADDED Requirements

### Requirement: 多媒体格式转换能力
系统 SHALL 支持以下格式互转：
- 视频：MP4、AVI、MKV、MOV、FLV、WMV、WebM
- 音频：MP3、WAV、FLAC、AAC、OGG、M4A
- 图片：JPG、PNG、GIF、BMP、WebP、TIFF、ICO

#### Scenario: 视频格式成功转换
- **WHEN** 用户选择 input.mp4 并选择输出格式 MKV
- **THEN** 系统调用 FFmpeg 转码并生成 output.mkv，进度从 0% 推进到 100%

#### Scenario: 图片格式成功转换
- **WHEN** 用户选择 input.png 并选择输出格式 JPG
- **THEN** 系统调用 Pillow 转换并保留用户设定的 JPEG 质量

### Requirement: 自定义转码参数
系统 SHALL 提供参数设置面板：
- 视频：分辨率（预设 480p/720p/1080/4K/原始）、视频比特率（CBR/VBR）、帧率（24/30/60/原始）、编码器（libx264/libx265）、音频比特率、音频采样率、声道数
- 音频：比特率（128/192/320 kbps）、采样率（44.1/48 kHz）、声道（单声道/立体声）
- 图片：质量（1-100）、尺寸（缩放百分比/指定宽高）、保持宽高比开关

#### Scenario: 用户自定义视频分辨率
- **WHEN** 用户在参数面板选择 1280x720 与 30 fps
- **THEN** 系统生成的 FFmpeg 命令包含 `-vf scale=1280:720 -r 30`

### Requirement: 批量文件处理
系统 SHALL 允许通过「添加文件」/「添加文件夹」按钮一次性加入多个文件，并按队列顺序或并发数执行。

#### Scenario: 批量添加并执行
- **WHEN** 用户拖入 5 个文件并点击「开始转换」
- **THEN** 任务管理器依次入队，并发数（默认 2）达到上限时其余任务进入等待

### Requirement: 用户界面布局
主窗口 SHALL 包含：
- 文件列表区（支持拖拽、删除、清空）
- 格式选择下拉菜单（按输入文件类型自动筛选）
- 参数设置面板（动态显示当前格式可配置项）
- 进度显示（每个文件单独进度条 + 总进度条）
- 输出路径设置（默认桌面，可浏览修改）
- 操作按钮：开始、暂停/继续、取消、清空
- 日志面板（INFO/WARN/ERROR 等级区分）

#### Scenario: 拖拽添加文件
- **WHEN** 用户将多个文件拖入文件列表区
- **THEN** 列表显示文件名、大小、检测到的类型、推断的目标格式

### Requirement: 转换稳定性与日志
系统 SHALL 在转换过程中将每条 FFmpeg 输出、Pillow 异常、文件 I/O 错误路由到 GUI 日志面板与 `logs/format_factory_YYYYMMDD.log`（每日轮转，保留 7 天）。

#### Scenario: 转换失败
- **WHEN** FFmpeg 返回非 0 退出码
- **THEN** 任务标记为 FAILED，日志记录 stderr 关键行（最后 20 行），UI 状态置红

### Requirement: 自动打开输出文件夹
系统 SHALL 在「全部任务完成」后弹出提示，用户点击「打开」则用 `QDesktopServices.openUrl(QUrl.fromLocalFile(output_dir))` 打开目录。

#### Scenario: 任务全部完成
- **WHEN** 队列中所有任务均变为 COMPLETED 或 FAILED
- **THEN** 主窗口弹出「转换完成」对话框，含「打开输出文件夹」与「关闭」两个按钮

### Requirement: 跨平台兼容
系统 SHALL 在 Windows 10/11 与 macOS 12+ 上运行；FFmpeg 通过预打包的 `bin/ffmpeg.exe`（Windows）/ `bin/ffmpeg`（macOS）随应用分发，无需用户安装；UI 不依赖任何 Windows 专属 API。

#### Scenario: macOS 启动
- **WHEN** 用户在 macOS 启动应用
- **THEN** 应用通过 `format_factory.utils.ffmpeg_helper.get_ffmpeg_path()` 解析到 `bin/ffmpeg`（或 PyInstaller 解包路径下的同名文件）进行转码，无需用户安装 ffmpeg

### Requirement: FFprobe 同包分发
系统 SHALL 同时打包 `bin/ffprobe.exe`（Windows）/ `bin/ffprobe`（macOS/Linux）。`format_factory.utils.ffmpeg_helper.get_ffprobe_path()` 在 ffprobe 缺失时 SHALL 返回 `None`（而不是错误地回退到 ffmpeg 二进制），以便引擎降级到 ffmpeg stderr 的 `Duration:` 行做 duration 探测。

#### Scenario: ffprobe 缺失
- **WHEN** 用户只把 ffmpeg.exe 放进 bin/ 而没放 ffprobe.exe
- **THEN** 日志明确提示「ffprobe not found in bin/; will recover duration from ffmpeg stderr」，视频/音频转换仍然能完成，进度条从 ffmpeg stderr 的 `Duration:` 恢复后开始正常推进

### Requirement: 子进程管道死锁防护
系统 SHALL 在调用 ffmpeg 时通过 `format_factory.engine._subprocess` 同时启动一个守护线程并发读取 stderr，避免 Windows 管道缓冲（~4KB）填满后 ffmpeg 写 stderr 阻塞主线程读取 stdout 导致死锁。

#### Scenario: 长时间编码无卡死
- **WHEN** ffmpeg 编码一个 30 分钟以上的视频
- **THEN** 进度回调正常推进，用户点击「取消」时 `proc.terminate()` 能在 3 秒内终止子进程，日志面板持续显示 ffmpeg 输出（不再黑屏）

### Requirement: 输出质量控制
系统 SHALL 默认采用「保持源质量」策略：FFmpeg 使用 `-c copy` 不可用时回退到 `-q:a`/`-crf 18`（视频）、Pillow 使用 `quality=95`（图片）。当用户手动修改参数时覆盖默认值。

#### Scenario: 保持源质量
- **WHEN** 用户未修改任何参数
- **THEN** 视频采用 `-crf 18 -preset medium`，音频按源编码透传，图片 quality=95

### Requirement: 任务取消与暂停
系统 SHALL 提供暂停/取消按钮：暂停时向 worker 发送标志位，FFmpeg 子进程收到 SIGTERM（Windows: terminate()），任务置 PAUSED；取消则移除任务并删除部分输出。

#### Scenario: 用户点击取消
- **WHEN** 用户在转换中点击「取消」并确认
- **THEN** 当前任务标记为 CANCELLED，子进程被终止，输出文件删除

### Requirement: 配置文件持久化
系统 SHALL 在用户目录 `.format_factory/config.json` 保存最近一次输出路径、默认并发数、最近使用的参数预设。

#### Scenario: 应用重启
- **WHEN** 用户第二次启动应用
- **THEN** 输出路径、并发数、参数自动恢复为上次值

## MODIFIED Requirements
无（全新项目）。

## REMOVED Requirements
无。

## Out of Scope
- 视频剪辑/合并/水印
- GPU 硬件加速（NVENC/QSV），本期仅 CPU 软编
- 云端转码、移动端
- 视频预览播放器
