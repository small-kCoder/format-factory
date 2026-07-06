# 自制格式工厂 / DIY Format Factory

一个用 Python + PyQt5 + FFmpeg + Pillow 写的桌面转码工具，支持视频/音频/图片三类媒体格式互转、批量处理、自定义参数、实时进度、暂停取消。

## 功能

- **视频转码**：MP4 / AVI / MKV / MOV / FLV / WMV / WebM（基于 `bin/ffmpeg.exe`）
- **音频转码**：MP3 / WAV / FLAC / AAC / OGG / M4A
- **图片转码**：JPG / PNG / GIF / BMP / WebP / TIFF / ICO（保留多帧 GIF 与 EXIF）
- **批量处理**：拖拽 / 按钮 / 文件夹三种入口，默认并发 2
- **参数面板**：视频分辨率/帧率/编码器/码率，音频比特率/采样率/声道，图片质量/缩放
- **进度显示**：单文件进度条 + 总进度条；ffprobe 失败时自动从 ffmpeg stderr 恢复 duration
- **子进程防护**：后台守护线程并发读 stderr，避免 Windows 管道缓冲填满导致死锁
- **完成弹窗**：一键打开输出文件夹
- **配置持久化**：`~/.format_factory/config.json` 保存上次输出路径与默认参数

## 准备 FFmpeg / FFprobe

把以下两个二进制放到 `bin/` 目录（**两者都需要**，ffprobe 缺失会回退到 ffmpeg stderr 探测，进度也能正常工作）：

| 平台 | 文件 |
|---|---|
| Windows | `bin/ffmpeg.exe` 与 `bin/ffprobe.exe` |
| macOS/Linux | `bin/ffmpeg` 与 `bin/ffprobe` |

下载（任选其一）：

- https://www.gyan.dev/ffmpeg/builds/ （Windows release 版）
- https://evermeet.cx/ffmpeg/ （macOS）
- https://johnvansickle.com/ffmpeg/ （Linux 静态构建）

## 安装与运行

```bash
pip install -r requirements.txt

# 开发调试
python main.py

# 打包 Windows EXE（生成 dist/FormatFactory/FormatFactory.exe）
build.bat
```

## 项目结构

```
main.py                         # PyInstaller 入口，绝对导入
format_factory/
  app.py                        # 启动装配
  ui/
    main_window.py              # 主窗口
    complete_dialog.py          # 完成后弹窗
  engine/
    video.py                    # 视频转码（FFmpeg -progress pipe:1）
    audio.py                    # 音频转码
    image.py                    # 图片转码（Pillow）
    _subprocess.py              # 并发 stderr 守护线程（防死锁）
  core/
    task_manager.py             # 任务队列与状态机
    worker.py                   # QRunnable + signal-slot
  utils/
    ffmpeg_helper.py            # ffmpeg / ffprobe 路径解析
    logger.py                   # RotatingFileHandler + Qt 日志面板
    config.py                   # JSON 配置
bin/                            # ffmpeg.exe 与 ffprobe.exe 放这里
pyinstaller.spec                # PyInstaller 配置（onedir）
requirements.txt
tests/
  smoke_imports.py
  test_image_convert.py
```

## 验证

```bash
python tests/smoke_imports.py        # 12/12 模块导入通过
python tests/test_image_convert.py   # PNG→JPG + 3 帧动图 GIF 往返保留
```

## License

MIT
