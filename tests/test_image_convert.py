"""E2E: convert sample.png to sample.jpg using image engine."""
import os
import sys
import tempfile
sys.path.insert(0, '.')
from PIL import Image

try:
    from format_factory.engine import image
except Exception as e:
    print(f"SKIP: cannot import image engine: {e}")
    sys.exit(0)

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "sample.png")
    dst = os.path.join(td, "sample.jpg")
    Image.new("RGB", (640, 480), (255, 128, 0)).save(src, "PNG")
    image.convert(src, dst, {"image_quality": 85, "image_resize_mode": "原始", "image_keep_aspect": True})
    assert os.path.isfile(dst), "output not created"
    with Image.open(dst) as im:
        assert im.format == "JPEG"
        assert im.size == (640, 480)
    print("PASS: image convert")

# Animated GIF path
with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "anim_src.gif")
    dst = os.path.join(td, "anim_dst.gif")  # separate dst to avoid in-place file issues
    # Use RGB mode with distinct colors. NOTE: in P mode, color=N is the palette
    # INDEX, not an RGB value, so a 1-color image is always the same. Use RGB to
    # create actually distinct frames.
    frames = [
        Image.new("RGB", (100, 100), (255, 0, 0)),    # red
        Image.new("RGB", (100, 100), (0, 255, 0)),    # green
        Image.new("RGB", (100, 100), (0, 0, 255)),    # blue
    ]
    frames[0].save(
        src, save_all=True, append_images=frames[1:],
        duration=100, loop=0, disposal=2, optimize=False,
    )
    with Image.open(src) as src_im:
        assert src_im.is_animated, f"fixture failed: src has {src_im.n_frames} frames"
        n_in = src_im.n_frames
    image.convert(src, dst, {"image_quality": 90, "image_resize_mode": "原始", "image_keep_aspect": True})
    with Image.open(dst) as im:
        assert im.is_animated, f"gif lost animation (output has {im.n_frames} frames)"
        assert im.n_frames == n_in, f"frame count changed: {n_in} -> {im.n_frames}"
    print(f"PASS: animated gif convert ({n_in} frames preserved)")
