"""Portable Barfbow exports from the same ordered sRGB samples as the preview."""

from io import StringIO
import keyword
import re
from struct import pack

import barfbow


def _ase(colors: list[str], name: str) -> bytes:
    """Adobe Swatch Exchange v1.0, one normal RGB color per sample."""
    data = bytearray(pack(">4sHHI", b"ASEF", 1, 0, len(colors)))
    for index, color in enumerate(colors, 1):
        label = f"{name} {index:03d}\0".encode("utf-16-be")
        block = pack(">H", len(label) // 2) + label
        block += pack(">4s3fH", b"RGB ", *barfbow.hex_to_srgb01(color), 2)
        data.extend(pack(">HI", 1, len(block)))
        data.extend(block)
    return bytes(data)


def encode(kind: str, rows: list[tuple[str, float, float, float]], name: str) -> bytes:
    """Encode generated rows without deduplicating or interpolating samples."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or keyword.iskeyword(name):
        raise ValueError("Expected a Barfbow palette identifier")
    colors = [row[0] for row in rows]
    if kind == "ase":
        return _ase(colors, name)
    if kind == "csv":
        csv_file = StringIO(newline="")
        barfbow.write_csv_rows(csv_file, rows)
        return csv_file.getvalue().encode("utf-8")
    if kind == "svg":
        blocks = "".join(
            f'  <rect x="{i}" width="1" height="1" fill="{color}"/>\n'
            for i, color in enumerate(colors)
        )
        output = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="100" '
            f'viewBox="0 0 {len(colors)} 1" preserveAspectRatio="none" shape-rendering="crispEdges">\n'
            f"  <title>{name}</title>\n{blocks}</svg>\n"
        )
    elif kind == "css":
        declarations = "".join(
            f"  --{name}-{i}: {color};\n" for i, color in enumerate(colors, 1)
        )
        output = ":root {\n" + declarations + "}\n"
    elif kind == "py":
        entries = "".join(f"    {color!r},\n" for color in colors)
        output = f"{name} = [\n{entries}]\n"
    else:
        raise ValueError(f"Unknown export format {kind!r}")
    return output.encode("utf-8")
