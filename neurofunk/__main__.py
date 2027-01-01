"""CLI for the ANDXGAME neurofunk clip pipeline."""
import argparse
import json
from pathlib import Path
import sys

from .assemble import AssembleError, assemble
from .catalog import CatalogError, build, load, save, scene, theme_scenes, timeline
from .placeholders import render_range
from .spec import BPM, COLOR_SHIFT_SEC, SCENE_COUNT
from .transitions import catalog as transition_catalog


def _print(data):
    json.dump(data, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python3 -m neurofunk",
        description="Пайплайн философского нейрофонк-клипа ANDXGAME: 15 тем × 50 сцен.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("build", help="Собрать docs/neurofunk-clip.json из банков тем.")
    sub.add_parser("summary", help="Краткая сводка каталога.")
    p_scene = sub.add_parser("scene", help="Показать одну сцену.")
    p_scene.add_argument("number", type=int)
    p_theme = sub.add_parser("theme", help="Показать 50 сцен темы.")
    p_theme.add_argument("theme_id", type=int)
    p_time = sub.add_parser("timeline", help="Таймлайн цветосмен и переходов.")
    p_time.add_argument("--bpm", type=int, default=BPM)
    sub.add_parser("transitions", help="Библиотека нейрофонк-переходов.")
    p_still = sub.add_parser("placeholders", help="Сгенерировать палитровые кадры.")
    p_still.add_argument("folder")
    p_still.add_argument("--theme", type=int)
    p_still.add_argument("--limit", type=int)
    p_asm = sub.add_parser("assemble", help="Собрать клип через ffmpeg.")
    p_asm.add_argument("--out", required=True)
    p_asm.add_argument("--frames")
    p_asm.add_argument("--clips")
    p_asm.add_argument("--audio")
    p_asm.add_argument("--theme", type=int)
    p_asm.add_argument("--limit", type=int)
    p_asm.add_argument("--preview", action="store_true")
    p_asm.add_argument("--bpm", type=int, default=BPM)

    args = parser.parse_args(argv)
    try:
        if args.cmd == "build":
            clip = build()
            path = save(clip)
            _print({"ok": True, "path": str(path), "scenes": len(clip["scenes"])})
            return 0
        if args.cmd == "transitions":
            _print(transition_catalog())
            return 0
        clip = load()
        if args.cmd == "summary":
            _print({
                "title": clip["title"],
                "subtitle": clip["subtitle"],
                "scenes": len(clip["scenes"]),
                "themes": [{"id": t["id"], "title": t["title"], "from": t["scene_from"], "to": t["scene_to"]}
                           for t in clip["themes"]],
                "timing": clip["timing"],
                "color_shift_sec": COLOR_SHIFT_SEC,
            })
        elif args.cmd == "scene":
            _print(scene(clip, args.number))
        elif args.cmd == "theme":
            _print(theme_scenes(clip, args.theme_id))
        elif args.cmd == "timeline":
            _print(timeline(clip, args.bpm))
        elif args.cmd == "placeholders":
            numbers = None
            scenes = clip["scenes"]
            if args.theme:
                scenes = theme_scenes(clip, args.theme)
            if args.limit:
                scenes = scenes[:args.limit]
            numbers = {item["number"] for item in scenes}
            written = render_range(clip, args.folder, numbers)
            _print({"written": len(written), "folder": str(Path(args.folder))})
        elif args.cmd == "assemble":
            result = assemble(
                clip, args.out, frames_dir=args.frames, clips_dir=args.clips,
                audio=args.audio, theme=args.theme, limit=args.limit,
                preview=args.preview, bpm=args.bpm,
            )
            _print(result)
        return 0
    except (CatalogError, AssembleError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
