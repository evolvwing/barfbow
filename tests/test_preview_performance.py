"""Regression tests for the preview shortcuts, independent of machine speed."""

import unittest
from unittest.mock import patch

import barfbow
from app import build, palette_payload, resolve


class PreviewPerformanceTests(unittest.TestCase):
    def test_index_matches_full_scan_on_bundled_palette(self):
        palette = barfbow.named_color_palette()
        self.assertTrue(palette)
        index = barfbow.default_color_name_index()
        self.assertIs(index, barfbow.default_color_name_index())
        for color in (
            "#000000", "#FFFFFF", "#FF0000", "#00FF00", "#0000FF",
            "#3A2C00", "#474500", "#7BAFFE", "#565A00", "#E9CF05",
        ):
            with self.subTest(color=color):
                expected = barfbow.closest_color_name(color, palette)
                self.assertEqual(barfbow.closest_color_name(color, index), expected)
                self.assertEqual(barfbow.closest_color_name(color), expected)

    def test_first_name_wins_ties_even_across_the_split_plane(self):
        # Black is the OKLab origin. The earlier tied result is in the far
        # subtree, where the splitting plane exactly touches the search ball.
        cases = [
            [("first", (-1., 0., 0.)), ("other", (-1., 1., 0.)), ("last", (1., 0., 0.))],
            [(name, (0., 0., 0.)) for name in ("first", "other", "last")],
        ]
        for palette in cases:
            for source in (palette, barfbow.NamedColorIndex(palette)):
                self.assertEqual(barfbow.closest_color_name("#000000", source), "first")

    def test_empty_and_mutable_custom_palettes(self):
        palette = []
        self.assertIsNone(barfbow.closest_color_name("#FFFFFF", palette))
        self.assertIsNone(barfbow.closest_color_name("#FFFFFF", barfbow.NamedColorIndex(palette)))
        palette.append(("snow", barfbow.hex_to_oklab("#FFFFFF")))
        self.assertEqual(barfbow.closest_color_name("#FFFFFF", palette), "snow")

    def test_png_names_reuse_default_index(self):
        colors = ["#3A2C00", "#7BAFFE", "#E9CF05"]
        index = barfbow.default_color_name_index()
        expected = {i: index.closest_name(color) for i, color in enumerate(colors)}
        with patch.object(barfbow, "named_color_palette", side_effect=AssertionError):
            self.assertEqual(barfbow.swatch_color_names(colors), expected)

    def test_all_views_reuse_one_palette_without_looking_up_names(self):
        # The 1,000-sample render must reuse the engine's gamut fits. Only
        # the two hue-control accents may require new fits after build().
        fit = barfbow.fit_oklch_chroma_to_srgb
        fit.cache_clear()
        self.addCleanup(fit.cache_clear)
        settings = resolve("?n=1000&l_cycles=0.5&c_mode=k&c_interval=7")
        with patch.object(barfbow, "closest_color_name", side_effect=AssertionError):
            state = build(settings)
            misses = fit.cache_info().misses
            payload = palette_payload(state, settings, revision=7)
        self.assertLessEqual(fit.cache_info().misses - misses, 2)
        self.assertEqual(payload["revision"], 7)
        self.assertEqual(payload["blocks"], state.chroma_ranges)
        self.assertEqual(len(payload["rows"]), 1000)
        self.assertEqual([row[:4] for row in payload["rows"]], state.rows)
        self.assertEqual([row[0] for row in state.rows], payload["strips"]["Original"])


if __name__ == "__main__":
    unittest.main()
