"""Decode by content. Keep the user's files untouched, even for animations."""
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from settings import LIMIT

SUFFIX = {"JPEG": ".jpg", "PNG": ".png", "GIF": ".gif", "WEBP": ".webp",
          "BMP": ".bmp", "TIFF": ".tif"}
SUPPORTED = frozenset(SUFFIX.values()) | {".jpeg", ".jpe", ".jfif", ".apng", ".tiff"}


def _gif_frame(rgba):
    # Use a single transparent palette index for the composited full frames.
    rgb = rgba.convert("RGB").quantize(colors=255)
    alpha = rgba.getchannel("A").point(lambda a: 255 if a < 128 else 0)
    rgb.paste(255, mask=alpha)
    rgb.info["transparency"] = 255
    return rgb


def _animation(im, dest, size):
    fmt = im.format
    options = {"loop": im.info["loop"]} if "loop" in im.info else {}
    poster = bool(im.info.get("default_image"))
    frames, times = [], []
    if im.n_frames * size[0] * size[1] > 96_000_000:
        raise ValueError("动图帧数过多，缩放需要的内存超出限制")
    for i in range(im.n_frames):
        im.seek(i)
        frame = im.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
        frames.append(_gif_frame(frame) if fmt == "GIF" else frame)
        if i or not poster:
            times.append(im.info.get("duration", 100))
    if fmt == "GIF":
        options.update(disposal=2, transparency=255, background=255, optimize=False)
    elif fmt == "PNG":
        options.update(default_image=poster, disposal=0, blend=0)
    elif fmt == "WEBP":
        options.update(lossless=True)
    frames[0].save(dest, format=fmt, save_all=True, append_images=frames[1:],
                   duration=times, **options)


def prepare_image(source: Path, stage: Path, number: int):
    """Write to a private staging folder and return the path, width and height."""
    with Image.open(source) as im:
        fmt = im.format
        if fmt not in SUFFIX:
            raise ValueError(f"不支持实际格式 {fmt}")
        suffix = SUFFIX[fmt]
        if source.suffix.lower() in Image.registered_extensions() and (
            Image.registered_extensions()[source.suffix.lower()] == fmt
        ):
            suffix = source.suffix
        dest = stage / f"{number}{suffix}"
        animated = getattr(im, "is_animated", False)
        if fmt == "TIFF" and animated:
            raise ValueError("不支持多页 TIFF")
        oriented = not animated and im.getexif().get(274, 1) != 1
        if max(im.size) <= LIMIT and not oriented:
            shutil.copyfile(source, dest)
            return dest, *im.size
        if animated:
            scale = LIMIT / max(im.size)
            size = tuple(max(1, round(x * scale)) for x in im.size)
            _animation(im, dest, size)
            return dest, *size
        frame = ImageOps.exif_transpose(im)
        if frame.mode in ("P", "LA") or "transparency" in frame.info:
            frame = frame.convert("RGBA")
        frame.thumbnail((LIMIT, LIMIT), Image.Resampling.LANCZOS)
        opts = {"quality": 95} if fmt in ("JPEG", "WEBP") else {}
        frame.save(dest, format=fmt, **opts)
        return dest, *frame.size


def sample_frames(path: Path):
    """Evenly sample up to 5 frames, compositing transparency on white."""
    frames = []
    with Image.open(path) as im:
        start = int(bool(im.info.get("default_image")))
        last = getattr(im, "n_frames", 1) - 1
        for i in np.linspace(start, last, min(5, last + 1 - start)).round().astype(int):
            im.seek(int(i))
            frame = im.convert("RGBA")
            bg = Image.new("RGB", im.size, "white")
            bg.paste(frame, mask=frame.getchannel("A"))
            frames.append(np.asarray(bg.resize((224, 224), Image.Resampling.BILINEAR)))
    return np.stack(frames)
