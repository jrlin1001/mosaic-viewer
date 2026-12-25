"""Exercise live rotation, annotation alignment and portable XT344 exports."""
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def check(browser, tmp):
    p = browser.new_page(offline=True, viewport=dict(width=1380, height=900))
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.set_default_timeout(20000)

    def ready(degrees):
        p.wait_for_function("()=>!!im && !dirty && !waiting && !missing")
        assert not errors, errors
        assert math.isclose(p.evaluate("angle"), math.radians(degrees), abs_tol=1e-9)

    def direction():
        return p.evaluate("()=>{const a=marks[0];return Math.atan2(a.v-a.y,a.u-a.x)}")

    def export(kind):
        dest = tmp / ("rotation." + kind)
        p.click("#export")
        p.check("#openHere")
        with p.expect_download() as dl:
            p.click("#" + kind)
        dl.value.save_as(dest)
        if p.locator("#dlg").is_visible():
            p.click("#close")
        return dest

    p.goto((ROOT / "tutorial/XT344.html").as_uri())
    ready(-137)
    p.click("#fit")
    p.click("#rotate")
    p.click("#zeroAngle")
    ready(0)
    p.click("#turnRight")
    ready(90)
    assert p.evaluate("fitMode && scale===home()")
    p.press("#rotationSlider", "ArrowRight")
    ready(90.1)
    p.fill("#rotationInput", "270")
    p.click("#saveAngle")
    ready(-90)
    p.click("#next")
    ready(-137)
    p.click("#prev")
    ready(-90)
    p.click("#next")
    p.click("#next")
    ready(-137)
    assert p.evaluate("marks.length===3 && !fitMode")
    before = p.evaluate("[cx,cy,scale]")
    original = direction()
    p.click("#rotate")
    p.fill("#rotationInput", "23.5")
    p.click("#saveAngle")
    p.click("#restore")
    ready(23.5)
    assert p.evaluate("[cx,cy,scale]") == before
    assert math.isclose(direction(), original, abs_tol=1e-8)

    # Create an ROI in a rotated field. Its coordinates stay in image space.
    p.click("#polygon")
    r = p.locator("#view").bounding_box()
    x, y = r["x"]+r["width"]/2, r["y"]+r["height"]/2
    p.mouse.move(x-30, y-25)
    p.mouse.down()
    for dx, dy in [(30, -25), (30, 25), (-30, 25)]:
        p.mouse.move(x+dx, y+dy, steps=4)
    p.mouse.up()
    rings = p.evaluate("capture().MosaicPolygons")
    assert len(rings) == 1
    p.keyboard.press("]")
    ready(113.5)
    assert p.evaluate("capture().MosaicPolygons") == rings
    # Top edge of the original ROI is now the right edge.
    assert p.evaluate("""()=>{
        const data=ctx.getImageData(W/2+23,H/2-2,5,5).data;
        for(let i=0;i<data.length;i+=4)
            if(data[i]>230 && data[i+1]>195 && data[i+2]<135)return true;
        return false;
    }""")
    p.click("#add")
    p.fill("#name", "Turned ROI")
    p.click("#save")
    ready(113.5)
    assert p.evaluate("steps[2].MosaicRotation===23.5 && steps[3].MosaicRotation===113.5")
    for kind in ("json", "html", "zip"):
        dest = export(kind)
        if kind == "json":
            d = json.loads(dest.read_text())
            assert d["Rotation"] == -137
            assert d["Stories"][0]["Waypoints"][3]["MosaicRotation"] == 113.5
            continue
        if kind == "zip":
            with ZipFile(dest) as archive:
                archive.extractall(tmp / "unzipped")
            dest = tmp / "unzipped/index.html"
        p.goto(dest.as_uri())
        ready(113.5)
        assert p.evaluate("capture().MosaicPolygons") == rings
        p.click("#prev")
        ready(23.5)
        assert math.isclose(direction(), original, abs_tol=1e-8)
        p.click("#next")
        ready(113.5)

    p.click("#rotate")
    p.click("#zeroAngle")
    p.once("dialog", lambda d: d.dismiss())
    p.click("#rotateAll")
    assert p.evaluate("ex.Rotation===-137 && steps[3].MosaicRotation===113.5")
    p.once("dialog", lambda d: d.accept())
    p.click("#rotateAll")
    assert p.evaluate("ex.Rotation===0 && steps.every(w=>w.MosaicRotation===undefined)")
    assert p.evaluate("capture().MosaicPolygons") == rings
    p.click("#prev")
    ready(0)
    assert math.isclose(direction(), original, abs_tol=1e-8)
    p.set_viewport_size(dict(width=360, height=740))
    p.click("#rotate")
    assert p.locator("#rotationPanel").bounding_box()["y"] >= p.locator("#view").bounding_box()["y"] + p.locator("#view").bounding_box()["height"] - 1
    p.click("#turnLeft")
    ready(-90)
    p.click("#closeRotation")
    p.click("#restore")
    ready(0)
    print("XT344 rotation, fit, pan, arrows, ROI, JSON, HTML, ZIP and mobile controls passed")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        check(browser, Path(tmp))
        browser.close()
