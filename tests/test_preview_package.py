"""Portable distribution checks with no dependency on a WebAssembly download."""

import base64
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from scripts import export_shinylive as site
from scripts.package_preview import write_examples


class PackageTests(unittest.TestCase):
    def test_manifest_and_deferred_plotting(self):
        # Exercise both ShinyLive payload encodings with the real app files.
        entries = []
        for path in site.APP_FILES:
            blob = (site.ROOT / path).read_bytes()
            binary = path.suffix == ".png"
            entries.append(dict(name=path.as_posix(), type="binary" if binary else "text",
                                content=base64.b64encode(blob).decode() if binary else blob.decode()))

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            manifest = folder / "app.json"
            manifest.write_text(json.dumps(entries), encoding="utf-8")
            site.defer_plotting(folder)
            with self.assertRaisesRegex(RuntimeError, "Matplotlib"):
                site.verify_bundle(folder)
            wheels = folder / "shinylive" / "pyodide"
            wheels.mkdir(parents=True)
            (wheels / "matplotlib-example.whl").touch()
            site.verify_bundle(folder)

            bundle = json.loads(manifest.read_text(encoding="utf-8"))
            requirements = next(item for item in bundle if item["name"] == "requirements.txt")
            self.assertNotIn("matplotlib", requirements["content"])
            self.assertIn("shiny", requirements["content"])
            # A missing renderer would break all three views in the Pages app.
            missing = [entry for entry in bundle if entry["name"] != "cylinders.js"]
            manifest.write_text(json.dumps(missing), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "file list"):
                site.verify_bundle(folder)
            manifest.write_text(json.dumps(bundle + [bundle[0]]), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "file list"):
                site.verify_bundle(folder)
            bundle[0]["content"] = "changed"
            manifest.write_text(json.dumps(bundle), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "changed"):
                site.verify_bundle(folder)

    def test_review_examples(self):
        stream = BytesIO()
        with ZipFile(stream, "w") as bundle:
            write_examples(bundle)
        with ZipFile(stream) as bundle:
            self.assertIsNone(bundle.testzip())
            self.assertEqual(len(bundle.namelist()), 7 * 6)
            total = 0
            for path in bundle.namelist():
                if not path.endswith(".csv"):
                    continue
                rows = list(csv.DictReader(StringIO(bundle.read(path).decode())))
                total += len(rows)
                stem = path[:-4]
                self.assertEqual(bundle.read(stem + ".ase")[:4], b"ASEF")
                for ext in [".R", ".py", ".svg", ".css"]:
                    content = bundle.read(stem + ext).decode()
                    self.assertIn(rows[0]["Hex"], content)
                    self.assertIn(rows[-1]["Hex"], content)
                if "large_delta" in path:
                    self.assertEqual(path, "examples/large_delta/sana_calda.csv")
                    self.assertEqual(rows[-1]["Hex"], "#1F2A56")
            self.assertEqual(total, 2129)
