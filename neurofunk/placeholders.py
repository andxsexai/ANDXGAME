"""Generate palette stills when real photographs are not yet available."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .spec import HEIGHT, WIDTH


def _rgb(hex_color):
    value = hex_color.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def render_still(scene, target):
    palette = scene["palette"]["colors"]
    colors = [_rgb(item) for item in palette]
    image = Image.new("RGB", (WIDTH, HEIGHT), colors[0])
    draw = ImageDraw.Draw(image, "RGBA")
    for index, color in enumerate(colors):
        y0 = int(HEIGHT * index / len(colors))
        y1 = int(HEIGHT * (index + 1) / len(colors))
        draw.rectangle((0, y0, WIDTH, y1), fill=color + (255,))
    cx = WIDTH // 2
    cy = int(HEIGHT * (0.38 + (scene["number"] % 7) * 0.03))
    radius = 70 + (scene["number"] % 11) * 6
    glow = colors[scene["number"] % len(colors)]
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=glow + (180,))
    band_y = int(HEIGHT * 0.72)
    draw.rectangle((24, band_y, WIDTH - 24, band_y + 10), fill=colors[-1] + (220,))
    image = image.filter(ImageFilter.GaussianBlur(radius=0.6))
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    image.save(target, format="PNG")
    return target


def render_range(clip, folder, numbers=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for scene in clip["scenes"]:
        if numbers and scene["number"] not in numbers:
            continue
        path = folder / f"{scene['number']:03d}.png"
        render_still(scene, path)
        written.append(path)
    return written
