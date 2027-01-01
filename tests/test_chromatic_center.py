"""Chromatic diverging ramps and the command-line interface."""

import csv
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import barfbow


class ChromaticCenterTests(unittest.TestCase):
    def test_odd_ramp_interpolates_on_short_hue_arcs(self):
        rows = barfbow.build_divergent_palette(
            5, 350, 90, 30, 80, 80, 40, chromatic=True, center_hue=10, center_chroma=20
        )[-1]
        self.assertEqual([row[1:] for row in rows], [
            (30, 80, 350), (55, 50, 0), (80, 20, 10), (55, 30, 50), (30, 40, 90),
        ])

    def test_even_ramp_straddles_dark_center(self):
        rows = barfbow.build_divergent_palette(
            4, 80, 320, 90, 30, 84, 54, chromatic=True, center_hue=20, center_chroma=24
        )[-1]
        self.assertEqual([row[1:] for row in rows], [
            (90, 84, 80), (50, 44, 40), (50, 34, 0), (90, 54, 320),
        ])

    def test_endpoints_and_legacy_neutral(self):
        for n in (2, 3, 4, 100, 301, 1000):
            with self.subTest(n=n):
                args = n, 90, 270, 30, 85, 85, 25
                classic = barfbow.build_divergent_palette(*args)
                chromatic = barfbow.build_divergent_palette(*args, chromatic=True)
                self.assertEqual(chromatic[:3], classic[:3])
                for i in (0, -1):
                    self.assertEqual(chromatic[-1][i], classic[-1][i])
                self.assertEqual(
                    barfbow.build_divergent_palette(*args, chromatic=True, center_chroma=0),
                    barfbow.build_divergent_palette(*args, neutral=True),
                )

    def test_achromatic_end_has_no_effect_on_interpolated_hue(self):
        rows = barfbow.build_divergent_palette(
            5, 200, 265, 20, 75, 0, 80, chromatic=True, center_hue=-10, center_chroma=120
        )[-1]
        self.assertEqual(rows[1][1:], (47.5, 50, 350))
        self.assertEqual(rows[2][1:], (75, 100, 350))

    def test_cli_writes_exact_center_and_passes_it_to_png(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "palette.csv"
            argv = ["barfbow.py", "--divergent", "--N", "3", "--chromatic", "--L2", "70.125",
                    "--center-hue", "208.375", "--center-chroma", "41.875",
                    "--save-csv", "--csv-path", str(path)]
            with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()), \
                    patch.object(barfbow, "show_swatch_grid") as plot:
                barfbow.main()
            with path.open(encoding="utf-8", newline="") as stream:
                center = list(csv.DictReader(stream))[1]
        expected = (70.125, 41.875, 208.375)
        self.assertEqual(tuple(float(center[k]) for k in ("L%", "C%", "h°")), expected)
        self.assertEqual(center["Hex"], barfbow.oklch_to_srgb_hex(*expected))
        self.assertEqual(plot.call_args.args[0][1], (center["Hex"], *expected))
        self.assertIn("208.375°", plot.call_args.kwargs["title"])
        self.assertIn("41.875%", plot.call_args.kwargs["title"])

    def test_cli_rejects_conflicting_or_nonfinite_controls(self):
        for args in (["--chromatic"], ["--divergent", "--neutral", "--chromatic"],
                     ["--divergent", "--center-hue", "90"],
                     ["--divergent", "--chromatic", "--center-chroma", "nan"]):
            with self.subTest(args=args), patch.object(sys, "argv", ["barfbow.py", *args]), \
                    redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                barfbow.main()
            self.assertEqual(error.exception.code, 2)
