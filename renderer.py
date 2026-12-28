"""One local image → one silent shot. No model discovery or download step."""
from io import BytesIO
import fcntl
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

from PIL import Image, ImageOps

ROOT = Path.home() / "Movies/KEDR-Local-Video"
CLI = ROOT / "ltx-2-mlx/.venv/bin/ltx-2-mlx"
HUB = ROOT / "model-cache/hub"
MODEL = HUB / "models--dgrauet--ltx-2.3-mlx-q4/snapshots/f306259444116d71927188af2fbbf7fdc1a8089a"
GEMMA = HUB / "models--mlx-community--gemma-3-12b-it-4bit/snapshots/86cc6a8dedbc456dd0e4af01a9d09f396f77e558"
STYLES = {
    "cinema": "Cinematic, anamorphic light, atmospheric depth, subtle film grain.",
    "natural": "Natural colors, lifelike textures, soft daylight, documentary camera.",
    "noir": "Monochrome film noir, deep shadows, dramatic contrast.",
    "neon": "Luminous neon highlights, saturated electric colors, futuristic mood.",
    "film": "Analog 35mm film, warm halation, muted colors, soft rolloff.",
    "none": "",
}
GIB = 1024**3


class RenderError(Exception):
    pass


MIN_RENDER_FREE = 16
MAX_VIDEO = 16 * 1024**2


def check_space(folder, margin=0.5):
    if shutil.disk_usage(folder).free < (12 + margin) * GIB:
        raise RenderError(f"Мало места на диске. Нужно {12 + margin:g} ГиБ свободного места.")


def ready():
    required = [CLI, MODEL / "transformer-distilled-1.1.safetensors",
                MODEL / "connector.safetensors", MODEL / "config.json",
                MODEL / "vae_encoder.safetensors", MODEL / "vae_decoder.safetensors",
                MODEL / "spatial_upscaler_x2_v1_1.safetensors",
                GEMMA / "model-00001-of-00002.safetensors", GEMMA / "model-00002-of-00002.safetensors",
                GEMMA / "config.json", GEMMA / "tokenizer.json"]
    return os.access(CLI, os.X_OK) and all(f.is_file() for f in required)


def prepare(data, target):
    """Match the exact framing shown to the user. Re-encode without metadata."""
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
            if im.width * im.height > 32_000_000 or getattr(im, "is_animated", False):
                raise RenderError("Нужен статичный кадр до 32 мегапикселей.")
            frame = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"),
                                 (384, 704), Image.Resampling.LANCZOS)
            frame.info.clear()
            frame.save(target, format="PNG")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise RenderError("Не удалось прочитать фото. Выберите JPG, PNG или WebP.") from exc


def render(frame, output, prompt, style, cancelled, lock_fd=None):
    if not ready():
        raise RenderError("LTX или локальные веса не найдены. Проверьте установку на Mac.")
    check_space(output.parent, MIN_RENDER_FREE - 12)
    with CLI.open('rb') as guard:
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RenderError("Другой экземпляр студии уже генерирует видео.") from None
        keep = (guard.fileno(),) if lock_fd is None else (guard.fileno(), lock_fd)
        _run(frame, output, prompt, style, cancelled, keep)


def _run(frame, output, prompt, style, cancelled, keep):
    description = f"{prompt.strip()}. {STYLES[style]} Preserve the starting composition. No text. Silent shot."
    cmd = [str(CLI), "generate", "--distilled", "--low-ram", "--model", str(MODEL),
           "--gemma", str(GEMMA), "--image", str(frame), "--prompt", description,
           "-H", "704", "-W", "384", "-f", "49", "--frame-rate", "24", "--no-audio",
           "--seed", "42", "-o", str(output)]
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               HF_HUB_DISABLE_TELEMETRY="1", HF_HOME=str(HUB.parent))
    # No prompt, private path or CLI output is written to the server log.
    proc = subprocess.Popen(cmd, cwd=output.parent, env=env, start_new_session=True,
                            pass_fds=keep,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    start = time.monotonic()
    try:
        while proc.poll() is None:
            check_space(output.parent, 1.25)
            if output.exists() and output.stat().st_size > MAX_VIDEO:
                raise RenderError("Результат превысил лимит в 16 МБ.")
            if cancelled():
                raise RenderError("Генерация остановлена.")
            if time.monotonic() - start > 2400:
                raise RenderError("Превышено время ожидания LTX (40 минут).")
            time.sleep(0.7)
        if proc.returncode or not output.is_file() or not 1024 <= output.stat().st_size <= MAX_VIDEO:
            raise RenderError(f"LTX завершилась без видео (код {proc.returncode}). Проверьте память и установку.")
        with output.open("rb") as file:
            if file.read(8)[4:] != b"ftyp":
                raise RenderError("LTX вернула повреждённый MP4.")
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
