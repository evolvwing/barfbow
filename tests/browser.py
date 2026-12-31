"""Run against a local Shiny server or a served ShinyLive export."""

import csv
import io
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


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


def number(find, key, value):
    def enter(node):
        node.fill(str(value))
        node.press("Enter")
    edit(find, "#" + key + "_num", enter)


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
    rows = csv.DictReader(io.StringIO(download(page, find, "csv").decode()))
    assert [r["Hex"] for r in rows] == colors
    assert download(page, find, "r").decode() == app.r_palette_script(state.rows, state.palette_name)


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
        check_palette(page, find, settings)
        assert find("#studio").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        print(width, key, "URL, controls, endpoints, CSV and R", flush=True)
        if key == "sequential":
            assert find("#rows tr").count() == 0
            strip = find("#original .track")
            if phone:
                strip.tap(position={"x": 20, "y": 16})
                assert int(find("#index").input_value()) > 1
            strip.press("End")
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
            find("#scroll").press("ArrowDown")
            expect(find("#index")).to_have_value("1000")
            find("#scroll").press("ArrowUp")
            if phone:
                assert find("#live").bounding_box()["y"] < 10
            find("#advanced summary").click()
            number(find, "h1", 281)
            expect(find("#table")).to_have_attribute("open","")
            expect(find("#rows tr[aria-selected=true] td").first).to_have_text("999")
            expect(find("#discs circle.selected").first).to_have_attribute("data-index","998")
            for mode,count in [("H",1),("k",84)]:
                edit(find, "#c_mode", lambda node: node.select_option(mode))
                expect(find("#block option")).to_have_count(count)
            number(find,"c_interval",100)
            expect(find("#block option")).to_have_count(10)
            number(find, "h_orbits", 2.5)
            edit(find, "#c_mode", lambda node: node.select_option("H"))
            expect(find("#block option")).to_have_count(3)
            expect(find("#delta_c_num")).to_be_enabled()
            expect(find(".wheel-surface")).to_have_count(4, timeout=30000)
            expect(find("#rows tr").first.locator("td").last).not_to_be_empty(timeout=30000)
        if key == "divergent_dark":
            expect(find(".profile-midpoint")).to_be_visible()
            find("#profile svg").press("Home")
            find("#profile svg").press("ArrowRight")
            expect(find("#index")).to_have_value("2")
            expect(find("#profile svg")).to_be_focused()
            find("#advanced summary").click()
            edit(find, "#neutral", lambda node: node.check())
            find("#generate_link").click()
            neutral = app.resolve(urlsplit(find("#fallback").input_value()).query)
            assert neutral["neutral"]
            check_palette(page, find, neutral)
            find("#advanced summary").click()
    choose(find,"default")
    find("#advanced summary").click()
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
    expect(find("#original .marker")).to_have_count(2)
    expect(find("#discs circle.paired-dot").first).to_be_attached()
    find("#stroke").fill("4")
    find("#diameter").fill("9")
    expect(find("#pair .test-line").first).to_have_css("height","4px")
    expect(find("#pair .test-dots i").first).to_have_css("width","9px")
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
    find = open_app(page, url + "?divergent=1&h1=179.5")
    expect(find("#h2_num")).to_have_value("359.5")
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
        for size in (1440, 390):
            test_layout(browser, sys.argv[1], size)
        browser.close()
