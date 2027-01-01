"""Catalog, transition and ffmpeg assembly checks for the neurofunk clip."""
from pathlib import Path
import tempfile
import unittest

from neurofunk.assemble import assemble, probe_duration
from neurofunk.catalog import CatalogError, build, load, scene, theme_scenes, timeline, validate
from neurofunk.placeholders import render_still
from neurofunk.spec import COLOR_SHIFT_SEC, SCENE_COUNT, THEME_COUNT, THEME_SIZE
from neurofunk.transitions import LIBRARY, choose


class NeurofunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clip = build()

    def test_catalog_shape(self):
        self.assertTrue(validate(self.clip))
        self.assertEqual(len(self.clip["themes"]), THEME_COUNT)
        self.assertEqual(len(self.clip["scenes"]), SCENE_COUNT)
        self.assertEqual(self.clip["timing"]["color_shift_sec"], 3.0)
        self.assertEqual(self.clip["timing"]["full_cut_sec"], 2250.0)
        titles = [item["title"] for item in self.clip["themes"]]
        self.assertEqual(titles[0], "Пробуждение из рутины")
        self.assertEqual(titles[-1], "Новая реальность и вершина пути")

    def test_scene_fields_and_uniqueness(self):
        titles, visuals, prompts, palettes = set(), set(), set(), set()
        for index, item in enumerate(self.clip["scenes"], 1):
            self.assertEqual(item["number"], index)
            self.assertEqual(item["start_sec"], round((index - 1) * COLOR_SHIFT_SEC, 3))
            self.assertLessEqual(item["duration_sec"], 5.0)
            self.assertGreaterEqual(len(item["palette"]["colors"]), 3)
            self.assertTrue(item["prompt"] and item["prompt_en"] and item["meaning"] and item["visual"])
            self.assertIn("camera", item["animation"])
            titles.add(item["title"])
            visuals.add(item["visual"])
            prompts.add(item["prompt"])
            palettes.add(tuple(item["palette"]["colors"]))
        self.assertEqual(len(titles), SCENE_COUNT)
        self.assertEqual(len(visuals), SCENE_COUNT)
        self.assertEqual(len(prompts), SCENE_COUNT)
        self.assertEqual(len(palettes), SCENE_COUNT)

    def test_theme_slices_and_timeline(self):
        first = theme_scenes(self.clip, 1)
        last = theme_scenes(self.clip, 15)
        self.assertEqual(len(first), THEME_SIZE)
        self.assertEqual(first[0]["title"], "Будильник без стрелок")
        self.assertEqual(last[-1]["number"], 750)
        self.assertEqual(scene(self.clip, 51)["theme_id"], 2)
        rows = timeline(self.clip)
        self.assertEqual(rows[1]["start_sec"], 3.0)
        self.assertEqual(rows[1]["beat"], int(3.0 * 174 / 60))
        with self.assertRaises(CatalogError):
            scene(self.clip, 0)

    def test_transition_library(self):
        ids = {item["id"] for item in LIBRARY}
        for needed in ("glitch_slice", "zoom_punch", "color_flash", "strobe", "channel_shift", "invert_drop"):
            self.assertIn(needed, ids)
        self.assertEqual(choose(16)["id"], "invert_drop")
        self.assertEqual(choose(50)["id"], "iris_snap")
        self.assertGreaterEqual(len(LIBRARY), 12)

    def test_saved_catalog_matches_builder(self):
        saved = load()
        self.assertEqual(saved["scenes"][0]["prompt"], self.clip["scenes"][0]["prompt"])
        self.assertEqual(len(saved["scenes"]), SCENE_COUNT)

    def test_placeholder_and_preview_assembly(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            still = tmp / "001.png"
            render_still(self.clip["scenes"][0], still)
            self.assertTrue(still.is_file())
            out = tmp / "preview.mp4"
            result = assemble(self.clip, out, limit=3)
            self.assertTrue(out.is_file())
            self.assertEqual(result["scenes"], [1, 2, 3])
            self.assertAlmostEqual(probe_duration(out), 9.0, delta=0.35)
            self.assertGreater(out.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
