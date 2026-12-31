"""Boundary cases independent of Shiny and the browser's slider step size."""

import csv
import io
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import app
import barfbow
import exports
import inspection


class RoundTripTests(unittest.TestCase):
    def test_exact_controls_and_engine_output(self):
        custom = dict(n=301, h_orbits=-3.625, h1=45.25, h2=256.5, l1=10.125,
                      l2=77.25, l_cycles=0.5, c1=87.5, delta_c=-13.75,
                      c_mode="k", c_interval=47, delta_mode="add",
                      divergent=False, neutral=False)
        for settings in (custom, custom | {"c_mode": "H"},
                         custom | {"divergent": True, "neutral": True, "l_cycles": 1}):
            restored = app.resolve(urlencode(settings))
            self.assertEqual(restored, settings)
            state = app.build(restored)
            content = exports.encode("csv", state.rows, state.palette_name)
            table = list(csv.DictReader(io.StringIO(content.decode())))
            self.assertEqual([row["Hex"] for row in table], [r[0] for r in state.rows])
            self.assertEqual(len(table), 301)

    def test_dense_ramp(self):
        state = app.build({**app.DEFAULTS, "n": 1000, "l_cycles": .5,
                           "h_orbits": .5, "h1": 280, "c1": 55})
        report = inspection.inspect_rows(state.rows)
        self.assertEqual(report["unique"], 469)
        self.assertEqual(state.rows[-1][0], "#E9CF05")
        self.assertEqual(inspection.score(report), 0)

    def test_small_and_large_block_counts(self):
        for n, groups in ((2, 2), (1000, 1000)):
            settings = app.resolve(f"?n={n}&c_mode=k&c_interval=1&delta_mode=halve")
            result = app.build(settings)
            self.assertEqual(len(result.chroma_ranges), groups)
            self.assertEqual(len(result.rows), n)
            self.assertEqual(result.rows[1][2], 42.5)

    def test_cancelled_index_build_never_publishes_partial_results(self):
        with patch.object(barfbow, "_default_index", None):
            preparation = barfbow.warm_color_name_index()
            next(preparation)
            preparation.close()
            self.assertIsNone(barfbow._default_index)
            index = barfbow.default_color_name_index()
            expected = barfbow.closest_color_name("#1F2A56", barfbow.named_color_palette())
            self.assertEqual(index.closest_name("#1F2A56"), expected)

    def test_fractional_opposite_hue_survives_link(self):
        s = app.resolve("?divergent=true&h1=179.5")
        self.assertEqual(s["h2"], 359.5)
        self.assertEqual(app.resolve(urlencode(s)), s)
        self.assertEqual(app.build(s), app.build(app.resolve(urlencode(s))))

    def test_whole_hue_turn_boundaries(self):
        for n, turns, starts in ((125, 2.5, [0, 50, 100]), (125, -2.5, [0, 50, 100]),
                                 (30, 1.2, [0, 25]), (125, 2.4999999, [0, 51, 101])):
            with self.subTest(n=n, turns=turns):
                state = app.build(app.resolve(f"?n={n}&h_orbits={turns}&c_mode=H&l_cycles=0.5"))
                self.assertEqual([a for _, _, a, _ in state.chroma_ranges], starts)
                for i, start in enumerate(starts):
                    self.assertEqual(state.rows[start][2], 85 - 30 * i)
                    if start:
                        self.assertEqual(state.rows[start - 1][2], 85 - 30 * (i - 1))

    def test_halving_many_blocks_in_cli(self):
        values = barfbow.chroma_values(1500, 1, 2, "1", False, 85, None)
        self.assertEqual(len(values), 1500)
        self.assertEqual(values[-1], 0)
