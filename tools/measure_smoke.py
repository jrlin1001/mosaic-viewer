"""Offline XT344 measurement, orientation, coordinate and export regression tests."""
import csv
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check(browser, tmp):
    p = browser.new_page(offline=True, viewport=dict(width=1440, height=920))
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e.stack)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.set_default_timeout(20000)
    js = p.evaluate
    click = lambda name: p.click("#" + name)

    def ready():
        p.wait_for_function("()=>!!im&&!dirty&&!waiting&&!missing")
        assert not errors, errors

    def open_story(file):
        p.goto(file.as_uri())
        ready()

    def download(button, name):
        with p.expect_download() as dl:
            click(button)
        path = tmp / name
        dl.value.save_as(path)
        return path

    def pos(dx, dy):
        r = p.locator("#view").bounding_box()
        return r["x"] + r["width"]/2 + dx, r["y"] + r["height"]/2 + dy

    def drag(a, b):
        p.mouse.move(*pos(*a))
        p.mouse.down()
        p.mouse.move(*pos(*b), steps=4)
        p.mouse.up()
        ready()

    def sample():
        return js("""()=>{const a=ctx.getImageData(0,0,W,H).data;
          const out=[];
          for(let y=10;y<H;y+=8)for(let x=10;x<W;x+=8){
           const j=4*((flipV?H-y-1:y)*W+(flipH?W-x-1:x));
           out.push(a[j],a[j+1],a[j+2])
          }
          return out}""")

    open_story(ROOT / "tutorial/XT344.html")
    assert js("steps.length===8&&viewDegrees===-137&&!flipH&&!flipV")
    click("fit")
    ready()
    baseline = sample()
    assert max(baseline) > 100
    for key in ["Shift+h", "Shift+v", "Shift+h", "Shift+v"]:
        p.keyboard.press(key)
        ready()
        after = sample()
        assert sum(abs(a-b) for a,b in zip(baseline, after))/len(after) < 1
    click("rotate")
    click("flipH")
    click("saveAngle")
    click("next")
    assert not js("flipH")
    click("prev")
    assert js("flipH&&!flipV")
    click("mapToggle")
    assert js("mapCorners().every(p=>p.every(Number.isFinite))")
    click("mapClose")
    click("penOptions")
    p.check("#autoNumber")
    p.select_option("#markerShape", "star")
    p.fill("#markerSize", "9")
    p.fill("#pathWidth", "3")
    p.fill("#pathAlpha", "87")
    p.check("#pathDash")
    p.check("#pathHead")
    click("penOK")
    p.select_option("#roiCategory","Immune")
    p.keyboard.press("d")
    for x in [-70, 0]:
        p.mouse.click(*pos(x, 0))
    assert js("tool==='point' && marks.length===2 && marks[1].number===2")
    assert p.inner_text("#countStatus").endswith("Immune · 2")
    p.keyboard.press("Escape")
    click("annotationLayers")
    p.fill("#layerAuthor", "Tester")
    p.fill("#layerName", "B")
    click("createLayer")
    click("layerDone")
    p.select_option("#roiCategory","Tumor")
    click("point")
    p.mouse.click(*pos(60, 0))
    click("line")
    drag((-80, 50), (20, 50))
    assert js("Math.abs(pathDistance(marks[3].points)*scale-100)<1e-5")
    assert js("lengthText(100)==='260 µm'&&lengthText(1000)==='2.6 mm'")
    assert js("""()=>{const ppm=ex.PixelsPerMicron;
        try{ex.PixelsPerMicron=0;return lengthText(12.5)==='12.5 px'}
        finally{ex.PixelsPerMicron=ppm}}""")
    p.keyboard.press("t")
    p.mouse.click(*pos(-60, -60))
    p.mouse.click(*pos(0, -60))
    p.mouse.dblclick(*pos(0, -20))
    ready()
    assert js("marks[4].points.length===3&&Math.abs(pathDistance(marks[4].points)*scale-100)<1e-5")
    click("moveMark")
    drag((20, 50), (40, 50))
    assert js("Math.abs(pathDistance(marks[3].points)*scale-120)<1e-5")
    p.keyboard.press("g")
    drag((-70,0),(-100,0))
    assert js("marks[0].marker==='star' && marks[2].layer==='B' && marks[4].author==='Tester'")
    click("roiManager")
    p.click("#pointCounts summary")
    assert "Immune — 2" in p.inner_text("#pointCounts")
    assert "Tumor — 1" in p.inner_text("#pointCounts")
    p.uncheck("#showLengths")
    assert not js("showLengths")
    p.check("#showLengths")
    p.locator('#areaList button[title^="Edit Point"]').first.click()
    p.fill("#pathName", "Test point")
    p.fill("#pathNote", 'Line one, "two"')
    click("penOK")
    data = js("capture().MosaicPaths")
    assert [m["type"] for m in data] == ["point"]*3 + ["line","polyline"]
    for btn, name in [("roiCSV","points.csv"), ("roiGeo","points.geojson"), ("roiQuPath","qupath.geojson")]:
        f = download(btn,name)
        text = f.read_text()
        if name.endswith(".csv"):
            rows = list(csv.DictReader(text.splitlines()))
            assert len(rows)==8 and rows[0]["note"]==data[0]["note"]
        else:
            features = json.loads(text)["features"]
            assert [ft["geometry"]["type"] for ft in features]==["Point"]*3+["LineString"]*2
            coords = features[0]["geometry"]["coordinates"]
            assert all(abs(x-y)<1e-6 for x,y in zip(coords,js("marks[0].points[0].map(x=>x*height*8)")))
            assert features[3]["properties"]["length_um"]>0
        returned = js("([s,c])=>readAreas(s,c,sourceFrame()).added.map(pathFields)",[text,name.endswith(".csv")])
        for a,b in zip(data,returned,strict=True):
            pa,pb=a["points"],b.pop("points")
            assert all(math.dist(x,y)<1e-9 for x,y in zip(pa,pb,strict=True))
            assert {k:v for k,v in a.items() if k!='points'}==b, (a,b)
    click("close")
    click("edit")
    click("save")
    click("next")
    click("prev")
    assert js("capture().MosaicPaths")==data
    assert js("""()=>{const base=structuredClone(ex),src=savedStory(true,ex.Title,true);
        base.Stories=structuredClone(src.Stories);
        const w=base.Stories[0].Waypoints[0];delete w.MosaicFlipH;delete w.MosaicPaths;
        const a=combineSettings(base,src,['annotations']).Stories[0].Waypoints[0];
        const f=combineSettings(base,src,['rotation']).Stories[0].Waypoints[0];
        return a.MosaicPaths.length===5&&!a.MosaicFlipH&&!f.MosaicPaths&&f.MosaicFlipH}""")
    click("rotate")
    click("flipV")
    p.once("dialog",lambda d:d.accept())
    click("rotateAll")
    click("next")
    assert js("flipH&&flipV")
    click("prev")
    p.keyboard.press("Shift+h")
    click("rotate")
    click("saveAngle")
    assert js("steps[0].MosaicFlipH===false&&ex.MosaicFlipH")
    click("compare")
    ready()
    assert js("comparison&&flipV&&marks.length===5")
    click("closeCompare")
    click("lens")
    ready()
    assert js("lens&&flipV")
    click("lens")
    ready()
    # Export immediately after insertion, before the next profile autosave.
    click("add")
    p.fill("#name","Practice")
    click("save")
    ready()
    assert js("index===1&&steps.length===9&&!!steps[1].MosaicViewId")
    assert js("""()=>{const story=savedStory(true,ex.Title,true);
        const views=story.Stories[0].Waypoints;
        delete views[1].MosaicViewId;
        views[2].MosaicViewId='initial-1';
        const fixed=normalizeViews(story).Stories[0].Waypoints;
        return new Set(fixed.map(w=>w.MosaicViewId)).size===9}""")
    assert download("snap","capture.png").read_bytes().startswith(b"\x89PNG")
    for kind in ["html","zip"]:
        click("export")
        p.check("#openHere")
        path = download(kind,"test."+kind)
        if kind=="zip":
            with ZipFile(path) as archive:
                archive.extractall(tmp/"offline")
            path=tmp/"offline/index.html"
        open_story(path)
        if kind=="html":
            p.wait_for_function("()=>!!personal")
        assert js("capture().MosaicPaths")==data
        assert js("!flipH&&flipV&&viewDegrees===-137")
    p.keyboard.press("Shift+0")
    assert js("!transformed()")
    assert js("""()=>{const added=readAreas(JSON.stringify([
      {type:'MultiPoint',coordinates:[[0,0],[16,16]]},
      {type:'MultiLineString',coordinates:[[[0,0],[0,500]],[[0,0],[500,0]]]}
    ]),false,sourceFrame()).added;return added.map(m=>m.type).join()==='point,point,line,line'}""")
    assert not errors,errors
    print("XT344 offline flips, editable points, counts, lines, profile mixing, coordinate exchange and HTML/ZIP passed")
    p.close()


if __name__=="__main__":
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
        check(browser,Path(temp))
        browser.close()
