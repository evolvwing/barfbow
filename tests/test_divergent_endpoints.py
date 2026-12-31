import unittest

from barfbow import build_divergent_palette, oklch_to_srgb_hex


class DivergentEndpointTests(unittest.TestCase):
    def test_two_colors_use_one_swatch_per_hue_at_l2(self):
        rows = build_divergent_palette(2, 260, 30, 40, 80, 85, 55)[-1]
        self.assertEqual(rows, [
            (oklch_to_srgb_hex(80, 85, 260), 80, 85, 260),
            (oklch_to_srgb_hex(80, 55, 30), 80, 55, 30),
        ])

    def test_short_ramps_return_to_l1_on_both_sides(self):
        for l1, l2 in ((40, 80), (80, 40)):
            for expected in (
                [l1, l2, l1],
                [l1, l2, l2, l1],
                [l1, 60, l2, 60, l1],
            ):
                n = len(expected)
                with self.subTest(n=n, l1=l1, l2=l2):
                    rows = build_divergent_palette(n, 260, 30, l1, l2, 85, 55)[-1]
                    self.assertEqual([row[1] for row in rows], expected)
                    self.assertEqual(rows[0][0], oklch_to_srgb_hex(l1, 85, 260))
                    self.assertEqual(rows[-1][0], oklch_to_srgb_hex(l1, 55, 30))
