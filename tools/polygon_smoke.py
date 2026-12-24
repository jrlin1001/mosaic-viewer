"""Exercise freehand ROI annotation in an offline, rotated Mosaic story."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def run(tmp, pw):
    browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
    p = browser.new_page(offline=True, viewport={'width': 1280, 'height': 840})
    errors = []
    p.on('pageerror', lambda error: errors.append(str(error)))
    p.on('dialog', lambda dialog: dialog.accept())
    p.set_default_timeout(12000)

    def ready():
        p.wait_for_function('()=>!!im&&!dirty&&!waiting')
        assert not errors, errors

    def drag(points, cancel=False):
        r = p.locator('#view').bounding_box()
        for i, (x, y) in enumerate(points):
            p.mouse.move(r['x']+r['width']/2+x, r['y']+r['height']/2+y, steps=3 if i else 1)
            if not i:
                p.mouse.down()
        if cancel:
            p.keyboard.press('Escape')
        p.mouse.up()
        ready()

    def rings():
        return p.evaluate('capture().MosaicPolygons')

    p.goto((ROOT/'tutorial'/'XT344.html').as_uri())
    ready()
    assert p.evaluate('angle !== 0')
    p.click('#fit')
    p.click('#in')
    ready()
    loop = [(-36, -24), (32, -24), (40, 28), (-10, 17), (-36, 30), (-36, -24)]
    for stroke in ([loop[0]], loop[:2], loop):
        p.keyboard.press('p')
        drag(stroke, cancel=stroke == loop)
        assert not rings() and p.evaluate('tool==="pan" && !draft')
    p.click('#polygon')
    drag(loop)
    saved = rings()
    assert len(saved) == 1 and len(saved[0]) >= 5
    assert p.evaluate('tool==="pan" && !steps[index].MosaicPolygons')
    # The outline should cross the original screen point despite the rotation.
    def yellow_at_top(factor):
        return p.evaluate("""k=>{
          const pixels=ctx.getImageData(W/2-3,H/2-24*k-2,6,5).data;
          for(let i=0;i<pixels.length;i+=4)
            if(pixels[i]>230&&pixels[i+1]>195&&pixels[i+2]<135)return true;
          return false
        }""", factor)
    assert yellow_at_top(1)
    p.click('#marks')
    ready()
    assert not yellow_at_top(1) and rings() == saved
    p.click('#marks')
    p.click('#in')
    ready()
    assert yellow_at_top(1.4)
    p.click('#polygon')
    drag([(0, 0), (24, 20), (0, 36)])
    assert len(rings()) == 2
    p.click('#undo')
    assert rings() == saved
    p.click('#box')
    drag([(-60, -60), (60, 60)])
    p.click('#add')
    p.fill('#name', 'Traced ROI')
    p.click('#save')
    p.click('#next')
    p.click('#prev')
    assert rings() == saved and p.evaluate('marks.at(-1).type==="box"')
    p.click('#undo')
    assert rings() == saved
    p.click('#edit')
    p.click('#save')
    assert p.evaluate('steps[index].MosaicPolygons') == saved
    for kind in ('html', 'zip'):
        p.click('#export')
        p.check('#openHere')
        with p.expect_download() as dl:
            p.click('#'+kind)
        dest = tmp/('roi.'+kind)
        dl.value.save_as(dest)
        if kind == 'zip':
            with ZipFile(dest) as archive:
                data = json.loads(archive.read('exhibit.json'))
                assert data['Stories'][0]['Waypoints'][data['MosaicStart']]['MosaicPolygons'] == saved
                archive.extractall(tmp/'extracted')
            dest = tmp/'extracted'/'index.html'
        p.goto(dest.as_uri())
        ready()
        assert rings() == saved, kind
        # Extracted file URLs restrict canvas readback. Check ZIP pixels after import.
        if kind == 'html':
            assert yellow_at_top(1.4)
    p.click('#undo')
    p.click('#edit')
    p.click('#save')
    p.click('#restore')
    assert not rings()
    p.set_input_files('#archive', tmp/'roi.zip')
    p.click('#importNow')
    ready()
    assert rings() == saved and yellow_at_top(1.4)
    with p.expect_download() as snapshot:
        p.click('#snap')
    assert snapshot.value.suggested_filename.endswith('.png')
    p.set_viewport_size({'width': 360, 'height': 780})
    ready()
    assert p.evaluate("document.getElementById('tools').getBoundingClientRect().right < document.getElementById('utils').getBoundingClientRect().left")
    assert not errors, errors
    print('Freehand drawing, rotation, zoom, cancellation, undo, waypoints, HTML and ZIP passed')
    browser.close()


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        run(Path(tmp), pw)
