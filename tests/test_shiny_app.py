import re
import unittest

import barfbow
from app import (
    PALETTE_ADJECTIVES,
    PALETTE_ADJECTIVE_ORDER,
    PALETTE_COMPANION_GROUPS,
    PALETTE_COMPANIONS,
    PALETTE_NAME_GENDERS,
    README_PRESETS,
    build, palette_payload, resolve,
    generate_palette_name,
    luminance_cycle_max,
    make_palette_state,
    palette_adjective,
    order_palette_name,
    parse_shared_parameters,
    r_palette_script,
)


class ShinyPaletteStateTests(unittest.TestCase):
    def test_default_app_state_uses_cli_palette_math(self):
        state = make_palette_state(
            n=100,
            h_orbits=2.5,
            h1=90,
            h2=270,
            l1=30,
            l2=85,
            l_cycles=3.5,
            c1=85,
            delta_c=-30,
            c_mode="L",
            divergent=False,
        )
        expected = barfbow.build_palette(
            100, 2.5, 90, 30, 85, 3.5, (85, 55, 25, 0), "L"
        )
        self.assertEqual(state.rows, expected[3])
        self.assertEqual(state.chroma_ranges, expected[2])
        self.assertRegex(state.palette_name, r"^[a-z]+_[a-z]+$")
        self.assertEqual(state.palette_name, generate_palette_name(state.rows))

    def test_divergent_state_has_one_shared_peak_for_odd_n(self):
        state = make_palette_state(
            n=101,
            h_orbits=2.5,
            h1=260,
            h2=30,
            l1=50,
            l2=98,
            l_cycles=3.5,
            c1=85,
            delta_c=0,
            c_mode="L",
            divergent=True,
        )
        self.assertEqual(len(state.rows), 101)
        self.assertEqual(state.rows[50][1:], (98.0, 85.0, 260.0))
        self.assertEqual(state.rows[51][3], 30.0)
        self.assertEqual(state.luminance_cycles, 1.0)

    def test_divergent_progression_applies_to_second_half(self):
        additive = make_palette_state(
            n=10, h_orbits=2.5, h1=40, h2=220, l1=20, l2=90,
            l_cycles=3.5, c1=80, delta_c=-20, c_mode="k", divergent=True,
        )
        self.assertEqual(additive.chroma_ranges, [
            ("c1", 80.0, 0, 4),
            ("c2", 60.0, 5, 9),
        ])
        self.assertTrue(all(row[2] == 80.0 for row in additive.rows[:5]))
        self.assertTrue(all(row[2] == 60.0 for row in additive.rows[5:]))
        self.assertTrue(additive.divergent)

        halved = make_palette_state(
            n=10, h_orbits=2.5, h1=40, h2=220, l1=20, l2=90,
            l_cycles=3.5, c1=80, delta_c=None, c_mode="L", divergent=True,
        )
        self.assertEqual(halved.chroma_ranges[1][1], 40.0)

    def test_palette_names_are_deterministic_and_palette_specific(self):
        rows = [("#112233", 20.0, 30.0, 40.0), ("#AABBCC", 50.0, 60.0, 70.0)]
        self.assertEqual(generate_palette_name(rows), generate_palette_name(list(rows)))
        self.assertNotEqual(
            generate_palette_name(rows),
            generate_palette_name(rows + [("#FFCC00", 80.0, 90.0, 100.0)]),
        )
        self.assertEqual(generate_palette_name([]), "lisboa_sereno")

    def test_palette_names_use_romance_adjective_order(self):
        self.assertEqual(
            PALETTE_ADJECTIVE_ORDER,
            {"french": "after", "iberic": "after", "italian": "after"},
        )
        self.assertEqual(order_palette_name("sofia", "vive", "french"), "sofia_vive")
        self.assertEqual(order_palette_name("lisboa", "radiante", "iberic"), "lisboa_radiante")
        self.assertEqual(order_palette_name("ravenna", "vivace", "italian"), "ravenna_vivace")

    def test_palette_companions_are_region_balanced_and_slug_safe(self):
        self.assertEqual(len(PALETTE_COMPANION_GROUPS), 7)
        self.assertEqual({len(tokens) for tokens in PALETTE_COMPANION_GROUPS.values()}, {10})
        self.assertEqual(len(PALETTE_COMPANIONS), len(set(PALETTE_COMPANIONS)))
        self.assertTrue(all(re.fullmatch(r"[a-z]+", token) for token in PALETTE_COMPANIONS))
        self.assertEqual(
            {gender: tuple(PALETTE_NAME_GENDERS.values()).count(gender) for gender in {"f", "m", "neutral"}},
            {"f": 14, "m": 14, "neutral": 7},
        )
        self.assertTrue(set(PALETTE_NAME_GENDERS).issubset(PALETTE_COMPANIONS))

    def test_palette_adjectives_agree_with_names(self):
        vif_digest = bytes.fromhex("000000000000")
        self.assertEqual(palette_adjective("vivid", "teo", vif_digest), "vif")
        self.assertEqual(palette_adjective("vivid", "sofia", vif_digest), "vive")
        neutral = palette_adjective("vivid", "alex", vif_digest)
        self.assertIn(neutral, {pair[0] for pair in PALETTE_ADJECTIVES["vivid"] if pair[0] == pair[1]})
        self.assertEqual(palette_adjective("vivid", "lisboa", vif_digest), "vif")
        self.assertEqual(
            palette_adjective("vivid", "lisboa", bytes.fromhex("000000000001")),
            "vive",
        )

    def test_palette_adjective_language_mix_and_length(self):
        entries = tuple(entry for family in PALETTE_ADJECTIVES.values() for entry in family)
        self.assertEqual(len(entries), 105)
        self.assertEqual(len({entry[0] for entry in entries}), 105)
        self.assertTrue(all(any(entry[0] == entry[1] for entry in family) for family in PALETTE_ADJECTIVES.values()))
        self.assertEqual(
            {language: sum(entry[2] == language for entry in entries) for language in {"french", "iberic", "italian"}},
            {"french": 42, "iberic": 32, "italian": 31},
        )
        forms = tuple(form for entry in entries for form in entry[:2])
        self.assertGreaterEqual(sum(len(form) <= 7 for form in forms) / len(forms), 0.9)
        self.assertTrue(all(re.fullmatch(r"[a-z]+", form) for form in forms))

    def test_readme_presets_match_documented_examples(self):
        self.assertEqual(README_PRESETS["default"]["label"], "Chroma Rainbows · 100 colors")

        categorical = README_PRESETS["categorical"]
        self.assertEqual(
            (categorical["n"], categorical["h_orbits"], categorical["h1"], categorical["l_cycles"]),
            (26, 3.6, 300, 2.4),
        )

        sequential = README_PRESETS["sequential"]
        self.assertEqual(sequential["label"], "Sequential - Blue-to-Yellow")
        self.assertEqual(
            (sequential["n"], sequential["h_orbits"], sequential["h1"], sequential["l_cycles"], sequential["c1"]),
            (1000, 0.5, 280, 0.5, 55),
        )

        divergent = README_PRESETS["divergent"]
        self.assertEqual(divergent["label"], "Divergent - Blue-Bright-Red")
        self.assertEqual(
            (divergent["divergent"], divergent["n"], divergent["h1"], divergent["h2"], divergent["l1"], divergent["l2"]),
            (True, 301, 260, 30, 50, 98),
        )

        divergent_dark = README_PRESETS["divergent_dark"]
        self.assertEqual(divergent_dark["label"], "Divergent - Blue-Dark-Red")
        self.assertEqual(
            (divergent_dark["divergent"], divergent_dark["h1"], divergent_dark["h2"], divergent_dark["l1"], divergent_dark["l2"]),
            (True, 260, 30, 90, 10),
        )

    def test_additive_chroma_is_the_default_for_every_preset(self):
        for key, preset in README_PRESETS.items():
            with self.subTest(preset=key):
                settings = resolve("") | preset
                del settings["label"]
                self.assertEqual(settings["delta_mode"], "add")
                blocks = build(settings).chroma_ranges
                for i, (_, chroma, _, _) in enumerate(blocks):
                    expected = settings["c1"] + i * settings["delta_c"]
                    self.assertEqual(chroma, min(100, max(0, expected)))

        settings = resolve("") | README_PRESETS["categorical"]
        del settings["label"]
        self.assertEqual([c for _, c, *_ in build(settings).chroma_ranges], [80, 30, 0])
        halved = build(settings | {"delta_mode": "halve"})
        self.assertEqual([c for _, c, *_ in halved.chroma_ranges], [80, 40, 20])

    def test_r_download(self):
        script = r_palette_script(
            [("#112233", 20.0, 30.0, 40.0), ("#AABBCC", 50.0, 60.0, 70.0)],
            "radiante_lisboa",
        )
        self.assertIn('radiante_lisboa <- c(', script)
        self.assertIn('barfbow_palette <- radiante_lisboa', script)
        self.assertIn('source("radiante_lisboa.R")', script)
        self.assertIn('barfbow_palette_name <- "radiante_lisboa"', script)
        self.assertIn("# Palette data:", script)
        self.assertIn("# Stable aliases:", script)
        self.assertIn("# Return the palette colors.", script)
        self.assertIn("# Apply the palette to ggplot2's colour aesthetic.", script)
        self.assertIn("# American-English alias", script)
        self.assertIn("# Apply the palette to ggplot2's fill aesthetic.", script)
        self.assertIn("barfbow_colors <- function(reverse = FALSE)", script)
        self.assertIn('"#112233"', script)
        self.assertIn('"#AABBCC"', script)
        self.assertIn('"#112233", "#AABBCC"', script)
        self.assertIn("ggplot2::scale_colour_manual", script)
        self.assertIn("ggplot2::scale_colour_gradientn", script)
        self.assertIn("scale_color_barfbow <- scale_colour_barfbow", script)
        self.assertIn("ggplot2::scale_fill_manual", script)
        self.assertIn("ggplot2::scale_fill_gradientn", script)
        self.assertIn("discrete = FALSE", script)

    def test_share_link_parameters_are_bounded_and_typed(self):
        values = parse_shared_parameters(
            "?n=5000&h_orbits=-2.5&h1=42&h2=220&l_cycles=2.5&l1=20&l2=90"
            "&c1=75&delta_mode=halve&delta_c=-50&c_mode=k&c_interval=24&divergent=1"
            "&palette_name=radiante_lisboa"
        )
        self.assertEqual(values["n"], 1000)
        self.assertEqual(values["h_orbits"], -2.5)
        self.assertEqual(values["delta_mode"], "halve")
        self.assertEqual(values["c_mode"], "k")
        self.assertEqual(values["c_interval"], 24)
        self.assertIs(values["divergent"], True)
        self.assertEqual(values["palette_name"], "radiante_lisboa")

        capped = parse_shared_parameters("?n=18&l_cycles=12&c_mode=k&c_interval=200")
        self.assertEqual(capped["c_interval"], 18)
        self.assertEqual(capped["l_cycles"], 9)
        self.assertEqual(luminance_cycle_max(2), 1)
        self.assertEqual(luminance_cycle_max(23), 11.5)
        self.assertEqual(luminance_cycle_max(24), 12)
        self.assertEqual(luminance_cycle_max(25), 12)

    def test_transaction_matches_cli_clamping(self):
        state = build(resolve(""))
        self.assertEqual([c for _, c, *_ in state.chroma_ranges], [85, 55, 25, 0])
        restored = build(resolve("?divergent=true&delta_c=-60&palette_name=wrong_name"))
        self.assertEqual(restored.palette_name, "sana_calda")
        self.assertEqual(restored.rows[-1], ("#1F2A56", 30, 25, 270))
        self.assertEqual(resolve("?n=nan&h1=inf"), resolve(""))

    def test_blocks_independent_of_lightness(self):
        for mode, count in [("L", 1), ("H", 3), ("k", 9)]:
            state = build(resolve(f"?l_cycles=0.5&c_mode={mode}"))
            self.assertEqual(len(state.chroma_ranges), count)
            for _, c, a, b in state.chroma_ranges:
                self.assertTrue(all(row[2] == c for row in state.rows[a:b + 1]))

    def test_cylinder_coordinates_retain_requested_chroma_at_lightness_extremes(self):
        settings = resolve("?n=3&h_orbits=1.5&l_cycles=0.5&l1=0&l2=100&c1=85")
        rows = palette_payload(build(settings), settings, revision=1)["rows"]
        self.assertEqual(rows[0][:4], ("#000000", 0, 85, 90))
        self.assertEqual(rows[-1][:4], ("#FFFFFF", 100, 85, 90))
        self.assertLess(rows[0][4], rows[0][2])
        self.assertLess(rows[-1][4], rows[-1][2])
        for row in rows:
            self.assertLessEqual(row[4], row[2])
            self.assertAlmostEqual(row[4], barfbow.fitted_chroma(row[:4]), places=6)

    def test_cylinder_uses_individual_chroma_for_neutral_diverging_ramp(self):
        settings = resolve("?divergent=1&n=5&neutral=1&delta_c=-60")
        rows = palette_payload(build(settings), settings, revision=1)["rows"]
        self.assertEqual([row[2] for row in rows], [85, 42.5, 0, 12.5, 25])
        self.assertEqual(rows[-1][:4], ("#1F2A56", 30, 25, 270))

    def test_png_wheel_includes_dark_rim(self):
        self.assertAlmostEqual(barfbow.oklch_wheel_xy(10, 90, 110)[0], 99)


if __name__ == "__main__":
    unittest.main()
