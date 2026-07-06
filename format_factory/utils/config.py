"""JSON-backed user configuration."""
import json
import os
from dataclasses import dataclass, asdict, field

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".format_factory")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")


@dataclass
class AppConfig:
    last_output_dir: str = os.path.join(os.path.expanduser("~"), "Desktop")
    concurrency: int = 2
    video_bitrate: str = ""  # empty = use ffmpeg default (crf 18)
    video_resolution: str = "原始"
    video_fps: str = "原始"
    video_encoder: str = "libx264"
    audio_bitrate: str = "192k"
    audio_sample_rate: str = "44100"
    audio_channels: str = "stereo"
    image_quality: int = 95
    image_resize_mode: str = "原始"  # 原始 / 50% / 75% / 自定义
    image_keep_aspect: bool = True

    @classmethod
    def load(cls) -> "AppConfig":
        if not os.path.isfile(CONFIG_PATH):
            cfg = cls()
            cfg.save()
            return cfg
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            cfg = cls()
            for k, v in data.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)
            return cfg
        except (json.JSONDecodeError, OSError):
            return cls()

    def save(self) -> None:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_PATH)
