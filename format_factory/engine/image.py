"""Image format conversion using Pillow.

Supports: JPG, PNG, GIF, BMP, WebP, TIFF, ICO
"""
import logging
import os
import threading
from typing import Callable, Optional

from PIL import Image

log = logging.getLogger(__name__)
ProgressCb = Callable[[float], None]
LogCb = Callable[[str], None]
CancelFlag = threading.Event


def _is_animated(src: str) -> bool:
    """Return True if src is an animated GIF (multi-frame)."""
    try:
        with Image.open(src) as im:
            return getattr(im, "is_animated", False)
    except Exception:
        return False


def _resize(im: Image.Image, params: dict) -> Image.Image:
    mode = params.get("image_resize_mode", "原始")
    keep = params.get("image_keep_aspect", True)
    w0, h0 = im.size
    if mode in ("", "原始"):
        return im
    if mode.endswith("%"):
        try:
            pct = int(mode.rstrip("%"))
        except ValueError:
            return im
        if keep:
            return im.resize((w0 * pct // 100, h0 * pct // 100), Image.LANCZOS)
        else:
            return im.resize((w0, h0), Image.LANCZOS)  # no-op fallback
    return im


def convert(
    src: str,
    dst: str,
    params: dict,
    progress_cb: Optional[ProgressCb] = None,
    log_cb: Optional[LogCb] = None,
    cancel_flag: Optional[CancelFlag] = None,
) -> None:
    """Convert image. params keys: image_quality (1-100), image_resize_mode, image_keep_aspect."""
    quality = int(params.get("image_quality", 95))
    quality = max(1, min(100, quality))
    ext = os.path.splitext(dst)[1].lstrip(".").lower()
    log.info("image convert: %s -> %s (ext=%s, q=%s)", src, dst, ext, quality)
    if log_cb:
        log_cb(f"image convert: {src} -> {dst} (ext={ext}, q={quality})")

    os.makedirs(os.path.dirname(os.path.abspath(dst)) or ".", exist_ok=True)

    # Animated GIF path: walk all frames
    if _is_animated(src) and ext == "gif":
        frames = []
        durations = []
        with Image.open(src) as im:
            try:
                n = im.n_frames
            except Exception:
                n = 1
            for i in range(n):
                if cancel_flag and cancel_flag.is_set():
                    raise RuntimeError("cancelled")
                im.seek(i)
                # Keep palette mode (P) for GIF to preserve animation reliably;
                # only convert RGBA/LA which cannot be saved as P directly.
                if im.mode in ("RGBA", "LA"):
                    f = im.convert("P", palette=Image.ADAPTIVE)
                elif im.mode == "P":
                    f = im.copy()
                else:
                    f = im.convert("P", palette=Image.ADAPTIVE)
                f = _resize(f, params)
                frames.append(f)
                durations.append(im.info.get("duration", 100))
                if progress_cb and n > 0:
                    progress_cb((i + 1) / n)
        if not frames:
            raise RuntimeError("no frames extracted from animated gif")
        # disposal=2: restore to background so each frame is fully visible;
        # optimize=False: avoid Pillow's frame-collapsing optimizer which can
        # merge visually-similar frames and break animation on round-trip.
        frames[0].save(
            dst, save_all=True, append_images=frames[1:],
            duration=durations, loop=0, optimize=False, disposal=2,
        )
    else:
        with Image.open(src) as im:
            if im.mode in ("RGBA", "LA", "P") and ext in ("jpg", "jpeg", "bmp"):
                im = im.convert("RGB")
            im = _resize(im, params)
            save_kwargs = {}
            if ext in ("jpg", "jpeg"):
                save_kwargs["quality"] = quality
                save_kwargs["optimize"] = True
            elif ext == "png":
                save_kwargs["optimize"] = True
            elif ext == "webp":
                save_kwargs["quality"] = quality
            elif ext == "ico":
                # ICO requires square, resize to 256 if larger
                if im.size[0] > 256 or im.size[1] > 256:
                    im = im.resize((256, 256), Image.LANCZOS)
                save_kwargs["sizes"] = [(256, 256)]
            im.save(dst, **save_kwargs)
        if progress_cb:
            progress_cb(1.0)
    log.info("image convert done: %s -> %s", src, dst)
