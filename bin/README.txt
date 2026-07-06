将此目录放置 ffmpeg 二进制（两个都需要）：
  - Windows: ffmpeg.exe  与  ffprobe.exe
  - macOS/Linux: ffmpeg  与  ffprobe

下载（任选其一）：
  - https://www.gyan.dev/ffmpeg/builds/          （Windows，release 版）
  - https://evermeet.cx/ffmpeg/                  （macOS）
  - https://johnvansickle.com/ffmpeg/             （Linux 静态构建）

注意：ffmpeg 与 ffprobe 必须放在同一目录（bin/）。如果只放 ffmpeg，进度条
会一直停在 0%（转换会成功但 duration 探测失败）。
