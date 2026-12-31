"""Build an optional local review archive using the same files as GitHub Pages."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.export_shinylive import ROOT, verify_bundle
import app
import exports


def write_examples(bundle):
    cases = {key: app.DEFAULTS | preset for key, preset in app.README_PRESETS.items()}
    cases["large_delta"] = app.resolve("?divergent=1&delta_c=-60")
    cases["neutral"] = cases["divergent"] | {"neutral": True}
    for key, settings in cases.items():
        settings.pop("label", None)
        state = app.build(settings)
        name = state.palette_name
        base = f"examples/{key}/{name}"
        for kind in ("ase", "css", "csv", "py", "svg"):
            bundle.writestr(f"{base}.{kind}", exports.encode(kind, state.rows, name))
        bundle.writestr(f"{base}.R", app.r_palette_script(state.rows, name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=Path("Barfbow-preview.zip"))
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"Already exists: {args.output}")
    with tempfile.TemporaryDirectory(prefix="barfbow-review-") as root:
        site = Path(root) / "barfbow"
        subprocess.run([sys.executable, str(ROOT / "scripts/export_shinylive.py"), str(site)], check=True)
        verify_bundle(site)
        with ZipFile(args.output, "x", ZIP_DEFLATED) as bundle:
            bundle.write(ROOT / "scripts/preview_server.py", "__main__.py")
            bundle.write(ROOT / "LICENSE", "LICENSE")
            bundle.writestr("START.txt", """Barfbow · branch preview
Run the intact ZIP with Python 3.10 or newer in the download directory.

    python3 Barfbow-preview.zip

On Windows, use py -3 Barfbow-preview.zip
If port 8008 is in use, add --port 8009 to the command.
The browser opens on this computer. Keep the command running and use Ctrl+C to stop.
Share links from this build point to the local preview.

You can also extract the examples folder on its own. Each folder has ordered
CSV samples, an Illustrator ASE library, SVG, CSS, Python and a sourceable R file.
The large_delta example is sana_calda and ends in #1F2A56.
""")
            for file in sorted(site.rglob("*")):
                if file.is_file():
                    bundle.write(file, file.relative_to(root).as_posix())
            write_examples(bundle)
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
