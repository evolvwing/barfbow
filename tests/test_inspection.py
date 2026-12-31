import itertools
import math
import random
import unittest

import barfbow
import inspection


class InspectionTests(unittest.TestCase):
    def test_matches_exhaustive_pairs_for_rendered_samples(self):
        rng = random.Random(6997)
        colors = [f"#{rng.randrange(1 << 24):06X}" for _ in range(92)]
        # Every requested L is identical. The actual displayed L is not.
        report = inspection.inspect_rows([(hex_code, 50, 60, 0) for hex_code in colors])
        self.assertEqual(report["strips"]["Original"], colors)
        for label, matrix in zip(("Protanopia", "Deuteranopia", "Tritanopia"),
                                 (barfbow.M_PROT, barfbow.M_DEUT, barfbow.M_TRIT)):
            self.assertEqual(report["strips"][label],
                             [barfbow.simulate_cvd_hex(h, matrix) for h in colors])
        self.assertEqual(report["strips"]["Monochrome"],
                         [barfbow.simulate_monochrome_hex(h) for h in colors])
        for label, strip in report["strips"].items():
            points = list(map(barfbow.hex_to_oklab, strip))
            d, i, j = min((math.dist(points[a], points[b]), a, b)
                          for a, b in itertools.combinations(range(len(strip)), 2))
            self.assertEqual(report["pairs"][label], [i, j, d])

    def test_plateau_and_duplicate_tie(self):
        rows = [(h, 42, 40, 0) for h in
                ("#000000", "#808080", "#808080", "#FFFFFF", "#000000")]
        report = inspection.inspect_rows(rows)
        self.assertEqual(report["reversals"], 1)
        self.assertEqual(report["flat_steps"], 1)
        self.assertEqual(report["reversal_indices"], [3])
        self.assertEqual(report["flat_indices"], [2])
        self.assertEqual(report["lightness"], [100 * barfbow.hex_to_oklab(r[0])[0] for r in rows])
        self.assertEqual(report["unique"], 3)
        self.assertEqual(report["pairs"]["Original"], [0, 4, 0.0])
        self.assertEqual(inspection.score(report), 0)

    def test_turns_after_plateaus_and_all_flat(self):
        colors = ["#000000", "#FFFFFF", "#FFFFFF", "#FFFFFF", "#666666", "#777777"]
        report = inspection.inspect_rows([(h, 42, 40, 0) for h in colors])
        self.assertEqual(report["reversal_indices"], [3, 4])
        self.assertEqual(report["flat_indices"], [2, 3])
        flat = inspection.inspect_rows([("#000000", i, 0, 0) for i in range(3)])
        self.assertEqual(flat["flat_indices"], [1, 2])
        self.assertEqual(flat["reversal_indices"], [])

    def test_search_preserves_fractional_hues_at_wrap(self):
        settings = dict(n=10, divergent=True, h1=355.75, h2=356.25)
        rotated = next(inspection.candidates(settings))
        self.assertEqual((rotated["h1"], rotated["h2"]), (359.75, 0.25))

    def test_local_search_improves_categorical_without_mutation(self):
        settings = dict(n=26, divergent=False, h_orbits=3.6, h1=300, h2=120,
                        l1=35, l2=85, l_cycles=2.4, c1=80, delta_mode="halve",
                        c_mode="L", neutral=False)
        original = settings.copy()

        def build(s):
            return barfbow.build_palette(
                s["n"], s["h_orbits"], s["h1"], s["l1"], s["l2"], s["l_cycles"],
                tuple(s["c1"] / 2**i for i in range(3)), s["c_mode"]
            )[-1]

        trial, before, after = inspection.optimized(settings, build)
        self.assertEqual(settings, original)
        self.assertGreater(after, before)
        self.assertEqual(after, inspection.score(inspection.inspect_rows(build(trial))))
        self.assertIn(trial, list(inspection.candidates(settings)))
        self.assertEqual(trial["n"], 26)
        self.assertEqual(trial["delta_mode"], "halve")
        self.assertEqual(list(inspection.candidates(settings | {"n": 301})), [])
