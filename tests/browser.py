"""Run against a local Shiny server or a served ShinyLive export."""

import csv
import io
import os
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app

VIEWS = ("#iso", "#topView", "#lateral")


def open_app(page, url):
    page.goto(url)
    frame = page.frame_locator("iframe").first if page.locator("#studio").count() == 0 else page
    expect(frame.locator("#studio[data-ready]")).to_be_visible(timeout=120000)
    return frame.locator


def download(page, find, kind):
    with page.expect_download(timeout=90000) as event:
        find("#download_" + kind).click()
    return event.value.path().read_bytes()


def edit(find, selector, change):
    revision = find("#studio").get_attribute("data-ready")
    change(find(selector))
    expect(find("#studio")).not_to_have_attribute("data-ready", revision, timeout=30000)


def choose(find, key):
    edit(find, "#preset", lambda node: node.select_option(key))
    expect(find("#delta_mode")).to_have_value("add")


def number(find, key, value):
    def enter(node):
        node.fill(str(value))
        node.press("Enter")
    edit(find, "#" + key + "_num", enter)


def check_selection(find, index, pair=()):
    """The palette, table and projected samples must use the same index."""
    expect(find("#index")).to_have_value(str(index + 1))
    for strip in find(".track").all():
        expect(strip).to_have_attribute("aria-valuenow", str(index + 1))
    for selector in VIEWS:
        expect(find(selector)).to_have_attribute("data-index", str(index))
        expect(find(selector)).to_have_attribute("data-pair", ",".join(map(str, pair)))


def check_canvas(page, find, selector):
    view = find(selector)
    expect(view).to_be_visible()
    expect(view).to_have_attribute("data-index", re.compile(r"^\d+$"))
    assert view.evaluate("""c => {
        const r = c.getBoundingClientRect();
        return c.tabIndex >= 0 && r.left >= -1 && r.right <= innerWidth + 1 &&
            r.width > 60 && r.height > 60 && c.width && c.height;
    }"""), (selector, page.viewport_size)
    if page.viewport_size["height"] >= 450:
        expect(view).to_be_in_viewport(ratio=0.999)
        assert view.evaluate("""node => {
            const r = node.getBoundingClientRect();
            return node === document.elementFromPoint(r.left + r.width/2, r.top + r.height/2);
        }"""), (selector, page.viewport_size)
    return view.bounding_box()


def check_projections(page, find):
    """All five aligned strips precede a single row of three live projections."""
    expect(find("#cylinders figure canvas:visible")).to_have_count(3)
    expect(find("#cylinders button:not(#resetView)")).to_have_count(0)
    expect(find("#projections figcaption:visible")).to_have_text(["Isometric", "Top", "Lateral"])
    expect(find("#wheels, #readout")).to_have_count(0)
    expect(find("#table #index")).to_be_hidden()
    expect(find("#files #vector")).to_be_attached()
    expect(find("#advanced")).to_have_js_property("open", True)
    expect(find("#h1_num")).to_be_visible()

    tracks = find(".track")
    expect(tracks).to_have_count(5)
    assert tracks.evaluate_all("nodes => nodes.map(n => n.getAttribute('aria-label'))") == list(app.inspection.VIEWS)
    boxes = [track.bounding_box() for track in tracks.all()]
    assert boxes[0]["height"] > 36, boxes[0]
    for above, below in zip(boxes, boxes[1:]):
        assert all(abs(below[k] - boxes[0][k]) < 1 for k in ("x", "width")), boxes
        assert -1 <= below["y"] - above["y"] - above["height"] <= 6, boxes
        if page.viewport_size["width"] >= 1024 and page.viewport_size["height"] >= 640:
            assert below["height"] > 30, below
    panel = find("#projections").bounding_box()
    assert -1 <= panel["y"] - boxes[-1]["y"] - boxes[-1]["height"] <= 36, (panel, boxes)

    plots = [check_canvas(page, find, selector) for selector in VIEWS]
    for left, right in zip(plots, plots[1:]):
        assert left["x"] + left["width"] <= right["x"] + 1, plots
        assert abs(left["y"] - right["y"]) < 1, plots
    assert len({float(find(view).get_attribute("data-tilt")) for view in VIEWS}) == 3


def check_lateral_axis(view):
    """Measure the actual axis lettering on a rotated frame, including on phones."""
    yaw = view.get_attribute("data-yaw")
    finish = view.evaluate_handle("""canvas => {
        const ctx = canvas.getContext("2d"), paint = ctx.fillText;
        const labels = [];
        let frame;
        ctx.fillText = function (text, x, y, ...args) {
            if (frame !== canvas.dataset.yaw) {
                frame = canvas.dataset.yaw;
                labels.length = 0;
            }
            const m = this.measureText(text);
            labels.push({text, x, y,
                left:x - m.actualBoundingBoxLeft, right:x + m.actualBoundingBoxRight,
                top:y - m.actualBoundingBoxAscent, bottom:y + m.actualBoundingBoxDescent});
            paint.call(this, text, x, y, ...args);
        };
        return () => {
            ctx.fillText = paint;
            return labels;
        };
    }""")
    try:
        view.press("ArrowRight")
        expect(view).not_to_have_attribute("data-yaw", yaw)
    finally:
        labels = finish.evaluate("read => read()")
        finish.dispose()
    box = view.bounding_box()
    assert any("chroma" in a["text"].lower() and "%" in a["text"] for a in labels), labels
    left = next(label for label in labels if label["text"] == "−100")
    ticks = {a["text"]: a["x"] for a in labels if abs(a["y"] - left["y"]) < 1}
    span = ticks["+100"] - ticks["−100"]
    assert span > 0 and abs(ticks["0"] - left["x"] - span/2) < 1, ticks
    if any(a["text"] in ("−50", "+50") for a in labels):
        assert abs(ticks["−50"] - left["x"] - span/4) < 1, ticks
        assert abs(ticks["+50"] - left["x"] - 3*span/4) < 1, ticks
    for i, a in enumerate(labels):
        assert 0 <= a["left"] < a["right"] <= box["width"], (a, box)
        assert 0 <= a["top"] < a["bottom"] <= box["height"], (a, box)
        for b in labels[:i]:
            assert (a["right"] <= b["left"] or b["right"] <= a["left"] or
                    a["bottom"] <= b["top"] or b["bottom"] <= a["top"]), (a, b)


def check_rotation(page, find, n):
    """Exercise pointer capture, painting, linked sample keys and camera reset."""
    before = {s: (find(s).get_attribute("data-yaw"), find(s).get_attribute("data-tilt"))
              for s in VIEWS}
    assert len({float(tilt) for yaw, tilt in before.values()}) == 3
    initial_index = int(find("#index").input_value()) - 1
    iso = find("#iso")
    iso.scroll_into_view_if_needed()
    box = iso.bounding_box()
    x, y = box["x"] + box["width"] * .36, box["y"] + box["height"] * .4
    # Check a changed rendering as well as the reported angles.
    image = iso.evaluate("c => c.toDataURL()")
    page.mouse.move(x, y)
    page.mouse.down()
    try:
        page.mouse.move(x + box["width"] * .28, y + box["height"] * .18, steps=8)
    finally:
        page.mouse.up()
    expect(iso).not_to_have_attribute("data-yaw", before["#iso"][0])
    expect(iso).not_to_have_attribute("data-tilt", before["#iso"][1])
    assert iso.evaluate("c => c.toDataURL()") != image
    check_selection(find, initial_index)
    for selector in VIEWS[1:]:
        view = find(selector)
        expect(view).to_have_attribute("data-yaw", iso.get_attribute("data-yaw"))
        if selector == "#lateral":
            check_lateral_axis(view)
        else:
            yaw = view.get_attribute("data-yaw")
            view.press("ArrowRight")
            expect(view).not_to_have_attribute("data-yaw", yaw)
        expect(view).to_have_attribute("data-tilt", before[selector][1])
    find("#lateral").press("End")
    check_selection(find, n - 1)
    find("#lateral").press("Shift+ArrowLeft")
    check_selection(find, n - 2)
    find("#topView").press("Home")
    check_selection(find, 0)
    find("#resetView").click()
    for selector, (yaw, tilt) in before.items():
        expect(find(selector)).to_have_attribute("data-yaw", yaw)
        expect(find(selector)).to_have_attribute("data-tilt", tilt)


def check_pick(find, settings, phone, selector="#iso"):
    """Click the second colored dot on a two-sample diverging palette."""
    check_selection(find, 0)
    color = app.build(settings).rows[1][0]
    view = find(selector)
    # Locate the swatch by its rendered color, independent of projection scale,
    # canvas backing resolution, label positions and the initial camera angle.
    point = view.evaluate("""(c, rgb) => {
        const {width:w,height:h} = c;
        const pixels = c.getContext("2d").getImageData(0,0,w,h).data;
        let x=0, y=0, n=0;
        for (let i=0; i<pixels.length; i+=4) {
            if (pixels[i+3] !== 255 ||
                ((pixels[i]<<16) | (pixels[i+1]<<8) | pixels[i+2]) !== rgb) continue;
            x += (i/4)%w + .5;
            y += Math.floor((i/4)/w) + .5;
            n++;
        }
        return n && {x:x/n*c.clientWidth/w, y:y/n*c.clientHeight/h};
    }""", int(color[1:], 16))
    assert point, (selector, color, settings)
    if phone:
        view.tap(position=point)
    else:
        view.hover(position=point)
        expect(find("#hoverSample")).to_contain_text(color)
        view.click(position=point)
    check_selection(find, 1)
    expect(find("#copyValue")).to_have_value(color)


def check_first_view(page, find, settings):
    """Check geometry before clicking anything that might scroll the document."""
    state = app.build(settings)
    check_projections(page, find)
    labels = find("#swatchNames button[data-index]")
    for i in (0, len(state.rows) - 1):
        name = app.barfbow.closest_color_name(state.rows[i][0])
        expect(find(f'#swatchNames button[data-index="{i}"]')).to_have_text(name, timeout=30000)
    assert find("#studio").evaluate("""e => window.scrollY === 0 &&
        document.documentElement.scrollWidth <= window.innerWidth + 1 &&
        e.scrollWidth <= e.clientWidth + 1"""), page.viewport_size
    assert not find("#distances").evaluate("node => node.open")
    for label in app.inspection.VIEWS:
        assert find("#pair-" + label).inner_text().strip() == label

    # Rotated labels have overlapping axis-aligned bounding boxes. Distances
    # perpendicular to their baselines measure the actual space between lines.
    visible = labels.evaluate_all("""nodes => nodes.map(node => {
        const r = node.getBoundingClientRect();
        const m = new DOMMatrix(getComputedStyle(node).transform);
        const x = r.left + r.width / 2, y = r.top + r.height / 2;
        return {index: Number(node.dataset.index), name: node.textContent,
                visible: node.contains(document.elementFromPoint(x, y)),
                center: y * m.a - x * m.b, height: node.offsetHeight};
    })""")
    assert len(visible) >= 4, visible
    for label in visible:
        assert label["visible"], label
        color = state.rows[label["index"]][0]
        assert label["name"] == app.barfbow.closest_color_name(color), label
    for a, b in zip(visible, visible[1:]):
        assert a["index"] < b["index"], (a, b)
        assert abs(a["center"] - b["center"]) >= (a["height"] + b["height"]) / 2 - 1, (a, b)
    i = visible[1]["index"]
    labels.nth(1).click()
    check_selection(find, i)
    expect(find("#hex")).to_have_text("Copy " + state.rows[i][0])


def check_slider_precision(page, find):
    """Mouse drags snap to tenths, but other edits keep typed precision."""
    def drag(key, digits):
        slider = find("#" + key)
        slider.scroll_into_view_if_needed()
        box = slider.bounding_box()
        y = box["y"] + box["height"] / 2
        page.mouse.move(box["x"] + box["width"] * 0.17, y)
        page.mouse.down()
        values = set()
        try:
            for fraction in (0.26, 0.39, 0.53, 0.71):
                page.mouse.move(box["x"] + box["width"] * fraction, y)
                value = float(find("#" + key + "_num").input_value())
                assert value == round(value, digits), (key, value)
                values.add(value)
        finally:
            page.mouse.up()
        assert len(values) > 1, (key, values)
        expect(find("#generate_link")).to_be_enabled(timeout=30000)

    drag("h_orbits", 1)
    number(find, "h_orbits", 3.67)
    drag("l_cycles", 1)
    number(find, "l_cycles", 2.34)
    drag("n", 0)
    edit(find, "#c_mode", lambda node: node.select_option("k"))
    drag("c_interval", 0)
    expect(find("#h_orbits_num")).to_have_value("3.67")
    expect(find("#l_cycles_num")).to_have_value("2.34")
    find("#generate_link").click()
    shared = find("#fallback").input_value()
    settings = app.resolve(urlsplit(shared).query)
    assert (settings["h_orbits"], settings["l_cycles"]) == (3.67, 2.34)
    check_palette(page, open_app(page, shared), settings)


def test_laptop(browser, url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    find = open_app(page, url)
    check_first_view(page, find, app.DEFAULTS)
    choose(find, "categorical")
    settings = app.DEFAULTS | app.README_PRESETS["categorical"]
    del settings["label"]
    check_first_view(page, find, settings)
    check_rotation(page, find, settings["n"])
    find("#advanced summary").click()
    expect(find("#h1_num")).to_be_hidden()
    find("#advanced summary").click()
    expect(find("#h1_num")).to_be_visible()
    find("#delta_c_num").scroll_into_view_if_needed()
    for view in VIEWS:
        expect(find(view)).to_be_in_viewport(ratio=0.999)
    if width == 1280:
        check_slider_precision(page, find)
    else:
        check_chroma_progression(page, find, settings)
    page.close()
    print(width, height, "first view, named swatches and camera controls passed", flush=True)


def check_palette(page, find, settings):
    state = app.build(settings)
    expect(find("#slug")).to_have_text(state.palette_name)
    expect(find("#ticks span").first).to_have_text("1")
    expect(find("#ticks span").last).to_have_text(str(settings["n"]))
    for key, value in settings.items():
        if isinstance(value, bool):
            expect(find("#" + key)).to_be_checked(checked=value)
        elif isinstance(value, str):
            expect(find("#" + key)).to_have_value(value)
        else:
            assert float(find("#" + key + "_num").input_value()) == value, key
    colors = [row[0] for row in state.rows]
    strips = app.inspection.inspect_rows(state.rows)["strips"]
    expect(find(".track canvas")).to_have_count(5)
    for track in find(".track canvas").all():
        ends = track.evaluate("""c => [0,c.width-1].map(x=>'#'+Array.from(
          c.getContext('2d').getImageData(x,0,1,1).data.slice(0,3),
          b=>b.toString(16).padStart(2,'0')).join('').toUpperCase())""")
        label = track.locator("..").get_attribute("aria-label")
        expected = strips[label]
        assert ends == [expected[0], expected[-1]], (label, ends)
    rows = list(csv.DictReader(io.StringIO(download(page, find, "csv").decode())))
    assert [r["Hex"] for r in rows] == colors
    assert download(page, find, "r").decode() == app.r_palette_script(state.rows, state.palette_name)
    return rows


def check_chroma_progression(page, find, settings):
    """A saved explicit choice survives a link, while a fresh preset resets it."""
    expect(find("#delta_c_num")).to_be_enabled()
    edit(find, "#delta_mode", lambda node: node.select_option("halve"))
    find("#generate_link").click()
    find = open_app(page, find("#fallback").input_value())
    expect(find("#delta_c_num")).to_be_disabled()
    rows = check_palette(page, find, settings | {"delta_mode": "halve"})
    assert [float(rows[i]["C%"]) for i in (0, 10, 20)] == [80, 40, 20]

    choose(find, "categorical")
    expect(find("#delta_c_num")).to_be_enabled()
    rows = check_palette(page, find, settings)
    assert [float(rows[i]["C%"]) for i in (0, 10, 20)] == [80, 30, 0]


def check_chromatic_center(page, find, neutral):
    """Switch midpoint modes and reopen the edited ramp from a real share link."""
    expect(find("#center_hue")).to_be_hidden()
    expect(find("#mid1")).to_be_hidden()
    expect(find("#mid2")).to_be_hidden()
    find("#save").click()
    edit(find, "#chromatic", lambda node: node.check())
    expect(find("#neutral")).not_to_be_checked()
    for key, default in (("center_hue", 95), ("center_chroma", 55)):
        expect(find("#" + key)).to_be_visible()
        expect(find("#" + key + "_num")).to_have_value(str(default))
        edit(find, "#" + key, lambda node: node.press("ArrowRight"))
        expect(find("#" + key + "_num")).to_have_value(str(default + 0.1))

    # The two buttons are one-shot edits, including across 0° and at a tie.
    for a, b, first, second in ((350, 10, 0, 180), (10, 350, 0, 180),
                                (76.1, 256.1, 166.1, 346.1), (360, 0, 0, 180),
                                (30, 60.5, 45.25, 225.25)):
        number(find, "h1", a)
        number(find, "h2", b)
        edit(find, "#mid1", lambda node: node.click())
        expect(find("#center_hue_num")).to_have_value(str(first))
        edit(find, "#mid2", lambda node: node.press("Enter"))
        expect(find("#center_hue_num")).to_have_value(str(second))
    edit(find, "#undo", lambda node: node.click())
    expect(find("#center_hue_num")).to_have_value("45.25")
    edit(find, "#redo", lambda node: node.click())
    expect(find("#center_hue_num")).to_have_value("225.25")
    expect(find("#center_chroma_num")).to_have_value("55.1")
    number(find, "h1", neutral["h1"])
    number(find, "h2", neutral["h2"])

    # Use a lightness where the requested hue and chroma are readily visible.
    light, hue, chroma = 63.5, 311.25, 37.75
    number(find, "l2", light)
    number(find, "center_hue", hue)
    number(find, "center_chroma", chroma)
    expected = neutral | dict(neutral=False, chromatic=True, l2=light,
                              center_hue=hue, center_chroma=chroma)
    slug = app.build(expected).palette_name
    edit(find, "#neutral", lambda node: node.check())
    expect(find("#chromatic")).not_to_be_checked()
    expect(find("#center_chroma_num")).to_be_hidden()
    edit(find, "#undo", lambda node: node.click())
    expect(find("#slug")).to_have_text(slug)
    edit(find, "#redo", lambda node: node.click())
    expect(find("#neutral")).to_be_checked()
    edit(find, "#chromatic", lambda node: node.check())
    expect(find("#slug")).to_have_text(slug)
    find("#save").click()
    # Emulate a pre-feature favorite alongside a new one, in this test context only.
    find("#studio").evaluate("""() => {
        const key = "barfbow.favorites.v1", saved = JSON.parse(localStorage.getItem(key));
        const old = saved.find(item => item.settings.neutral).settings;
        for (const field of ["chromatic", "center_hue", "center_chroma"]) delete old[field];
        localStorage.setItem(key, JSON.stringify(saved));
    }""")
    find("#generate_link").click()
    shared = find("#fallback").input_value()
    assert app.resolve(urlsplit(shared).query) == expected
    find = open_app(page, shared)
    expect(find("#center_hue_num")).to_be_visible()
    rows = check_palette(page, find, expected)
    middle = expected["n"] // 2
    color = app.barfbow.oklch_to_srgb_hex(light, chroma, hue)
    find("#centerHex").click()
    expect(find("#copyValue")).to_have_value(color)
    check_selection(find, middle)
    assert rows[middle]["Hex"] == color
    assert [float(rows[middle][k]) for k in ("L%", "h°", "C%")] == [light, hue, chroma]
    find("#table summary").click()
    find("#index").fill(str(middle + 1))
    find("#index").press("Tab")
    check_selection(find, middle)
    expect(find("#hex")).to_have_text("Copy " + color)
    expect(find("#rows tr[aria-selected=true]")).to_contain_text(color)
    find("#favorites summary").click()
    for settings in (neutral, expected):
        name = app.build(settings).palette_name
        find("#saved").select_option(label=name)
        edit(find, "#load", lambda node: node.click())
        expect(find("#slug")).to_have_text(name)
        expect(find("#chromatic")).to_be_checked(checked=settings["chromatic"])
    return find


def test_layout(browser, url, width):
    phone = width < 800
    page = browser.new_page(viewport={"width": width, "height": 844}, has_touch=phone)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Deliberately deny clipboard access to exercise selectable fallbacks.
    page.add_init_script("Object.defineProperty(navigator,'clipboard',{value:undefined})")
    page.add_init_script("""try { if (localStorage.getItem("barfbow.favorites.v1")===null)
        localStorage.setItem("barfbow.favorites.v1","null"); } catch {}""")
    find = open_app(page, url)
    for key, preset in app.README_PRESETS.items():
        if key != "default":
            choose(find, key)
        settings = app.DEFAULTS | preset
        del settings["label"]
        check_palette(page, find, settings)
        find("#generate_link").click()
        expect(find("#fallback")).to_be_visible()
        shared = find("#fallback").input_value()
        assert urlsplit(shared).path == urlsplit(url).path
        assert app.resolve(urlsplit(shared).query) == settings
        find = open_app(page, shared)
        check_first_view(page, find, settings)
        if phone and key == "default":
            check_rotation(page, find, settings["n"])
        if not settings["divergent"]:
            expect(find("#chromatic")).to_be_disabled()
            expect(find("#center_hue_num")).to_be_hidden()
        check_palette(page, find, settings)
        assert find("#studio").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        print(width, key, "URL, controls, endpoints, CSV and R", flush=True)
        if key == "sequential":
            assert find("#rows tr").count() == 0
            strip = find("#original .track")
            if phone:
                strip.tap(position={"x": 20, "y": 16})
                assert int(find("#index").input_value()) > 1
                check_selection(find, int(find("#index").input_value()) - 1)
            strip.press("End")
            check_selection(find, 999)
            expect(find("#hex")).to_have_text("Copy #E9CF05")
            expect(find("#profile svg")).to_be_visible()
            expect(find("#profile svg")).to_have_attribute("aria-valuenow","1000")
            strip.press("Enter")
            expect(find("#copyValue")).to_have_value("#E9CF05")
            expect(strip).to_be_focused()
            strip.press("ArrowLeft")
            expect(find("#index")).to_have_value("999")
            find("#table summary").click()
            expect(find("#rows tr")).to_have_count(1000)
            expect(find("#table #index")).to_be_visible()
            expect(find("#coordinates")).to_contain_text("fitted")
            find("#index").fill("301")
            find("#index").press("Tab")
            check_selection(find, 300)
            expect(find("#rows tr[aria-selected=true] td").first).to_have_text("301")
            find("#index").fill("999")
            find("#index").press("Tab")
            find("#scroll").press("ArrowDown")
            expect(find("#index")).to_have_value("1000")
            find("#scroll").press("ArrowUp")
            if phone:
                assert find("#live").bounding_box()["y"] < 10
            check_selection(find, 998)
            number(find, "h1", 281)
            expect(find("#table")).to_have_attribute("open","")
            expect(find("#rows tr[aria-selected=true] td").first).to_have_text("999")
            check_selection(find, 998)
            for mode,count in [("H",1),("k",84)]:
                edit(find, "#c_mode", lambda node: node.select_option(mode))
                expect(find("#rules")).to_have_text(re.compile(rf"^{count} chroma block"))
            number(find,"c_interval",100)
            expect(find("#rules")).to_have_text(re.compile(r"^10 chroma blocks"))
            number(find, "h_orbits", 2.5)
            edit(find, "#c_mode", lambda node: node.select_option("H"))
            expect(find("#rules")).to_have_text(re.compile(r"^3 chroma blocks"))
            expect(find("#delta_c_num")).to_be_enabled()
            check_selection(find, 998)
            expect(find("#rows tr").first.locator("td").last).not_to_be_empty(timeout=30000)
        if key == "divergent_dark":
            expect(find(".profile-midpoint")).to_be_visible()
            find("#profile svg").press("Home")
            find("#profile svg").press("ArrowRight")
            expect(find("#index")).to_have_value("2")
            expect(find("#profile svg")).to_be_focused()
            edit(find, "#neutral", lambda node: node.check())
            find("#generate_link").click()
            neutral = app.resolve(urlsplit(find("#fallback").input_value()).query)
            assert neutral["neutral"]
            check_palette(page, find, neutral)
            find = check_chromatic_center(page, find, neutral)
    choose(find,"default")
    edit(find,"#divergent",lambda node: node.check())
    number(find,"delta_c",-60)
    expect(find("#slug")).to_have_text("sana_calda")
    find("#generate_link").click()
    shared = find("#fallback").input_value()
    assert parse_qs(urlsplit(shared).query)["delta_c"] == ["-60"]
    find = open_app(page, shared)
    check_palette(page,find,app.resolve(urlsplit(shared).query))
    find("#original .track").press("End")
    expect(find("#hex")).to_have_text("Copy #1F2A56")
    choose(find,"categorical")
    original = find("#slug").inner_text()
    find("#vector").click()
    assert find("#copyValue").input_value().startswith('c("#')
    find("#save").click()
    find("#pair-Protanopia").click()
    expect(find("#distances")).to_have_attribute("open","")
    expect(find("#pairLabel")).to_contain_text("Protanopia")
    expect(find("#original .marker")).to_have_count(2)
    categorical = app.DEFAULTS | app.README_PRESETS["categorical"]
    del categorical["label"]
    pair = app.inspection.inspect_rows(app.build(categorical).rows)["pairs"]["Protanopia"][:2]
    check_selection(find, pair[0], pair)
    find("#stroke").fill("4")
    find("#diameter").fill("9")
    expect(find("#pair .test-line").first).to_have_css("height","4px")
    expect(find("#pair .test-dots i").first).to_have_css("width","9px")
    find("#distances summary").click()
    expect(find("#original .marker")).to_have_count(1)
    check_selection(find, pair[0])
    edit(find,"#optimize",lambda node: node.click())
    expect(find("#result")).to_contain_text("Applied")
    expect(find("#difference canvas")).to_have_count(2)
    expect(find("#compare canvas")).to_have_count(2)
    edit(find,"#undo",lambda node: node.click())
    expect(find("#slug")).to_have_text(original)
    edit(find,"#redo",lambda node: node.click())
    expect(find("#slug")).not_to_have_text(original)
    edit(find,"#load",lambda node: node.click())
    expect(find("#slug")).to_have_text(original)
    find("#plots summary").click()
    expect(find("#examples canvas")).to_have_count(4)
    for fmt, prefix in [("ase", b"ASEF"), ("svg", b"<svg"), ("py", original.encode()), ("css", b":root")]:
        assert download(page, find, fmt).startswith(prefix)
    if not phone:
        assert download(page, find, "png").startswith(b"\x89PNG")
    query = "?divergent=1&h1=179.5&n=2"
    find = open_app(page, url + query)
    expect(find("#h2_num")).to_have_value("359.5")
    expect(find("#chromatic")).to_be_disabled()
    expect(find("#neutral")).to_be_disabled()
    expect(find("#mid1")).to_be_hidden()
    expect(find("#mid2")).to_be_hidden()
    if phone:
        # Exercise both short-screen layouts and narrow touch targets without
        # cold-starting the ShinyLive runtime for each viewport.
        for w, h in ((1024, 500), (801, 450), (790, 640), (740, 360), (320, 640)):
            page.set_viewport_size({"width": w, "height": h})
            check_projections(page, find)
    for selector in VIEWS:
        find(selector).press("Home")
        check_pick(find, app.resolve(query), phone, selector)
    find("#generate_link").click()
    assert "h2=359.5" in find("#fallback").input_value()
    find("#favorites summary").click()
    expect(find("#saved option").first).to_have_text(original)
    assert not errors, errors
    print(width, "interaction and exports passed", flush=True)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        for width, height in ((1280, 720), (1024, 768)):
            test_laptop(browser, sys.argv[1], width, height)
        for size in (1440, 390):
            test_layout(browser, sys.argv[1], size)
        browser.close()
