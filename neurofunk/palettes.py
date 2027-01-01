"""Unique 3-second color blocks for the conscious palette dramaturgy."""
from colorsys import hsv_to_rgb, rgb_to_hsv

from .spec import COLOR_SHIFT_SEC, THEME_META, THEME_SIZE

FAMILIES = {
    "ash-dawn": ((0.08, 0.18, 0.22), (0.10, 0.55, 0.78), (0.07, 0.42, 0.92), (0.60, 0.12, 0.55)),
    "static-neon": ((0.52, 0.85, 0.95), (0.83, 0.80, 0.92), (0.00, 0.05, 0.98), (0.70, 0.55, 0.35)),
    "violet-ember": ((0.78, 0.55, 0.28), (0.05, 0.70, 0.55), (0.00, 0.00, 0.08), (0.08, 0.35, 0.40)),
    "forge-steel": ((0.07, 0.85, 0.90), (0.58, 0.25, 0.55), (0.00, 0.00, 0.18), (0.10, 0.40, 0.70)),
    "gold-ink": ((0.12, 0.75, 0.88), (0.38, 0.55, 0.45), (0.00, 0.00, 0.07), (0.08, 0.20, 0.85)),
    "ice-ultraviolet": ((0.55, 0.55, 0.95), (0.72, 0.70, 0.80), (0.50, 0.10, 0.98), (0.62, 0.40, 0.25)),
    "sodium-signal": ((0.09, 0.80, 0.92), (0.00, 0.75, 0.78), (0.00, 0.00, 0.35), (0.12, 0.15, 0.70)),
    "moss-amber": ((0.28, 0.50, 0.48), (0.10, 0.60, 0.80), (0.08, 0.25, 0.22), (0.15, 0.35, 0.75)),
    "rust-lightning": ((0.03, 0.75, 0.55), (0.00, 0.00, 0.05), (0.15, 0.10, 0.98), (0.00, 0.40, 0.30)),
    "pigment-clay": ((0.00, 0.75, 0.80), (0.58, 0.70, 0.75), (0.14, 0.80, 0.90), (0.07, 0.45, 0.55)),
    "crossroads-amber": ((0.09, 0.70, 0.85), (0.55, 0.45, 0.40), (0.00, 0.00, 0.12), (0.75, 0.35, 0.70)),
    "tide-fire-earth": ((0.48, 0.60, 0.55), (0.04, 0.80, 0.90), (0.60, 0.08, 0.90), (0.08, 0.50, 0.40)),
    "brass-indigo": ((0.11, 0.55, 0.75), (0.68, 0.55, 0.35), (0.00, 0.00, 0.10), (0.13, 0.25, 0.88)),
    "parchment-bronze": ((0.10, 0.35, 0.86), (0.08, 0.55, 0.55), (0.08, 0.20, 0.30), (0.12, 0.40, 0.70)),
    "aurora-gold": ((0.45, 0.55, 0.90), (0.78, 0.45, 0.85), (0.13, 0.55, 0.95), (0.55, 0.15, 0.98)),
}

MOODS = {
    1: ("сонная зола", "первый луч", "тёплая пыль", "открытый воздух"),
    2: ("белый шум", "режущий циан", "маджентовый удар", "узкий фокус"),
    3: ("глухая тень", "угольный бархат", "тлеющий край", "принятый силуэт"),
    4: ("холодная сталь", "жар горна", "искры труда", "закалённый ритм"),
    5: ("чернильный счёт", "вес золота", "живая ценность", "тихая мера"),
    6: ("ледяной интерфейс", "ультрафиолет", "человеческий блик", "ясный контур"),
    7: ("натриевая улица", "сигнальный красный", "серый хор", "отдельный свет"),
    8: ("мокрый мох", "янтарный круг", "чужой климат", "свой резонанс"),
    9: ("ржавый надлом", "чёрная пауза", "молния решения", "пепел после"),
    10: ("сырая глина", "открытый пигмент", "мокрый холст", "рождённая форма"),
    11: ("развилка", "янтарь решения", "холод отказа", "принятый вес"),
    12: ("прилив", "пламя", "воздух", "корни"),
    13: ("латунный ход", "индиго паузы", "песок часа", "длинное сейчас"),
    14: ("пергамент", "бронза жеста", "тихий вклад", "долгий след"),
    15: ("аврора", "белое золото", "чистый циан", "удержанный свет"),
}


def _hex(rgb):
    return "#{:02X}{:02X}{:02X}".format(*(max(0, min(255, round(c * 255))) for c in rgb))


def _shift(hsv, scene_in_theme, slot):
    h, s, v = hsv
    h = (h + scene_in_theme * 0.013 + slot * 0.047) % 1.0
    s = max(0.04, min(0.96, s + ((scene_in_theme % 7) - 3) * 0.025 + slot * 0.01))
    v = max(0.06, min(0.98, v + ((scene_in_theme % 5) - 2) * 0.03 - slot * 0.015))
    return hsv_to_rgb(h, s, v)


def palette_for(scene_number):
    if not 1 <= scene_number <= 15 * THEME_SIZE:
        raise ValueError("Номер сцены вне диапазона 1–750.")
    theme_id = (scene_number - 1) // THEME_SIZE + 1
    scene_in_theme = (scene_number - 1) % THEME_SIZE + 1
    family = THEME_META[theme_id - 1]["family"]
    anchors = FAMILIES[family]
    colors = [_hex(_shift(hsv, scene_in_theme, slot)) for slot, hsv in enumerate(anchors)]
    moods = MOODS[theme_id]
    mood = moods[(scene_in_theme - 1) % len(moods)]
    primary = colors[scene_in_theme % len(colors)]
    rgb = tuple(int(primary[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hue, sat, val = rgb_to_hsv(*rgb)
    block = scene_number - 1
    return {
        "block": block + 1,
        "start_sec": round(block * COLOR_SHIFT_SEC, 3),
        "end_sec": round((block + 1) * COLOR_SHIFT_SEC, 3),
        "name": f"{THEME_META[theme_id - 1]['title']} · {mood} · {scene_in_theme:02d}",
        "mood": mood,
        "family": family,
        "colors": colors,
        "primary": primary,
        "grade": {
            "hue": round(hue * 360, 1),
            "saturation": round(0.85 + sat * 0.4, 3),
            "contrast": round(1.02 + (scene_in_theme % 6) * 0.02, 3),
            "brightness": round(-0.04 + val * 0.08, 3),
            "temperature": "warm" if hue < 0.18 or hue > 0.92 else "cool" if 0.4 < hue < 0.75 else "neutral",
        },
    }
