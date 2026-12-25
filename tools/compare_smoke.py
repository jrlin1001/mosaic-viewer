"""Check paired viewing, annotation geometry and format persistence without a server."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
from mosaic import package

ROOT = Path(__file__).resolve().parents[1]


def check(browser, tmp):
    project = json.loads((ROOT/'exhibit.json').read_text(encoding='utf8'))
    demo = tmp/'demo.html'
    package(project, ROOT, demo)
    p = browser.new_page(offline=True, viewport=dict(width=1400, height=905))
    p.set_default_timeout(18000)
    errors = []
    p.on('pageerror', lambda exc: errors.append(str(exc)))
    p.on('request', lambda req: errors.append(req.url) if req.url.startswith('http') else None)
    p.on('dialog', lambda d: d.accept())

    def ready():
        p.wait_for_function('()=>!!im&&!waiting&&!dirty&&!missing&&canvas.clientHeight===H')
        assert not errors, errors

    def position(right=False, x=0, y=0):
        r = p.locator('#view').bounding_box()
        return r['x']+r['width']*(.75 if right else .25)+x, r['y']+r['height']/2+y

    def drag(right, dx, dy):
        x, y = position(right)
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x+dx, y+dy, steps=4)
        p.mouse.up()
        ready()

    def patches():
        ready()
        return p.evaluate("""()=>{
          const sample=x=>Array.from(ctx.getImageData(x-22,canvas.height/2-22,44,44).data);
          return [sample(canvas.width/4),sample(canvas.width*3/4)]
        }""")

    p.goto(demo.as_uri())
    ready()
    p.keyboard.press('b')
    ready()
    assert p.evaluate("comparison.Group==='H&E'&&!lens&&groups[group].name==='Tissue overview'")
    assert p.evaluate("Math.abs(scale*width-W/2)<1")
    for _ in range(3):
        p.click('#in')
    left, right = patches()
    assert left != right
    p.click('#swapGroups')
    # Browser interpolation can round a subpixel sample by one intensity unit.
    def check_patches(a, b):
        for actual, expected in zip(patches(), [a, b]):
            assert max(abs(x-y) for x, y in zip(actual, expected)) <= 1

    check_patches(right, left)
    p.click('#swapGroups')
    p.mouse.move(*position(True, 40, -20))
    assert p.is_visible('#matchPoint')
    assert p.evaluate("Math.abs(parseFloat($('matchPoint').style.left)-W/4-40)<1")
    p.click('#rotate')
    p.fill('#rotationInput', '-37')
    p.click('#closeRotation')
    ready()
    before = p.evaluate('[cx,cy,scale]')
    drag(True, 40, 32)
    assert p.evaluate('[cx,cy,scale]') != before
    drag(False, -40, -32)
    assert all(abs(a-b)<1e-6 for a, b in zip(before, p.evaluate('[cx,cy,scale]')))
    # Zoom at an off-center point on the right. Both panes keep that pixel fixed.
    anchor = 'point({offsetX:W*3/4+55,offsetY:H/2+37})'
    xy = p.evaluate(anchor)
    p.mouse.move(*position(True, 55, 37))
    p.mouse.wheel(0, -130)
    p.wait_for_function('old=>scale>old', arg=before[2])
    ready()
    assert all(abs(a-b)<1e-5 for a, b in zip(xy, p.evaluate(anchor)))
    p.click('#circle')
    drag(True, 35, 0)
    assert p.evaluate("""marks.length===1 && marks[0].type==='ellipse' &&
      Math.abs((marks[0].x+marks[0].u)*height/2-cx)<.001 &&
      Math.abs((marks[0].y+marks[0].v)*height/2-cy)<.001""")
    # Both views must show a yellow outline at the same image location.
    assert p.evaluate("""[.25,.75].every(f=>{
      const data=ctx.getImageData(canvas.width*f+32,canvas.height/2-2,6,5).data;
      for(let i=0;i<data.length;i+=4)
        if(data[i]>230&&data[i+1]>190&&data[i+2]<145)return true;
      return false;
    })""")
    p.click('#marks')
    left, right = patches()
    # Reuse a known channel mix on both sides for exact registered-pixel checks.
    p.evaluate('window.saveMixB=comparison.MosaicLayers;comparison.MosaicLayers=clone(layers);redraw()')
    check_patches(left, left)
    p.evaluate('comparison.MosaicLayers=saveMixB;redraw()')
    p.click('#marks')
    p.click('#adjustB')
    p.locator('#layers input[type=range]').first.press('ArrowLeft')
    assert p.evaluate('comparison.MosaicLayers.at(-1).gain===99 && layers[0].gain===100')
    p.click('#adjustA')
    p.locator('#layers input[type=range]').first.press('ArrowRight')
    assert p.evaluate('layers[0].gain===101 && comparison.MosaicLayers.at(-1).gain===99')
    p.select_option('#compareGroup', label='Lymphocytes')
    assert p.evaluate("comparison.Group==='Lymphocytes' && layers[0].gain===101")
    p.select_option('#compareGroup', label='H&E')
    p.locator('#layers input[type=range]').first.press('ArrowLeft')
    ready()
    with p.expect_download() as dl:
        p.click('#snap')
    png = tmp/'pair.png'
    dl.value.save_as(png)
    data = png.read_bytes()
    assert data[:4] == b'\x89PNG' and int.from_bytes(data[16:20], 'big') == p.evaluate('canvas.width')
    assert int.from_bytes(data[20:24], 'big') > p.evaluate('canvas.height')
    print('IF/H&E, swapping, cursor, zoom, rotated pixel registration, independent mixes, ROI and PNG passed')

    p.click('#edit')
    p.click('#save')
    saved = p.evaluate('capture()')
    p.click('#next')
    ready()
    assert p.evaluate('!comparison')
    p.click('#prev')
    ready()
    assert p.evaluate('comparison') == saved['MosaicComparison']
    p.click('#lens')
    ready()
    assert p.evaluate("!comparison && lens.Group==='H&E'")
    p.click('#restore')
    ready()
    assert p.evaluate('!lens && !!comparison')
    for kind in ['html', 'zip']:
        p.click('#export')
        p.check('#openHere')
        with p.expect_download() as dl:
            p.click('#'+kind)
        dest = tmp/('pair.'+kind)
        dl.value.save_as(dest)
        if kind == 'zip':
            with ZipFile(dest) as archive:
                archive.extractall(tmp/'out')
            dest = tmp/'out'/'index.html'
        p.goto(dest.as_uri())
        ready()
        actual = p.evaluate('capture()')
        for key in ['Group','MosaicLayers','MosaicComparison','Pan','MosaicEllipses','MosaicRotation']:
            assert actual[key] == saved[key], key
        assert abs(actual['Zoom']-saved['Zoom']) < 1e-8
    p.set_viewport_size(dict(width=365,height=760))
    p.wait_for_function('()=>W===365')
    ready()
    assert p.evaluate("canvas.width%2===0 && $('pairControls').scrollWidth<=365")
    p.click('#closeCompare')
    ready()
    assert p.evaluate("!comparison && !$('groups').hidden")
    print('Waypoint changes, lens switch, HTML/ZIP reopening and mobile comparison passed')

    p.goto((ROOT/'tutorial/XT344.html').as_uri())
    ready()
    p.click('#compare')
    ready()
    assert p.evaluate("comparison && comparison.Group!==groups[group].name && angle!==0")
    p.click('#in')
    ready()
    drag(True, 20, -12)
    assert not errors, errors
    print('XT344 rotated comparison passed')


if __name__ == '__main__':
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        check(browser, Path(folder))
        browser.close()
