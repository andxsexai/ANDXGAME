"""Assemble a neurofunk clip with ffmpeg, BPM cuts and 3-second color blocks."""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile

from .placeholders import render_still
from .spec import COLOR_SHIFT_SEC, FPS, HEIGHT, WIDTH
from .transitions import BY_ID, choose


class AssembleError(RuntimeError):
    pass


def ffmpeg_bin():
    path = shutil.which("ffmpeg")
    if not path:
        raise AssembleError("ffmpeg не найден. Установите ffmpeg для сборки клипа.")
    return path


def ffprobe_bin():
    path = shutil.which("ffprobe")
    if not path:
        raise AssembleError("ffprobe не найден.")
    return path


def _run(cmd):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode:
        raise AssembleError(proc.stderr[-1200:] or "ffmpeg завершился с ошибкой.")
    return proc


def probe_duration(path):
    proc = _run([
        ffprobe_bin(), "-v", "error", "-show_entries", "format=duration",
        "-of", "json", str(path),
    ])
    return float(json.loads(proc.stdout)["format"]["duration"])


def _grade(scene):
    grade = scene["palette"]["grade"]
    temp = grade["temperature"]
    balance = {
        "warm": "colorbalance=rs=0.08:gs=0.02:bs=-0.06",
        "cool": "colorbalance=rs=-0.05:gs=0.01:bs=0.08",
        "neutral": "colorbalance=rs=0.01:gs=0.01:bs=0.01",
    }[temp]
    return (
        f"eq=saturation={grade['saturation']}:contrast={grade['contrast']}:"
        f"brightness={grade['brightness']},{balance}"
    )


def _camera(scene, frames):
    camera = scene["animation"]["camera"]
    intensity = scene["animation"]["intensity"]
    zoom = 1.04 + intensity * 0.12
    if camera == "crash_zoom":
        z = f"min(1.0+0.012*on,{zoom + 0.08})"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif camera == "pull_back":
        z = f"max({zoom}-0.002*on,1.0)"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif camera == "lateral_drift":
        z = "1.08"
        x, y = f"(iw-iw/zoom)*on/{frames}", "ih/2-(ih/zoom/2)"
    elif camera == "rise":
        z = "1.1"
        x, y = "iw/2-(iw/zoom/2)", f"(ih-ih/zoom)*(1-on/{frames})"
    elif camera == "orbit_hint":
        z = "1.09"
        x = f"iw/2-(iw/zoom/2)+8*sin(on/12)"
        y = "ih/2-(ih/zoom/2)"
    elif camera == "handheld_breath":
        z = "1.06"
        x = "iw/2-(iw/zoom/2)+3*sin(on/7)"
        y = "ih/2-(ih/zoom/2)+2*cos(on/9)"
    elif camera == "tilt_reveal":
        z = "1.12"
        x, y = "iw/2-(iw/zoom/2)", f"(ih-ih/zoom)*on/{frames}"
    else:
        z = f"min(1.0+0.0018*on,{zoom})"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    return (
        f"scale={WIDTH * 2}:{HEIGHT * 2}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH * 2}:{HEIGHT * 2},"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    )


def find_source(scene, frames_dir=None, clips_dir=None):
    number = scene["number"]
    names = (f"{number:03d}", f"{number:02d}", str(number), scene["title"])
    if clips_dir:
        folder = Path(clips_dir)
        for name in names:
            for ext in (".mp4", ".mov", ".webm"):
                path = folder / f"{name}{ext}"
                if path.is_file():
                    return path, "clip"
    if frames_dir:
        folder = Path(frames_dir)
        for name in names:
            for ext in (".png", ".jpg", ".jpeg", ".webp"):
                path = folder / f"{name}{ext}"
                if path.is_file():
                    return path, "still"
    return None, None


def render_segment(scene, source, kind, target, duration):
    frames = max(1, int(round(duration * FPS)))
    vf = [_camera(scene, frames), _grade(scene)]
    transition = BY_ID[scene["transition"]["id"]]
    tail = max(1, transition["frames"])
    vf.append(
        f"trim=end={duration},setpts=PTS-STARTPTS,"
        f"fps={FPS},format=yuv420p"
    )
    # Keep the body clean; the rhythmic hit is applied as a short overlay at the cut.
    cmd = [ffmpeg_bin(), "-y"]
    if kind == "still":
        cmd += ["-loop", "1", "-i", str(source)]
    else:
        cmd += ["-stream_loop", "-1", "-i", str(source)]
    cmd += [
        "-t", f"{duration:.3f}", "-vf", ",".join(vf),
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
        "-crf", "20", str(target),
    ]
    _run(cmd)
    if tail:
        hit = target.with_name(target.stem + ".hit.mp4")
        start = max(0.0, duration - tail / FPS)
        _run([
            ffmpeg_bin(), "-y", "-i", str(target),
            "-vf",
            f"split[base][fx];"
            f"[fx]trim=start={start:.3f},setpts=PTS-STARTPTS,{transition['ffmpeg']},fps={FPS}[hit];"
            f"[base]trim=end={start:.3f},setpts=PTS-STARTPTS[body];"
            f"[body][hit]concat=n=2:v=1:a=0,fps={FPS},format=yuv420p",
            "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
            "-crf", "20", str(hit),
        ])
        hit.replace(target)
    return target


def assemble(clip, output, frames_dir=None, clips_dir=None, audio=None,
             theme=None, limit=None, preview=False, bpm=None):
    scenes = clip["scenes"]
    if theme:
        scenes = [scene for scene in scenes if scene["theme_id"] == theme]
    if preview:
        scenes = [clip["scenes"][(theme_id - 1) * 50] for theme_id in range(1, 16)]
    if limit:
        scenes = scenes[:limit]
    if not scenes:
        raise AssembleError("Нет сцен для сборки.")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="neurofunk-") as tmp:
        tmp = Path(tmp)
        segments = []
        for scene in scenes:
            source, kind = find_source(scene, frames_dir, clips_dir)
            if source is None:
                source = tmp / f"{scene['number']:03d}.png"
                render_still(scene, source)
                kind = "still"
            duration = min(scene["duration_sec"], COLOR_SHIFT_SEC if preview else scene["duration_sec"])
            if preview:
                duration = COLOR_SHIFT_SEC
            segment = tmp / f"seg-{scene['number']:03d}.mp4"
            render_segment(scene, source, kind, segment, duration)
            segments.append(segment)
        listing = tmp / "concat.txt"
        listing.write_text("".join(f"file '{path}'\n" for path in segments), encoding="utf-8")
        silent = tmp / "silent.mp4"
        _run([
            ffmpeg_bin(), "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
            "-crf", "20", "-an", str(silent),
        ])
        if audio:
            _run([
                ffmpeg_bin(), "-y", "-i", str(silent), "-i", str(audio),
                "-c:v", "copy", "-c:a", "aac", "-shortest", str(output),
            ])
        else:
            shutil.copyfile(silent, output)
    return {
        "output": str(output),
        "scenes": [scene["number"] for scene in scenes],
        "duration_sec": probe_duration(output),
        "color_shift_sec": COLOR_SHIFT_SEC,
        "bpm": bpm or clip["timing"]["bpm"],
        "transitions": [choose(scene["number"])["id"] for scene in scenes],
    }
