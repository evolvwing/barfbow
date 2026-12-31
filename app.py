#!/usr/bin/env python3
"""Interactive Shiny front end for barfbow."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import sys
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from math import atan2, ceil, cos, degrees, isfinite, radians, sin
from pathlib import Path
from urllib.parse import parse_qs

from shiny import App, Inputs, Outputs, Session, reactive, render, ui

import barfbow
import exports
import inspection


APP_VERSION_DATE = "September 20, 2026"


@dataclass(frozen=True)
class PaletteState:
    rows: list[tuple[str, float, float, float]]
    chroma_ranges: list[tuple[str, float, int, int]]
    title: str
    luminance_cycles: float
    reverse_dot_fade: bool
    mode_label: str
    palette_name: str
    divergent: bool


PALETTE_ADJECTIVES: dict[str, tuple[tuple[str, str, str], ...]] = {
    # Entries are (masculine, feminine, language family); identical forms are
    # gender-invariant. Accents are omitted to keep filenames and URLs portable.
    "vivid": (
        ("vif", "vive", "french"), ("ardent", "ardente", "french"),
        ("joyeux", "joyeuse", "french"), ("intense", "intense", "french"),
        ("vivant", "vivante", "french"), ("sature", "saturee", "french"),
        ("vivo", "viva", "iberic"), ("alegre", "alegre", "iberic"),
        ("fuerte", "fuerte", "iberic"), ("radiante", "radiante", "iberic"),
        ("nitido", "nitida", "iberic"),
        ("vivace", "vivace", "italian"), ("acceso", "accesa", "italian"),
        ("intenso", "intensa", "italian"), ("gaio", "gaia", "italian"),
    ),
    "muted": (
        ("calme", "calme", "french"), ("doux", "douce", "french"),
        ("pale", "pale", "french"), ("mat", "mate", "french"),
        ("sobre", "sobre", "french"), ("feutre", "feutree", "french"),
        ("suave", "suave", "iberic"), ("tenue", "tenue", "iberic"),
        ("opaco", "opaca", "iberic"), ("calmo", "calma", "iberic"),
        ("mate", "mate", "iberic"),
        ("fioco", "fioca", "italian"), ("velato", "velata", "italian"),
        ("spento", "spenta", "italian"), ("pacato", "pacata", "italian"),
    ),
    "dark": (
        ("noir", "noire", "french"), ("obscur", "obscure", "french"),
        ("sombre", "sombre", "french"), ("bruni", "brunie", "french"),
        ("dense", "dense", "french"), ("profond", "profonde", "french"),
        ("negro", "negra", "iberic"), ("oscuro", "oscura", "iberic"),
        ("hondo", "honda", "iberic"), ("umbrio", "umbria", "iberic"),
        ("nocturno", "nocturna", "iberic"),
        ("scuro", "scura", "italian"), ("fosco", "fosca", "italian"),
        ("cupo", "cupa", "italian"), ("tetro", "tetra", "italian"),
    ),
    "light": (
        ("clair", "claire", "french"), ("blond", "blonde", "french"),
        ("dore", "doree", "french"), ("leger", "legere", "french"),
        ("solaire", "solaire", "french"), ("laiteux", "laiteuse", "french"),
        ("claro", "clara", "iberic"), ("leve", "leve", "iberic"),
        ("dorado", "dorada", "iberic"), ("palido", "palida", "iberic"),
        ("blanco", "blanca", "iberic"),
        ("chiaro", "chiara", "italian"), ("lieve", "lieve", "italian"),
        ("aureo", "aurea", "italian"), ("bianco", "bianca", "italian"),
    ),
    "warm": (
        ("chaud", "chaude", "french"), ("ambre", "ambree", "french"),
        ("cuivre", "cuivree", "french"), ("fauve", "fauve", "french"),
        ("roux", "rousse", "french"), ("torride", "torride", "french"),
        ("calido", "calida", "iberic"), ("tibio", "tibia", "iberic"),
        ("rojizo", "rojiza", "iberic"), ("solar", "solar", "iberic"),
        ("caldo", "calda", "italian"), ("tiepido", "tiepida", "italian"),
        ("ramato", "ramata", "italian"), ("fulvo", "fulva", "italian"),
        ("solare", "solare", "italian"),
    ),
    "cool": (
        ("frais", "fraiche", "french"), ("glace", "glacee", "french"),
        ("bleute", "bleutee", "french"), ("marin", "marine", "french"),
        ("polaire", "polaire", "french"), ("givre", "givree", "french"),
        ("frio", "fria", "iberic"), ("glacial", "glacial", "iberic"),
        ("azulado", "azulada", "iberic"), ("marino", "marina", "iberic"),
        ("freddo", "fredda", "italian"), ("gelido", "gelida", "italian"),
        ("azzurro", "azzurra", "italian"), ("ceruleo", "cerulea", "italian"),
        ("boreale", "boreale", "italian"),
    ),
    "balanced": (
        ("neutre", "neutre", "french"), ("egal", "egale", "french"),
        ("stable", "stable", "french"), ("subtil", "subtile", "french"),
        ("pose", "posee", "french"), ("uni", "unie", "french"),
        ("neutro", "neutra", "iberic"), ("sereno", "serena", "iberic"),
        ("quieto", "quieta", "iberic"), ("estable", "estable", "iberic"),
        ("equo", "equa", "italian"), ("placido", "placida", "italian"),
        ("gentile", "gentile", "italian"), ("armonico", "armonica", "italian"),
        ("sottile", "sottile", "italian"),
    ),
}

PALETTE_COMPANION_GROUPS: dict[str, tuple[str, ...]] = {
    # Each region contributes the same number of ASCII-safe place and given-name
    # tokens, so no region dominates the deterministic selection.
    "africa": (
        "accra", "aswan", "dakar", "kigali", "lagos",
        "amara", "chidi", "kwame", "nia", "zuri",
    ),
    "americas": (
        "cusco", "havana", "lima", "oaxaca", "quito",
        "alba", "ines", "mateo", "noa", "tiago",
    ),
    "east_asia": (
        "busan", "kyoto", "osaka", "seoul", "taipei",
        "aiko", "haruto", "kenji", "mei", "ren",
    ),
    "south_southeast_asia": (
        "bali", "hanoi", "jaipur", "kathmandu", "kochi",
        "anaya", "arjun", "kiran", "priya", "ravi",
    ),
    "west_central_asia": (
        "amman", "baku", "beirut", "bukhara", "samarkand",
        "amir", "deniz", "laila", "omar", "sana",
    ),
    "europe": (
        "arles", "coimbra", "lisboa", "ravenna", "sevilla",
        "alex", "freja", "luka", "sofia", "teo",
    ),
    "oceania": (
        "apia", "darwin", "hobart", "suva", "wellington",
        "kiri", "maia", "moana", "tane", "wiremu",
    ),
}

PALETTE_COMPANIONS = tuple(
    token
    for group in PALETTE_COMPANION_GROUPS.values()
    for token in group
)

PALETTE_NAME_GENDERS = {
    # Ambiguous or widely cross-gender names use "neutral" and therefore only
    # combine with invariant adjective forms.
    "amara": "f", "chidi": "m", "kwame": "m", "nia": "f", "zuri": "neutral",
    "alba": "f", "ines": "f", "mateo": "m", "noa": "neutral", "tiago": "m",
    "aiko": "f", "haruto": "m", "kenji": "m", "mei": "f", "ren": "neutral",
    "anaya": "f", "arjun": "m", "kiran": "neutral", "priya": "f", "ravi": "m",
    "amir": "m", "deniz": "neutral", "laila": "f", "omar": "m", "sana": "f",
    "alex": "neutral", "freja": "f", "luka": "m", "sofia": "f", "teo": "m",
    "kiri": "neutral", "maia": "f", "moana": "f", "tane": "m", "wiremu": "m",
}

# Descriptive adjectives normally follow the noun in these Romance-language
# families. Keeping this as data makes it straightforward to add a language or
# a deliberately preposed class of adjectives later.
PALETTE_ADJECTIVE_ORDER = {
    "french": "after",
    "iberic": "after",
    "italian": "after",
}


_cli = barfbow.build_parser().parse_args([])
DEFAULTS = dict(
    n=_cli.N, h_orbits=_cli.H_orbits, h1=_cli.h1, h2=(_cli.h1 + 180) % 360,
    l_cycles=_cli.L_cycles, l1=_cli.L1, l2=_cli.L2, c1=_cli.c1,
    delta_mode="add", delta_c=_cli.deltaC, c_mode=_cli.C_mode,
    c_interval=12, divergent=_cli.divergent, neutral=False,
)

README_PRESETS: dict[str, dict[str, object]] = {
    "default": {
        **DEFAULTS,
        "label": "Chroma Rainbows · 100 colors",
    },
    "categorical": {
        "label": "Categorical · 26 distinct colors",
        "divergent": False,
        "n": 26,
        "h_orbits": 3.6,
        "h1": 300,
        "h2": 120,
        "l_cycles": 2.4,
        "l1": 35,
        "l2": 85,
        "c1": 80,
        "delta_mode": "halve",
        "delta_c": -50,
        "c_mode": "L",
        "c_interval": 12,
    },
    "sequential": {
        "label": "Sequential - Blue-to-Yellow",
        "divergent": False,
        "n": 1000,
        "h_orbits": 0.5,
        "h1": 280,
        "h2": 100,
        "l_cycles": 0.5,
        "l1": 30,
        "l2": 85,
        "c1": 55,
        "delta_mode": "add",
        "delta_c": -30,
        "c_mode": "L",
        "c_interval": 12,
    },
    "divergent": {
        "label": "Divergent - Blue-Bright-Red",
        "divergent": True,
        "n": 301,
        "h_orbits": 0,
        "h1": 260,
        "h2": 30,
        "l_cycles": 1,
        "l1": 50,
        "l2": 98,
        "c1": 85,
        "delta_mode": "add",
        "delta_c": 0,
        "c_mode": "L",
        "c_interval": 12,
    },
    "divergent_dark": {
        "label": "Divergent - Blue-Dark-Red",
        "divergent": True,
        "n": 301,
        "h_orbits": 0,
        "h1": 260,
        "h2": 30,
        "l_cycles": 1,
        "l1": 90,
        "l2": 10,
        "c1": 85,
        "delta_mode": "add",
        "delta_c": 0,
        "c_mode": "L",
        "c_interval": 12,
    },
}


def luminance_cycle_max(n: int | float) -> float:
    """Return the N-aware upper bound for lightness cycles."""
    color_count = max(2, min(1000, int(round(float(n)))))
    return color_count / 2.0 if color_count < 25 else 12.0


def parse_shared_parameters(search: str) -> dict[str, object]:
    """Parse and bound palette controls from a generated share-link query."""
    query = parse_qs(search.removeprefix("?"), keep_blank_values=False)
    values: dict[str, object] = {}

    numeric_specs = {
        "n": (2, 1000, True),
        "h_orbits": (-8, 8, False),
        "h1": (0, 359, False),
        "h2": (0, 359, False),
        "l_cycles": (0.1, 12, False),
        "l1": (0, 100, False),
        "l2": (0, 100, False),
        "c1": (0, 100, False),
        "delta_c": (-100, 100, False),
        "c_interval": (1, 1000, True),
    }
    for name, (lower, upper, integer) in numeric_specs.items():
        if name not in query:
            continue
        try:
            value = float(query[name][0])
            if not isfinite(value):
                continue
            value = max(lower, min(upper, value))
        except ValueError:
            continue
        values[name] = int(value) if integer else value

    if "n" in values and "c_interval" in values:
        values["c_interval"] = min(int(values["c_interval"]), int(values["n"]))
    if "n" in values and "l_cycles" in values:
        values["l_cycles"] = min(
            float(values["l_cycles"]),
            luminance_cycle_max(int(values["n"])),
        )

    if query.get("delta_mode", [""])[0] in {"add", "halve"}:
        values["delta_mode"] = query["delta_mode"][0]
    if query.get("c_mode", [""])[0] in {"L", "H", "k"}:
        values["c_mode"] = query["c_mode"][0]
    if "divergent" in query:
        values["divergent"] = query["divergent"][0].lower() in {"1", "true", "yes", "on"}
    if "neutral" in query:
        values["neutral"] = query["neutral"][0].lower() in {"1", "true", "yes", "on"}
    palette_name = query.get("palette_name", [""])[0]
    if re.fullmatch(r"[a-z][a-z0-9_]{2,63}", palette_name):
        # Informational only: the authoritative name is regenerated from the
        # palette rows so a modified URL cannot relabel a different palette.
        values["palette_name"] = palette_name
    return values


def palette_adjective_details(family: str, companion: str, digest: bytes) -> tuple[str, str]:
    """Choose an agreeing adjective and return its Romance language family."""
    choices = PALETTE_ADJECTIVES[family]
    gender = PALETTE_NAME_GENDERS.get(companion, "place")
    if gender == "neutral":
        invariant = tuple(pair for pair in choices if pair[0] == pair[1])
        masculine, _feminine, language = invariant[
            int.from_bytes(digest[:2], "big") % len(invariant)
        ]
        return masculine, language

    masculine, feminine, language = choices[int.from_bytes(digest[:2], "big") % len(choices)]
    if gender == "f":
        return feminine, language
    if gender == "m":
        return masculine, language
    return (masculine, feminine)[int.from_bytes(digest[4:6], "big") % 2], language


def palette_adjective(family: str, companion: str, digest: bytes) -> str:
    """Choose an adjective that agrees with a name and balances place names."""
    return palette_adjective_details(family, companion, digest)[0]


def order_palette_name(companion: str, adjective: str, language: str) -> str:
    """Order a palette epithet according to its adjective's language family."""
    if PALETTE_ADJECTIVE_ORDER.get(language, "after") == "before":
        return f"{adjective}_{companion}"
    return f"{companion}_{adjective}"


def generate_palette_name(rows: list[tuple[str, float, float, float]]) -> str:
    """Return a deterministic, feature-aware Romance-style palette slug."""
    if not rows:
        return "lisboa_sereno"

    average_lightness = sum(row[1] for row in rows) / len(rows)
    average_chroma = sum(row[2] for row in rows) / len(rows)
    hue_x = sum(max(1.0, row[2]) * cos(radians(row[3])) for row in rows)
    hue_y = sum(max(1.0, row[2]) * sin(radians(row[3])) for row in rows)
    average_hue = degrees(atan2(hue_y, hue_x)) % 360.0

    if average_chroma >= 65:
        family = "vivid"
    elif average_chroma <= 30:
        family = "muted"
    elif average_lightness >= 72:
        family = "light"
    elif average_lightness <= 42:
        family = "dark"
    elif average_hue >= 315 or average_hue < 125:
        family = "warm"
    elif 155 <= average_hue < 300:
        family = "cool"
    else:
        family = "balanced"

    fingerprint = "|".join(
        f"{color}:{lightness:.6g}:{chroma:.6g}:{hue:.6g}"
        for color, lightness, chroma, hue in rows
    ).encode("ascii")
    digest = hashlib.sha256(fingerprint).digest()
    companion = PALETTE_COMPANIONS[int.from_bytes(digest[2:4], "big") % len(PALETTE_COMPANIONS)]
    adjective, language = palette_adjective_details(family, companion, digest)
    return order_palette_name(companion, adjective, language)


def r_palette_script(rows: list[tuple[str, float, float, float]], palette_name: str) -> str:
    """Return a self-documenting R palette object with ggplot2 helpers."""
    colors = ", ".join(f'"{row[0]}"' for row in rows)
    return "\n".join(
        [
            "# Generated by barfbow.",
            "# Quick start:",
            f'#   source("{palette_name}.R")',
            f"#   plot(1:length({palette_name}), col = {palette_name}, pch = 19)",
            "#   ggplot(...) + scale_colour_barfbow()",
            "#   ggplot(...) + scale_fill_barfbow()",
            "# For continuous ggplot2 data, add: discrete = FALSE",
            "",
            "# Palette data: a compact character vector of hexadecimal sRGB colors.",
            f"{palette_name} <- c({colors})",
            "",
            "# Stable aliases: these let the helper functions work regardless of the",
            "# generated palette name and retain that name as metadata.",
            f"barfbow_palette <- {palette_name}",
            f'barfbow_palette_name <- "{palette_name}"',
            "",
            "# Return the palette colors. Set reverse = TRUE to invert their order.",
            "barfbow_colors <- function(reverse = FALSE) {",
            "  colors <- unname(barfbow_palette)",
            "  if (reverse) rev(colors) else colors",
            "}",
            "",
            "# Apply the palette to ggplot2's colour aesthetic.",
            "# discrete = TRUE maps categories; FALSE creates a continuous gradient.",
            "scale_colour_barfbow <- function(..., reverse = FALSE, discrete = TRUE) {",
            "  colors <- barfbow_colors(reverse)",
            "  if (discrete) {",
            "    ggplot2::scale_colour_manual(values = colors, ...)",
            "  } else {",
            "    ggplot2::scale_colour_gradientn(colours = colors, ...)",
            "  }",
            "}",
            "# American-English alias for scale_colour_barfbow().",
            "scale_color_barfbow <- scale_colour_barfbow",
            "",
            "# Apply the palette to ggplot2's fill aesthetic.",
            "# discrete = TRUE maps categories; FALSE creates a continuous gradient.",
            "scale_fill_barfbow <- function(..., reverse = FALSE, discrete = TRUE) {",
            "  colors <- barfbow_colors(reverse)",
            "  if (discrete) {",
            "    ggplot2::scale_fill_manual(values = colors, ...)",
            "  } else {",
            "    ggplot2::scale_fill_gradientn(colours = colors, ...)",
            "  }",
            "}",
            "",
        ]
    )


def chroma_block_count(
    n: int, h_orbits: float, l_cycles: float, c_mode: str, divergent: bool
) -> int:
    """Return the number of chroma blocks produced by the current controls."""
    n = max(2, int(n))
    if divergent:
        return 2
    if c_mode == "H":
        h_step = float(h_orbits) * (360.0 / n)
        return max(1, int(abs(h_step) * (n - 1) // 360.0) + 1)
    if c_mode == "L":
        half_period = max(1, int(round((n - 1) / (2.0 * max(0.0001, float(l_cycles))))))
        return max(1, ((n - 1) // (2 * half_period)) + 1)
    return max(1, ((n - 1) // int(c_mode)) + 1)


def make_palette_state(
    *,
    n: int,
    h_orbits: float,
    h1: float,
    h2: float,
    l1: float,
    l2: float,
    l_cycles: float,
    c1: float,
    delta_c: float | None,
    c_mode: str,
    divergent: bool,
    neutral: bool = False,
) -> PaletteState:
    """Normalize app inputs and call the same palette builders as the CLI."""
    n = max(2, int(n))
    h_orbits = float(h_orbits)
    h1 = float(h1) % 360.0
    h2 = float(h2) % 360.0
    if not divergent:
        l1 = max(0.0, min(100.0, float(l1)))
        l2 = max(0.0, min(100.0, float(l2)))
    else:
        l1, l2 = float(l1), float(l2)
    l_cycles = 1.0 if divergent else max(0.0001, float(l_cycles))
    c1 = max(0.0, min(100.0, float(c1)))

    chroma_blocks = chroma_block_count(n, h_orbits, l_cycles, c_mode, divergent)

    if delta_c is None:
        c_values = tuple(max(0.0, min(100.0, c1 / (2**index))) for index in range(chroma_blocks))
    else:
        c_values = tuple(
            max(0.0, min(100.0, c1 + index * float(delta_c)))
            for index in range(chroma_blocks)
        )

    if divergent:
        split_index = int(ceil(n / 2.0))
        _, _, chroma_ranges, rows = barfbow.build_divergent_palette(
            n, h1, h2, l1, l2, c_values[0], c_values[1], neutral=neutral
        )
        title = barfbow.divergent_palette_title(
            n, h1, h2, l1, l2, c_values[0], c_values[1], split_index, neutral=neutral
        )
        mode_label = "Divergent · 2 fixed hue families"
    else:
        _, _, chroma_ranges, rows = barfbow.build_palette(
            n, h_orbits, h1, l1, l2, l_cycles, c_values, c_mode
        )
        title = barfbow.palette_title(
            n, h_orbits, h1, l1, l2, l_cycles, c1, delta_c, c_mode
        )
        mode_label = f"Normal · C-mode {c_mode}"

    return PaletteState(
        rows, chroma_ranges, title, l_cycles, l1 > l2, mode_label,
        generate_palette_name(rows), divergent,
    )


WHEEL_RADIAL_STEPS = 36


@lru_cache(maxsize=36 * 32)
def _wheel_gradient(chroma: float, lightness: float) -> str:
    """Return a hue ring at one true OKLCh lightness and chroma."""
    stops = []
    for hue in range(0, 361, 10):
        color = barfbow.oklch_to_srgb_hex(lightness, chroma, hue)
        stops.append(f"{color} {hue}deg")
    return ",".join(stops)


def ring_lightness(index):
    fraction = index / (WHEEL_RADIAL_STEPS - 1)
    return 100 - fraction * (100 - barfbow.WHEEL_MIN_LIGHTNESS)


@lru_cache(maxsize=32)
def _wheel_surface_html(chroma: float) -> str:
    """Render the wheel as nested, gamut-fitted OKLCh lightness layers."""
    rings = []
    for radial_index in reversed(range(WHEEL_RADIAL_STEPS)):
        outer_fraction = min(1, (radial_index + 0.5) / (WHEEL_RADIAL_STEPS - 1))
        lightness = ring_lightness(radial_index)
        inset = (1.0 - outer_fraction) * 50.0
        rings.append(
            '<span class="wheel-ring" '
            f'style="inset:{inset:.4f}%;--wheel:{_wheel_gradient(chroma, lightness)}"></span>'
        )
    return f'<div class="wheel-surface" aria-hidden="true">{"".join(rings)}</div>'


def resolve(search):
    """One transaction, including dependent limits and inactive controls."""
    values = parse_shared_parameters(search)
    values.pop("palette_name", None)
    settings = DEFAULTS | values
    if settings["divergent"]:
        settings["l_cycles"] = 1
        if "h2" not in values:
            settings["h2"] = (settings["h1"] + 180) % 360
        if "delta_c" not in values:
            settings["delta_c"] = 0
    settings["l_cycles"] = min(settings["l_cycles"], luminance_cycle_max(settings["n"]))
    settings["c_interval"] = min(settings["c_interval"], settings["n"])
    return settings


def build(settings):
    args = settings.copy()
    interval = args.pop("c_interval")
    if args["c_mode"] == "k":
        args["c_mode"] = str(interval)
    if args.pop("delta_mode") == "halve":
        args["delta_c"] = None
    return make_palette_state(**args)


def asset(filename):
    return Path(__file__).with_name(filename).read_text(encoding="utf-8")


FORMATS = ("csv", "png", "r", "py", "ase", "svg", "css")
app_ui = ui.page_fluid(
    ui.tags.style(ui.HTML(asset("studio.css"))),
    ui.HTML(asset("studio.html").replace("APP_VERSION_DATE", APP_VERSION_DATE)),
    ui.div(*(ui.download_button("download_" + fmt, fmt.upper()) for fmt in FORMATS),
           id="downloads"),
    ui.tags.script(ui.HTML(
        "const presets = " + json.dumps(README_PRESETS) + ";\n"
        + asset("examples.js") + "\n" + asset("studio.js")
    )),
    title="Barfbow · OKLCh palette studio",
)


def server(input: Inputs, output: Outputs, session: Session):
    current = reactive.value(None)

    @reactive.effect
    @reactive.event(input.edit)
    async def edit():
        request = input.edit()
        settings = resolve(request["search"])
        change = None
        if request.get("optimize"):
            settings, before, after = inspection.optimized(settings, lambda s: build(s).rows)
            change = [before, after]
        state = build(settings)
        current.set(state)
        await session.send_custom_message("palette", {
            "revision": request["revision"], "settings": settings,
            "name": state.palette_name, "blocks": state.chroma_ranges,
            "rows": [(*row, round(barfbow.fitted_chroma(row), 6)) for row in state.rows],
            "change": change, **inspection.inspect_rows(state.rows),
            "accents": [barfbow.oklch_to_srgb_hex(62, 85, settings[h]) for h in ("h1", "h2")],
        })

    # Background work runs outside the reactive flush. Yield frequently even on
    # single-threaded WebAssembly, where a thread pool is unavailable.
    tasks = set()
    requested_names = set()

    def schedule(coroutine):
        task = asyncio.create_task(coroutine)
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    def stop():
        for task in tasks:
            task.cancel()

    session.on_ended(stop)

    async def send_surface(chroma):
        for i in range(WHEEL_RADIAL_STEPS):
            _wheel_gradient(chroma, ring_lightness(i))
            await asyncio.sleep(0)
        await session.send_custom_message("surface", [chroma, _wheel_surface_html(chroma)])

    @reactive.effect
    @reactive.event(input.surface)
    def surface():
        schedule(send_surface(max(0, min(100, float(input.surface())))))

    async def send_names():
        for _ in barfbow.warm_color_name_index():
            await asyncio.sleep(0)
        found = {}
        while requested_names:
            color = requested_names.pop()
            found[color] = barfbow.closest_color_name(color)
            if len(found) % 20 == 0:
                await asyncio.sleep(0)
        await session.send_custom_message("names", found)

    @reactive.effect
    @reactive.event(input.lookup)
    def names():
        idle = not requested_names
        requested_names.update(color for color in list(input.lookup())[:1000]
                               if re.fullmatch("#[0-9A-F]{6}", color))
        if idle and requested_names:
            schedule(send_names())

    def register(fmt):
        extension = "R" if fmt == "r" else fmt

        @output(id="download_" + fmt)
        @render.download_button(filename=lambda: f"{current().palette_name}.{extension}")
        async def download():
            state = current()
            if fmt == "png":
                if sys.platform == "emscripten" and "matplotlib" not in sys.modules:
                    import micropip
                    await micropip.install("matplotlib")
                with tempfile.TemporaryDirectory(prefix="barfbow-shiny-") as tmp:
                    path = Path(tmp) / "palette.png"
                    barfbow.show_swatch_grid(
                        state.rows, state.chroma_ranges, state.title, state.luminance_cycles,
                        reverse_dot_fade=state.reverse_dot_fade, save_png=True,
                        png_path=str(path), show=False, palette_name=state.palette_name,
                    )
                    yield path.read_bytes()
            elif fmt == "r":
                yield r_palette_script(state.rows, state.palette_name)
            else:
                yield exports.encode(fmt, state.rows, state.palette_name)

    for fmt in FORMATS:
        register(fmt)


app = App(app_ui, server, static_assets=Path(__file__).with_name("docs"))
