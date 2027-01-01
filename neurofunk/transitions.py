"""Neurofunk transition library locked to beat and 3-second color shifts."""
from .spec import BEAT_SEC, BPM, COLOR_SHIFT_SEC, FPS, TRANSITION_FRAMES

# Each entry describes a unique rhythmic transition. ffmpeg graphs are applied
# to the outgoing tail so the cut stays short and percussive.
LIBRARY = (
    {
        "id": "glitch_slice",
        "title": "Глитч-срез",
        "when": "every_bar",
        "frames": TRANSITION_FRAMES,
        "ffmpeg": "rgbashift=rh=18:bh=-16:rv=4:bv=-3,noise=alls=28:allf=t,crop=iw:ih-8:0:4,scale=384:704",
        "xfade": "hlslice",
    },
    {
        "id": "zoom_punch",
        "title": "Зум-рывок",
        "when": "downbeat",
        "frames": 5,
        "ffmpeg": "scale=480:880,crop=384:704:(iw-384)/2:(ih-704)/2,unsharp=5:5:1.2",
        "xfade": "zoomin",
    },
    {
        "id": "color_flash",
        "title": "Цветовая вспышка",
        "when": "color_shift",
        "frames": 4,
        "ffmpeg": "eq=brightness=0.35:saturation=1.6:contrast=1.25",
        "xfade": "fadewhite",
    },
    {
        "id": "strobe",
        "title": "Строб-переход",
        "when": "offbeat",
        "frames": 6,
        "ffmpeg": "eq=brightness='if(eq(mod(n,2),0),0.45,-0.35)':contrast=1.4",
        "xfade": "fadeblack",
    },
    {
        "id": "channel_shift",
        "title": "Смещение каналов",
        "when": "every_bar",
        "frames": 5,
        "ffmpeg": "chromashift=cbh=12:crh=-10:cbv=3:crv=-2,rgbashift=rh=-8:bh=10",
        "xfade": "hrslice",
    },
    {
        "id": "invert_drop",
        "title": "Инверсия на дропе",
        "when": "drop",
        "frames": 4,
        "ffmpeg": "negate,eq=contrast=1.35:saturation=1.2",
        "xfade": "fadeblack",
    },
    {
        "id": "scan_tear",
        "title": "Разрыв развёртки",
        "when": "fill",
        "frames": 5,
        "ffmpeg": "crop=iw:ih-12:0:'mod(n*3,12)',scale=384:704,noise=alls=12:allf=t",
        "xfade": "vuslice",
    },
    {
        "id": "pixel_snap",
        "title": "Пиксельный щелчок",
        "when": "snare",
        "frames": 4,
        "ffmpeg": "pixelize=w=18:h=18:m=avg",
        "xfade": "pixelize",
    },
    {
        "id": "hue_slam",
        "title": "Удар оттенка",
        "when": "color_shift",
        "frames": 5,
        "ffmpeg": "hue=h=42:s=1.5,eq=contrast=1.15",
        "xfade": "radial",
    },
    {
        "id": "luma_wipe",
        "title": "Люма-шторка",
        "when": "phrase",
        "frames": 6,
        "ffmpeg": "eq=contrast=1.5:brightness=-0.08,vignette=PI/4",
        "xfade": "wipeleft",
    },
    {
        "id": "mirror_cut",
        "title": "Зеркальный срез",
        "when": "turnaround",
        "frames": 4,
        "ffmpeg": "hflip,rgbashift=rh=6:bh=-6",
        "xfade": "squeezeh",
    },
    {
        "id": "freeze_hit",
        "title": "Фриз на ударе",
        "when": "drop",
        "frames": 6,
        "ffmpeg": "tmix=frames=3:weights='1 2 1',eq=contrast=1.2",
        "xfade": "distance",
    },
    {
        "id": "vignette_crush",
        "title": "Сжатие виньетки",
        "when": "breakdown",
        "frames": 6,
        "ffmpeg": "vignette=PI/3:mode=forward,eq=brightness=-0.12:contrast=1.3",
        "xfade": "circleclose",
    },
    {
        "id": "datamosh_hold",
        "title": "Датамош-удержание",
        "when": "fill",
        "frames": 7,
        "ffmpeg": "lagfun=decay=0.85,noise=alls=10:allf=t",
        "xfade": "dissolve",
    },
    {
        "id": "whip_pan",
        "title": "Хлыст панорамы",
        "when": "bar_end",
        "frames": 5,
        "ffmpeg": "tmix=frames=2:weights='1 1',gblur=sigma=2.4,eq=contrast=1.1",
        "xfade": "smoothleft",
    },
    {
        "id": "iris_snap",
        "title": "Щелчок ириса",
        "when": "theme_gate",
        "frames": 6,
        "ffmpeg": "vignette=PI/2,eq=saturation=1.3",
        "xfade": "circleopen",
    },
)

BY_ID = {item["id"]: item for item in LIBRARY}


def beat_index(time_sec, bpm=BPM):
    return int(time_sec * bpm / 60.0)


def is_drop(scene_number):
    # Drops land on theme gates and every 16th scene, matching neurofunk phrasing.
    return scene_number % 16 == 0 or scene_number % 50 == 1


def is_color_shift(time_sec):
    return abs((time_sec / COLOR_SHIFT_SEC) - round(time_sec / COLOR_SHIFT_SEC)) < 1e-6


def choose(scene_number, bpm=BPM):
    t = (scene_number - 1) * COLOR_SHIFT_SEC
    if is_drop(scene_number):
        return BY_ID["invert_drop"]
    if scene_number % 50 == 0:
        return BY_ID["iris_snap"]
    if scene_number % 50 == 1 and scene_number > 1:
        return BY_ID["color_flash"]
    cycle = (
        "glitch_slice", "zoom_punch", "channel_shift", "strobe",
        "scan_tear", "pixel_snap", "hue_slam", "whip_pan",
        "luma_wipe", "mirror_cut", "freeze_hit", "vignette_crush",
        "datamosh_hold", "color_flash",
    )
    picked = BY_ID[cycle[(scene_number - 1) % len(cycle)]]
    picked = dict(picked)
    picked["beat"] = beat_index(t, bpm)
    picked["time_sec"] = t
    picked["duration_sec"] = round(picked["frames"] / FPS, 4)
    picked["beat_sec"] = round(BEAT_SEC if bpm == BPM else 60.0 / bpm, 5)
    return picked


def catalog():
    return [dict(item) for item in LIBRARY]
