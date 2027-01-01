# barfbow

<p align="center">
  <img src="docs/barfbow_logo1.png" alt="barfbow unicorn logo" width="420">
</p>

`barfbow` is an interactive Shiny app for designing OKLCh color
palettes in real time. It includes color-vision simulations, monochrome rendering,
named swatches, linked OKLCh cylinder views, presets, deterministic palette names, shareable
links, and palette exports.

**Use the live app:** [https://evolvwing.github.io/barfbow/](https://evolvwing.github.io/barfbow/)

## How to cite

[**Version 1.3.0**](https://github.com/evolvwing/barfbow/releases/tag/v1.3.0)

Martin, A. (2027). *Barfbow, an interactive Shiny palette laboratory for designing OKLCh color palettes* (Version v1.3.0) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.25882102](https://doi.org/10.5281/zenodo.25882102)

The [Zenodo DOI for all versions](https://doi.org/10.5281/zenodo.22853590) resolves to the latest archive. Cite the specific version you used for reproducibility.

**Archived version 1.2.0**

Martin, A. (2027). *Barfbow, an interactive Shiny palette laboratory for designing OKLCh color palettes* (Version v1.2.0) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.25861610](https://doi.org/10.5281/zenodo.25861610)

**Archived version 1.1.0**

Martin, A. (2026). *Barfbow, an interactive Shiny palette laboratory for designing OKLCh color palettes* (Version 1.1.0) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.25842178](https://doi.org/10.5281/zenodo.25842178)

**Archived version 1.0.1**  
Martin, A. (2026). Barfbow, an interactive Shiny laboratory for designing OKLCh color palettes (Version v1.0.1) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.22853591](https://doi.org/10.5281/zenodo.22853591)

---

## User guide

Choose the number of colors (`N`), then set how many times the palette should orbit the Hue wheel (`H-orbits`; positive values move clockwise). Colors cycle between two lightness levels (`L1` and `L2`) to add step-to-step contrast. Chroma can also shift in blocks, letting the palette move from vivid to muted colors, or the reverse.

![barfbow palette preview](docs/barfbow_preview.png)

## Interactive studio

Choose **Categorical**, **Sequential**, or either diverging example from the
preset menu. **Advanced controls** starts expanded so you can adjust hue,
OKLCh lightness and chroma immediately. Sliders move in tenths, except for sample
counts and group sizes, which use whole numbers. Type finer values beside
the sliders to preserve them in shared links and exports.
All presets start with **Add ΔC per block**. Chroma stays within 0–100%.
Chroma Rainbows uses the CLI default of ΔC = −30, giving 85, 55, 25, 0.
Categorical uses 3.6 turns and ΔC = −50, giving 80, 30, 0. Both 301-sample
diverging presets start at ΔC = 0. A single block needs no progression.
Half a lightness cycle can still have multiple hue or fixed-size blocks.
Choose **Halve per block** to halve chroma instead. Shared links and
favorites retain your choice.

- Tap a name above the palette to select its swatch and copy the HEX.
  The labels adapt to the available width and include both endpoints.
  The original strip stays pinned when you scroll through controls.
- Drag any cylinder horizontally to rotate all three views together. Drag
  vertically on **Isometric** to tilt it. **Top** shows hue by angle and
  requested chroma by radius. **Lateral** shows lightness vertically (0 to
  100) and projected chroma horizontally (−100% to +100%). The sign shows
  which side of center the sample is on. Rotating the cylinder changes its
  horizontal position while its chroma stays the same.
  All three views sit side by side below the simulations, even on phones.
  On narrow screens the angles above and below the Top view show the hues
  at twelve and six o'clock as you rotate. The curved arrow restores the
  starting angles without changing your palette.
- Hover over a projected color to inspect it. Tap to select and copy its
  HEX. For samples that project onto the same point, tap again to cycle
  through them. Use the arrow keys to rotate, Shift with Left or Right to
  step through samples, Home and End to reach the endpoints, and Enter to copy.
- Tap a strip to copy the displayed HEX. When a strip has focus, use arrow
  keys, Home or End to select and Enter or Space to copy. **Copy R vector**
  under **Export palette** copies the original colors. If clipboard access
  is blocked, select the text in the field that appears and copy manually.
- Open **Palette data** for the exact sample field, name, HEX, requested and
  fitted chroma. The selection follows edits, clamping to the last sample
  when the palette shrinks. In the table, use Up and Down to move by one row
  or Home and End to jump to the first and last samples.
- **Copy link** leaves a selectable URL. It stores the palette parameters.
  The name is regenerated from the colors. The selected sample, background,
  undo history and saved comparisons stay out of the link.
- **Favorite** stores a snapshot locally in this browser. Compare it beside the
  current palette, restore or remove it. When storage is unavailable snapshots
  last only for this session. Use Undo and Redo for recent edits.
- **Try in charts** draws synthetic scatter, line, heatmap and stacked bar
  examples on the selected background. Export all ordered samples, including
  duplicates, to CSV, a sourceable R script with ggplot2 helpers, a Python list,
  CSS properties, SVG or an Adobe Swatch Exchange (ASE) RGB library. In
  Illustrator use the Swatches panel's Open Swatch Library → Other Library.
  PNG uses the CLI renderer. Its first download loads Matplotlib.

### Reading the inspector

The nearest pair in each strip minimizes Euclidean distance in OKLab after
conversion of that strip's **displayed 8-bit sRGB** values. The three
color-vision simulations use Machado et al. (2009) at severity 1.0.
Click a row label to mark its closest pair in the strips, cylinder views and table.
The sample numbers and distance appear in **Distinguishability** below the
cylinders. Use **Line width** and **Point diameter** to preview the pair at your figure's mark sizes
in CSS pixels. Changing the background changes the visual comparison while
the distance stays fixed. No distance guarantees readability. Add labels
or shapes when needed.

**Optimize** searches nearby hue, lightness, chroma and
orbit settings, keeping the sample count and progression mode. It applies a
change only if the smallest pair distance across all five views increases.
The preview shows both strips and the changed parameters. Undo restores the
previous palette. Above 256 samples two monochrome values
must coincide, so the search skips these cases. For continuous scales, inspect
lightness reversals, flat steps and duplicates instead. The 1,000-sample
sequential example has 469 unique HEX values. Quantization can introduce small
reversals even when requested lightness is monotonic.

Open **Displayed lightness** to plot the OKLab lightness of the displayed
colors in sample order. Diamonds flag changes of direction and vertical ticks
mark equal consecutive values. Select a point on the plot or use arrow keys
to inspect the corresponding swatch. Diverging ramps have a midpoint guide.

### Choosing a diverging center

Choose a diverging preset or check **Diverging** under **Advanced controls**.
Leave both center options off for the original two fixed hues, or choose one.

- **Neutral midpoint** tapers each side to gray.
- **Chromatic center** lets you set the center hue and chroma with sliders
  or exact numbers. The defaults are 95° and 55%. The existing L2 control
  moves alongside them as **Center lightness**. Click the small color swatch
  beside the checkbox to copy the center HEX.

Click **mid1** to set the center hue halfway along the shorter arc between
the two endpoint hues. **mid2** selects the opposite midpoint. For example,
350° and 10° give 0° and 180°. If the endpoints are exactly 180° apart,
**mid1** uses their arithmetic mean after treating 360° as 0°. Both buttons
leave lightness and chroma unchanged. You can still adjust the hue manually.

Both sides blend smoothly toward L2. Lightness and chroma vary linearly,
and hue follows the shorter arc on each side. A center chroma of zero gives
the same colors as **Neutral midpoint**. Very light or dark centers can look
muted in sRGB. Try a center lightness of 75–85% for a more vivid color.

An odd sample count includes the center once. An even count places it
between the two middle samples. The swatch still shows the center, and
exports keep exactly the requested count. The center options require at
least three samples. With two samples both endpoints retain L2.

## Command-line interface

The Python palette engine and command-line interface remain supported as a
secondary way to generate palettes. Install the local command in editable mode:

```bash
python -m pip install -e .
```

After that, run either `python barfbow.py ...` from the repository or the
installed `barfbow ...` command.

Run with the default command:

```bash
python barfbow.py
```

Save a PNG preview:

```bash
python barfbow.py --save-png --png-path palette.png
```

Save both CSV and PNG:

```bash
python barfbow.py --save-csv --csv-path palette.csv --save-png --png-path palette.png
```

The current no-argument default is:

```bash
python3 barfbow.py --N 100 --H-orbits 2.5 --h1 90 --L1 30 --L2 85 --L-cycles 3.5 --c1 85 --deltaC -30 --C-mode L
```

## Parameters

- `--N`: number of colors.
- `--H-orbits`: number of Hue orbits around the 360 degree Hue wheel. Negative values reverse direction.
- `--h1`: initial Hue angle in degrees.
- `--h2`: second Hue angle for divergent palettes. Defaults to `h1 + 180`.
- `--L1` / `--L2`: OKLCh lightness endpoints, as percentages. Normal palettes clamp these to `0..100`; divergent palettes allow out-of-range values for steeper ramps.
- `--L-cycles`: number of lightness cycles from `L1` to `L2` and back.
- `--c1`: initial barfbow chroma percentage, clamped to `0..100`.
- `--deltaC`: chroma change between blocks. Use a number such as `-30`, or use `none` to halve each new block. In divergent mode, it defaults to `0` if omitted.
- `--C-mode`: chroma progression mode.
- `--divergent` creates a two-sided palette with fixed hues by default.
- `--neutral` and `--chromatic` select mutually exclusive centers for `--divergent`.
- `--center-hue` (degrees) and `--center-chroma` (0–100%) tune the chromatic center.
- `--save-csv` / `--csv-path`: write the generated table.
- `--save-png` / `--png-path`: save the PNG preview.

## Chroma Scale

barfbow chroma is a friendly `0..100` design scale. Internally, it maps to OKLCh chroma like this:

```text
OKLCh C = barfbow C% * 0.0032
```

So `--c1 100` requests OKLCh `C = 0.32`, which is 80% of an OKLCh `C = 0.4` reference scale. A few examples:

```text
barfbow C 100 -> OKLCh C 0.320 -> 80% of 0.4
barfbow C 85  -> OKLCh C 0.272 -> 68% of 0.4
barfbow C 50  -> OKLCh C 0.160 -> 40% of 0.4
```

Some OKLCh colors are outside what regular sRGB screens can display. When that happens, barfbow keeps the requested `L` and Hue, then reduces the rendered chroma just enough to fit inside sRGB. The terminal and CSV `C%` column show requested chroma. CSV appends `Fitted C%` on the same scale before 8-bit rounding. The default first color requests 85% and fits at about 19.16%.

## C-mode

`--C-mode` controls when chroma advances from one block to the next:

- `--C-mode L`: shift chroma after each full lightness cycle.
- `--C-mode H`: shift chroma after each full Hue orbit.
- `--C-mode k`: shift chroma every `k` colors, for example `--C-mode 12`. Non-integers are rounded down, negative values are made positive, and values below `1` become `1`.

Chroma values are generated as:

```text
c1, c1 + deltaC, c1 + 2 * deltaC, ...
```

and clamped to the `0..100` range. With `--deltaC none`, they become:

```text
c1, c1 / 2, c1 / 4, ...
```

## Divergent Mode

Use `--divergent` when you want a palette that separates into two opposing color families instead of walking continuously around the Hue wheel. This is useful for two-sided scales, contrasts, before/after groups, negative/positive values, or any palette where the middle should be the brightest point and each side should fade back toward a darker endpoint.

`--divergent` keeps `L-cycles` fixed at `1`. By default, colors `1..ceil(N/2)` use `h1` and the rest use `h2`. If omitted, `h2` defaults to the opposite hue, `h1 + 180`.

In divergent mode only, `L1` and `L2` are not clamped to `0..100`. Out-of-range lightness values can be used to make the ramp steeper; final RGB still clips to displayable sRGB.

Odd values of `N` produce a symmetric divergent palette because there is one shared center color at `L2`. For example, use `--N 201` instead of `--N 200` when you want 100 colors on each side plus one central peak color.

The endpoints use chroma `c1` and `c1 + deltaC`, clamped to `0..100`. If `--deltaC` is omitted in divergent mode, it defaults to `0`, so both ends use the same chroma.

```bash
python barfbow.py --divergent --N 16 --h1 340 --L1 50 --L2 80 --c1 85 --deltaC -30 --save-png
```

For a blue-to-red ramp with a gold center at sample 6 (`#E6C100`), run

```bash
python barfbow.py --divergent --N 11 --h1 260 --h2 30 --L1 34 --L2 82 \
  --chromatic --center-hue 95 --center-chroma 55 --save-csv
```

## Output

The PNG preview includes:

- original color swatches;
- protanopia, deuteranopia, and tritanopia simulations;
- a monochrome row;
- nearby color names from `color_names_meodai.csv`;
- sequence labels;
- OKLCh wheel views showing the full walk and each chroma block.

The color-name dataset is bundled locally in `color_names_meodai.csv` and is derived from the open `meodai/color-names` project.

## Examples

### Divergent blue-red ramp

This example uses divergent mode to make a two-sided palette with 301 colors. The first half moves from blue to pale blue using `h1=260`; the second half moves from pale red back to red using `h2=30`. Because `N=301` is odd, the brightest point at `L2=98` appears once as a shared center color.

```bash
python barfbow.py --divergent --N 301 --h1 260 --h2 30 --L1 50 --L2 98 --save-png
```

<p align="center">
  <img src="docs/barfbow_divergent_N301_h260_h30_L50_98.png" alt="barfbow divergent 301-color blue-red ramp example" width="100%">
</p>

### Categorical data

<p align="center">
  <img src="docs/barfbow_examples-02.jpg" alt="barfbow categorical palette example" width="100%">
</p>

### Sequential/continuous palette

<p align="center">
  <img src="docs/barfbow_examples-01.jpg" alt="barfbow sequential palette example" width="100%">
</p>

## Testing and release preparation

Run these commands from the repository root with Python 3.10 or newer.

```bash
python -m pip install -r requirements.txt shinylive==0.8.12 playwright
python -m playwright install chromium
python -m unittest discover -s tests
shiny run --port 8000 app.py
```

In another terminal run `python tests/browser.py http://127.0.0.1:8000/`.
Set `CHROMIUM` to use a specific executable. The browser test exercises
1440 × 844 and touch-enabled 390 × 844 layouts, restores each preset from
a fresh URL and compares all CSV and R colors with the engine. It also
checks cylinder visibility, rotation, picking and named swatches, including
laptop layouts at 1280 × 720 and 1024 × 768.

Build a static preview into a new directory, then serve it locally.

```bash
python scripts/export_shinylive.py _site
python -m http.server --directory _site --bind 127.0.0.1 8008
```

The exporter checks the file manifest, both mascots and local plotting wheel.
The same browser test accepts `http://127.0.0.1:8008/`. Allow time for
WebAssembly startup on each reload. For a quick check open
[the divergent regression case](http://127.0.0.1:8008/?n=100&divergent=1&h1=90&h2=270&l1=30&l2=85&c1=85&delta_c=-60).
Expect `sana_calda`, second chroma 25%, final `#1F2A56`.

### Portable review ZIP

To reproduce the self-contained preview with the exporter version used by
the Pages workflow, run the following from the repository root.

```bash
python scripts/package_preview.py Barfbow-preview.zip
python3 Barfbow-preview.zip
```

The first command builds an archive with the same checked ShinyLive assets,
the local launcher and seven sets of example exports. If you already have the
ZIP, run only the second command in the download folder. The launcher uses
only Python's standard library and listens on this computer at
`http://127.0.0.1:8008/barfbow/`. Leave the terminal open during review and
press Ctrl+C to stop. Preview links work locally while the server is running.
To try ASE or R files directly, extract the `examples` folder. With ggplot2
installed, run `Rscript tests/check_exports.R path/to/examples` from the
repository to check the seven R scripts against their CSVs and verify the
discrete and continuous ggplot2 scales.

### Release checks

Before release, review the branch diff, inspect the exported site under the
Pages subpath, test on physical phones and import an ASE library in Illustrator.
Check PNG and R outputs in the intended workflows. Keep version, citation,
tag, Pages deployment and Zenodo decisions separate from branch testing.
When preparing a new version, remove the previous release's top-level
`doi` from `CITATION.cff` before tagging. After Zenodo archives the GitHub
release, verify the version DOI and add it to the citation file and this guide.

## Legacy release

The original pre-Shiny command-line release is preserved in Git history at the
[`legacy-v0.1.0`](https://github.com/evolvwing/barfbow/tree/legacy-v0.1.0) tag.
It remains available for reproducibility, while version 1.0 and later present
the Shiny app as the primary barfbow interface. The current `barfbow.py` is not
legacy: it is the supported palette engine used by both the app and CLI.

## License

MIT. See `LICENSE`.

<p align="center">
  <img src="docs/barfbow_logo2.png" alt="barfbow frog wizard logo" width="420">
</p>
