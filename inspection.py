"""Display-space diagnostics for Barfbow. Distances are not safety thresholds."""

from functools import lru_cache
from math import dist

import barfbow


# Share conversions between strips and repeated edits without retaining palettes.
_lab = lru_cache(maxsize=8192)(barfbow.hex_to_oklab)


@lru_cache(maxsize=4096)
def _simulations(color):
    return (
        color,
        barfbow.simulate_cvd_hex(color, barfbow.M_PROT),
        barfbow.simulate_cvd_hex(color, barfbow.M_DEUT),
        barfbow.simulate_cvd_hex(color, barfbow.M_TRIT),
        barfbow.simulate_monochrome_hex(color),
    )


VIEWS = ("Original", "Protanopia", "Deuteranopia", "Tritanopia", "Monochrome")


def closest_pair(colors):
    """Exact nearest pair, breaking ties by original sample indices."""
    if len(colors) < 2:
        raise ValueError("At least two samples are required")
    first = {}
    duplicate = None
    for j, color in enumerate(colors):
        i = first.setdefault(color, j)
        if i != j and (duplicate is None or (i, j) < duplicate):
            duplicate = i, j
    if duplicate is not None:
        return [*duplicate, 0.0]

    # Sort on the widest coordinate. Once the separation on this axis
    # exceeds the best distance, no remaining point can be closer.
    points = list(map(_lab, colors))
    spans = [max(axis) - min(axis) for axis in zip(*points)]
    axis = spans.index(max(spans))
    order = sorted(range(len(points)), key=lambda i: points[i][axis])
    best = (float("inf"), 0, 1)
    for pos, i in enumerate(order):
        p = points[i]
        for next_pos in range(pos + 1, len(order)):
            j = order[next_pos]
            q = points[j]
            if q[axis] - p[axis] > best[0]:
                break
            best = min(best, (dist(p, q), min(i, j), max(i, j)))
    distance, i, j = best
    return [i, j, distance]


def inspect_rows(rows):
    """Measure the actual 8-bit sRGB samples, including after simulation."""
    views = zip(*(_simulations(row[0]) for row in rows))
    strips = dict(zip(VIEWS, map(list, views)))
    original = strips["Original"]
    lightness = [100 * _lab(color)[0] for color in original]
    # Mark the last point of a plateau if the next nonzero step changes
    # direction. Mark each flat step at its second point, including duplicates.
    turns, flats = [], []
    previous = 0
    for i, (left, right) in enumerate(zip(lightness, lightness[1:])):
        step = right - left
        if not step:
            flats.append(i + 1)
            continue
        if previous * step < 0:
            turns.append(i)
        previous = step
    return {
        "strips": strips,
        "pairs": {label: closest_pair(colors) for label, colors in strips.items()},
        "unique": len(set(original)),
        "lightness": lightness,
        "reversals": len(turns),
        "flat_steps": len(flats),
        "reversal_indices": turns,
        "flat_indices": flats,
    }


def score(report):
    """Worst closest-pair distance across all views including monochrome."""
    return min(pair[2] for pair in report["pairs"].values())


def candidates(settings):
    """Small deterministic neighborhood, preserving modes, direction and N."""
    # More samples than gray levels always tie in the monochrome view.
    if settings["n"] > 256:
        return

    def rotate(change):
        keys = ("h1", "h2") if settings["divergent"] else ("h1",)
        return {key: (settings[key] + change) % 360 for key in keys}

    for sign in (1, -1):
        for amount in (4, 10):
            yield settings | rotate(sign * amount)
        for key in ("l1", "l2", "c1"):
            value = settings[key] + sign * 4
            if not 0 <= value <= 100:
                continue
            trial = settings | {key: value}
            if key != "c1":
                old_span = settings["l2"] - settings["l1"]
                if (trial["l2"] - trial["l1"]) * old_span <= 0:
                    continue
                yield trial | rotate(-sign * 4)
            yield trial
        if not settings["divergent"] and abs(settings["h_orbits"]) >= 0.1:
            # H-mode block boundaries depend on orbit count.
            if settings["c_mode"] != "H":
                turns = round(settings["h_orbits"] + sign * 0.05, 10)
                if abs(turns) <= 8:
                    yield settings | {"h_orbits": turns}


def optimized(settings, build):
    """Return best configuration and before/after scores without editing input."""
    before = best = score(inspect_rows(build(settings)))
    winner = settings
    for trial in candidates(settings):
        result = score(inspect_rows(build(trial)))
        if result > best:
            best, winner = result, trial
    return winner, before, best
