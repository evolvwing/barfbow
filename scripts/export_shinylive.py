#!/usr/bin/env python3
"""Export the Barfbow app with only its intentional ShinyLive inputs."""

from __future__ import annotations

import argparse
import base64
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP_FILES = (
    Path("app.py"),
    Path("inspection.py"),
    Path("exports.py"),
    Path("studio.html"),
    Path("studio.css"),
    Path("examples.js"),
    Path("profile.js"),
    Path("cylinders.js"),
    Path("studio.js"),
    Path("barfbow.py"),
    Path("color_names_meodai.csv"),
    Path("requirements.txt"),
    Path("docs/barfbow_logo1.png"),
    Path("docs/barfbow_logo2.png"),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a static, browser-side Barfbow site with ShinyLive."
    )
    parser.add_argument(
        "output",
        nargs="?",
        default="_site",
        type=Path,
        help="empty or nonexistent output directory (default: _site)",
    )
    return parser.parse_args()


def startup_requirements():
    return "".join(
        line for line in (ROOT / "requirements.txt").read_text().splitlines(True)
        if not line.startswith("matplotlib")
    )


def defer_plotting(output: Path):
    # Stage with full requirements so all wheels are available locally. Only
    # change startup requirements after ShinyLive has resolved dependencies.
    bundle = json.loads((output / "app.json").read_text(encoding="utf-8"))
    requirements = next(f for f in bundle if f["name"] == "requirements.txt")
    requirements["content"] = startup_requirements()
    (output / "app.json").write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")


def verify_bundle(output: Path) -> None:
    """Reject missing files and unintentional additions, including private inputs."""
    bundle = json.loads((output / "app.json").read_text(encoding="utf-8"))
    expected = {p.as_posix() for p in APP_FILES}
    if {f["name"] for f in bundle} != expected or len(bundle) != len(expected):
        raise RuntimeError("Unexpected ShinyLive file list")
    for item in bundle:
        raw = item["content"]
        payload = base64.b64decode(raw) if item["type"] == "binary" else raw.encode()
        path = ROOT / item["name"]
        expected_bytes = (startup_requirements().encode() if path.name == "requirements.txt"
                          else path.read_bytes())
        if payload != expected_bytes:
            raise RuntimeError(f"Export changed {item['name']}")
    packages = output / "shinylive" / "pyodide"
    if not any(packages.glob("matplotlib-*.whl")):
        raise RuntimeError("Missing offline Matplotlib wheel")


def startup_preview(output: Path) -> None:
    """Show the default strip while the client loads Python and dependencies."""
    sys.path.insert(0, str(ROOT))
    from app import DEFAULTS, build

    colors = [row[0] for row in build(DEFAULTS).rows]
    gradient = ",".join(colors)
    # Outside the React mount. Never obscure load failures or intercept clicks.
    banner = f"""
    <div id="loading-palette" role="status"
      style="position:fixed;inset:5% 8% auto;pointer-events:none;text-align:center;
             font:16px system-ui;color:#173c38;background:white;padding:14px;border-radius:10px">
      <strong>Barfbow</strong> · Loading the studio… Default palette
      <div style="height:34px;margin-top:10px;background:linear-gradient(90deg,{gradient})"></div>
    </div>
    <script>
      const banner = document.getElementById("loading-palette");
      const check = setInterval(() => {{
        if (document.querySelector("iframe")?.contentDocument?.querySelector("#studio")) {{
          clearInterval(check);
          banner.remove();
        }}
      }}, 200);
      setTimeout(() => {{ clearInterval(check); banner.remove(); }}, 60000);
    </script>
    """
    page = output / "index.html"
    html = page.read_text(encoding="utf-8").replace("<title>Shiny App</title>", "<title>Barfbow</title>")
    page.write_text(html.replace("</body>", banner + "</body>"), encoding="utf-8")


def main() -> None:
    output = parse_args().output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"Refusing to overwrite nonempty output directory: {output}")

    missing = [str(path) for path in APP_FILES if not (ROOT / path).is_file()]
    if missing:
        raise SystemExit(f"Missing ShinyLive app files: {', '.join(missing)}")

    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="barfbow-shinylive-") as temp_dir:
        app_dir = Path(temp_dir)
        for relative_path in APP_FILES:
            destination = app_dir / relative_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative_path, destination)

        subprocess.run(
            ["shinylive", "export", str(app_dir), str(output)],
            check=True,
        )

    defer_plotting(output)
    verify_bundle(output)
    startup_preview(output)


if __name__ == "__main__":
    main()
