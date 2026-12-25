"""Verify lens registration, interaction and persistence without network access."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
from mosaic import package

ROOT = Path(__file__).resolve().parents[1]


def check(p, tmp):
    data = json.loads((ROOT / 'exhibit.json').read_text())
    first = data['Stories'][0]['Waypoints'][0]
    first['Lensing'] = dict(Group='H&E', Rad=150)
    data['Rotation'] = -37
    viewer = tmp / 'viewer.html'
    package(data, ROOT, viewer)
    errors = []
    p.on('pageerror', lambda error: errors.append(str(error)))
    p.on('request', lambda r: errors.append(r.url) if r.url.startswith('http') else None)

    def ready():
        p.wait_for_function('()=>!!im && !dirty && !waiting && !missing')
        assert not errors, errors

    def sample():
        ready()
        return p.evaluate("""()=>{
            const x=canvas.width/2,y=canvas.height/2;
            const patch=dx=>Array.from(ctx.getImageData(x+dx-8,y-8,16,16).data);
            return [patch(0),patch(210)]
        }""")

    def drag(x, y, dx, dy):
        r = p.locator('#view').bounding_box()
        x += r['x'] + r['width']/2
        y += r['y'] + r['height']/2
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x+dx, y+dy, steps=4)
        p.mouse.up()
        ready()

    p.goto(viewer.as_uri()+'#s=1#w=0#g=0#r=133')
    ready()
    assert p.evaluate("lens.Group==='H&E' && lens.Rad===133 && steps[0].Lensing.Rad===150")
    p.click('#marks')
    p.click('#in')
    inside, outside = sample()
    p.keyboard.press('l')
    normal, background = sample()
    assert normal != inside and outside == background
    p.select_option('#groups', label='H&E')
    histology, _ = sample()
    # A full-opacity lens should match the same group at the same field.
    assert max(abs(a-b) for a, b in zip(inside, histology)) <= 2
    p.click('#restore')
    ready()
    assert p.evaluate('lens.Rad===150')
    before = p.evaluate('[cx,cy,scale]')
    drag(0, 0, 54, -30)
    assert p.evaluate('[cx,cy,scale]') == before
    assert p.evaluate('Math.abs(lensCircle().x-W/2-54)<1')
    drag(204, -30, 25, 0)
    assert p.evaluate('Math.abs(lens.Rad-175)<=1')
    p.click('#centerLens')
    p.select_option('#lensGroup', label='Lymphocytes')
    p.press('#lensOpacity', 'ArrowLeft')
    assert p.evaluate("lens.Group==='Lymphocytes' && lens.MosaicOpacity===0.99")
    p.click('#polygon')
    r = p.locator('#view').bounding_box()
    x, y = r['x']+r['width']/2, r['y']+r['height']/2
    p.mouse.move(x, y)
    p.mouse.down()
    p.mouse.move(x+40, y)
    p.mouse.move(x+40, y+40)
    p.mouse.up()
    assert p.evaluate("marks.at(-1).type==='polygon'")
    drag(0, 0, 42, 60)
    saved = p.evaluate('lens')
    p.click('#edit')
    p.click('#save')
    p.click('#next')
    ready()
    assert p.evaluate('lens===null')
    p.click('#prev')
    ready()
    assert p.evaluate('lens') == saved
    for kind in ('html', 'zip'):
        p.click('#export')
        with p.expect_download() as result:
            p.click('#'+kind)
        dest = tmp / ('roundtrip.'+kind)
        result.value.save_as(dest)
        if kind == 'zip':
            with ZipFile(dest) as archive:
                ex = json.loads(archive.read('exhibit.json'))
                assert ex['Stories'][0]['Waypoints'][0]['Lensing'] == saved
                archive.extractall(tmp / 'unpacked')
            dest = tmp / 'unpacked/index.html'
        p.goto(dest.as_uri())
        ready()
        assert p.evaluate('lens') == saved
    p.click('#lens')
    p.click('#edit')
    p.click('#save')
    p.click('#restore')
    ready()
    assert p.evaluate('!steps[0].Lensing && !lens')
    print('Lens pixel alignment, deep link, dragging, resize, ROI, HTML and ZIP passed')


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        page = browser.new_page(offline=True, viewport=dict(width=1360, height=880))
        check(page, Path(tmp))
        browser.close()
