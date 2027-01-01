"""Load, validate and query the 15×50 neurofunk scene catalog."""
import json
from pathlib import Path

from .palettes import palette_for
from .spec import (
    BPM, CLIP_ID, COLOR_SHIFT_SEC, FPS, HEIGHT, SCENE_COUNT, SCENE_DEFAULT_SEC,
    SCENE_MAX_SEC, SUBTITLE, THEME_COUNT, THEME_META, THEME_SIZE, TITLE, WIDTH,
)
from .transitions import choose as choose_transition

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "docs" / "neurofunk-clip.json"
BANKS = Path(__file__).resolve().parent / "banks"
REQUIRED = (
    "number", "theme_id", "theme_title", "scene_in_theme", "title", "visual",
    "meaning", "palette", "prompt", "prompt_en", "animation", "transition",
    "start_sec", "duration_sec",
)
CAMERAS = (
    "slow_push_in", "pull_back", "lateral_drift", "rise", "orbit_hint",
    "handheld_breath", "crash_zoom", "tilt_reveal",
)


class CatalogError(ValueError):
    pass


def _load_bank(theme_id):
    path = BANKS / f"theme-{theme_id:02d}.json"
    if not path.is_file():
        raise CatalogError(f"Нет банка темы {theme_id}: {path.name}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("id") != theme_id or len(data.get("scenes", [])) != THEME_SIZE:
        raise CatalogError(f"Тема {theme_id} должна содержать {THEME_SIZE} сцен.")
    return data


def _animation(number, motion):
    camera = CAMERAS[(number - 1) % len(CAMERAS)]
    duration = SCENE_DEFAULT_SEC
    if number % 16 == 0:
        duration = 4.0
        camera = "crash_zoom"
    if number % 50 == 0:
        duration = SCENE_MAX_SEC
        camera = "pull_back"
    intensity = round(0.42 + (number % 9) * 0.06, 2)
    return {
        "duration_sec": duration,
        "max_duration_sec": SCENE_MAX_SEC,
        "camera": camera,
        "motion": motion,
        "easing": "ease_in_out" if camera != "crash_zoom" else "ease_in",
        "intensity": min(intensity, 0.96),
        "hold_color_sec": COLOR_SHIFT_SEC,
        "ltx_note": "Локальная LTX даёт около 2 с; сборщик дотягивает кадр движением до duration_sec.",
    }


def build_scene(number, bank, kernel):
    title, visual, meaning, motion, visual_en = kernel
    theme_id = bank["id"]
    scene_in_theme = (number - 1) % THEME_SIZE + 1
    palette = palette_for(number)
    animation = _animation(number, motion)
    prompt = (
        f"{visual} Цветовая палитра блока: {', '.join(palette['colors'])}. "
        f"Настроение: {palette['mood']}. Вертикальный кадр, без текста."
    )
    prompt_en = (
        f"Cinematic vertical still, {visual_en}. Color palette {', '.join(palette['colors'])}, "
        f"mood {palette['mood']}. Photoreal, no text, no watermark, no logo."
    )
    transition = choose_transition(number)
    return {
        "number": number,
        "theme_id": theme_id,
        "theme_slug": bank["slug"],
        "theme_title": bank["title"],
        "scene_in_theme": scene_in_theme,
        "title": title,
        "visual": visual,
        "meaning": meaning,
        "palette": palette,
        "prompt": prompt,
        "prompt_en": prompt_en,
        "animation": animation,
        "transition": {
            "id": transition["id"],
            "title": transition["title"],
            "frames": transition["frames"],
            "when": transition["when"],
        },
        "start_sec": palette["start_sec"],
        "duration_sec": animation["duration_sec"],
        "style": "neon" if theme_id in (2, 6, 9, 15) else "cinema",
    }


def build():
    scenes = []
    themes = []
    number = 1
    titles = set()
    visuals = set()
    for meta in THEME_META:
        bank = _load_bank(meta["id"])
        if bank["title"] != meta["title"] or bank["slug"] != meta["slug"]:
            raise CatalogError(f"Банк темы {meta['id']} не совпадает со спецификацией.")
        theme_scenes = []
        for kernel in bank["scenes"]:
            if len(kernel) != 5:
                raise CatalogError(f"Сцена {number}: нужно 5 полей.")
            scene = build_scene(number, bank, kernel)
            if scene["title"] in titles or scene["visual"] in visuals:
                raise CatalogError(f"Повтор сцены {number}: {scene['title']}")
            titles.add(scene["title"])
            visuals.add(scene["visual"])
            scenes.append(scene)
            theme_scenes.append(number)
            number += 1
        themes.append({
            **meta,
            "society": bank.get("society", meta["society"]),
            "self": bank.get("self", meta["self"]),
            "scene_from": theme_scenes[0],
            "scene_to": theme_scenes[-1],
            "start_sec": scenes[theme_scenes[0] - 1]["start_sec"],
        })
    clip = {
        "id": CLIP_ID,
        "title": TITLE,
        "subtitle": SUBTITLE,
        "logline": (
            "Мир осознанно меняет цветовые палитры каждые 3 секунды и через "
            "визуальные образы показывает процессы общества и путь реализации личности."
        ),
        "timing": {
            "bpm": BPM,
            "fps": FPS,
            "width": WIDTH,
            "height": HEIGHT,
            "color_shift_sec": COLOR_SHIFT_SEC,
            "scene_default_sec": SCENE_DEFAULT_SEC,
            "scene_max_sec": SCENE_MAX_SEC,
            "scene_count": SCENE_COUNT,
            "theme_count": THEME_COUNT,
            "theme_size": THEME_SIZE,
            "full_cut_sec": SCENE_COUNT * COLOR_SHIFT_SEC,
        },
        "themes": themes,
        "scenes": scenes,
    }
    validate(clip)
    return clip


def validate(clip):
    scenes = clip.get("scenes")
    if not isinstance(scenes, list) or len(scenes) != SCENE_COUNT:
        raise CatalogError(f"Ожидалось {SCENE_COUNT} сцен.")
    if len(clip.get("themes", [])) != THEME_COUNT:
        raise CatalogError(f"Ожидалось {THEME_COUNT} тем.")
    seen_titles = set()
    for index, scene in enumerate(scenes, 1):
        missing = [key for key in REQUIRED if key not in scene]
        if missing:
            raise CatalogError(f"Сцена {index}: нет полей {missing}.")
        if scene["number"] != index:
            raise CatalogError(f"Сцена {index}: неверный номер.")
        if scene["theme_id"] != (index - 1) // THEME_SIZE + 1:
            raise CatalogError(f"Сцена {index}: неверная тема.")
        if scene["scene_in_theme"] != (index - 1) % THEME_SIZE + 1:
            raise CatalogError(f"Сцена {index}: неверный номер внутри темы.")
        if scene["start_sec"] != round((index - 1) * COLOR_SHIFT_SEC, 3):
            raise CatalogError(f"Сцена {index}: сдвиг цвета должен идти каждые 3 секунды.")
        if not 0 < scene["duration_sec"] <= SCENE_MAX_SEC:
            raise CatalogError(f"Сцена {index}: длительность вне диапазона до 5 секунд.")
        palette = scene["palette"]
        if palette["block"] != index or len(palette.get("colors", [])) < 3:
            raise CatalogError(f"Сцена {index}: неполная палитра 3-секундного блока.")
        if scene["title"] in seen_titles:
            raise CatalogError(f"Повтор заголовка: {scene['title']}")
        seen_titles.add(scene["title"])
        for field in ("title", "visual", "meaning", "prompt", "prompt_en"):
            if not str(scene[field]).strip():
                raise CatalogError(f"Сцена {index}: пустое поле {field}.")
    return True


def load(path=CATALOG_PATH):
    clip = json.loads(Path(path).read_text(encoding="utf-8"))
    validate(clip)
    return clip


def save(clip, path=CATALOG_PATH):
    Path(path).write_text(json.dumps(clip, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def scene(clip, number):
    if not 1 <= number <= SCENE_COUNT:
        raise CatalogError("Номер сцены вне диапазона 1–750.")
    return clip["scenes"][number - 1]


def theme_scenes(clip, theme_id):
    if not 1 <= theme_id <= THEME_COUNT:
        raise CatalogError("Номер темы вне диапазона 1–15.")
    start = (theme_id - 1) * THEME_SIZE
    return clip["scenes"][start:start + THEME_SIZE]


def timeline(clip, bpm=BPM):
    rows = []
    for item in clip["scenes"]:
        rows.append({
            "number": item["number"],
            "start_sec": item["start_sec"],
            "color_block": item["palette"]["block"],
            "palette": item["palette"]["primary"],
            "transition": item["transition"]["id"],
            "beat": int(item["start_sec"] * bpm / 60.0),
            "theme": item["theme_title"],
            "title": item["title"],
        })
    return rows
