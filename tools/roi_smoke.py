"""Run offline ROI editing, source coordinates and interchange tests in Chromium."""
import csv
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

from mosaic import package

ROOT = Path(__file__).resolve().parents[1]


def test_viewer(browser, tmp):
    page = browser.new_page(offline=True, viewport={'width': 1400, 'height': 900})
    page.set_default_timeout(20000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('dialog', lambda d: d.accept())

    def ready():
        page.wait_for_function('()=>!!im&&!dirty&&!waiting')
        assert not errors, errors

    def draw(key, points, cancel=False):
        page.keyboard.press(key)
        r = page.locator('#view').bounding_box()
        for i, (x, y) in enumerate(points):
            page.mouse.move(r['x']+r['width']/2+x, r['y']+r['height']/2+y, steps=4 if i else 1)
            if not i:
                page.mouse.down()
        if cancel:
            page.keyboard.press('Escape')
        page.mouse.up()
        ready()

    def download(button, filename):
        with page.expect_download() as item:
            page.click('#'+button)
        item.value.save_as(tmp/filename)

    def snapshot():
        return page.evaluate("""marks.filter(isArea).map(m=>[shapeName(m),m.name||'',
            m.category,categories.get(m.category),Object.values(areaBounds(m))])""")

    def check(expected):
        actual = snapshot()
        assert len(actual) == len(expected), actual
        for a, b in zip(actual, expected):
            assert a[:4] == b[:4], (a, b)
            assert all(abs(x-y) < 1e-8 for x, y in zip(a[4], b[4])), (a, b)
        assert not errors, errors

    project = json.loads((ROOT/'exhibit.json').read_text(encoding='utf8'))
    project['Rotation'] = -37
    package(project, ROOT, tmp/'start.html')
    page.goto((tmp/'start.html').as_uri())
    ready()
    page.click('#fit')
    assert page.evaluate('viewDegrees===-37 && !marks.length')
    page.click('#roiManager')
    page.click('#newCategory')
    page.fill('#categoryName', 'Test, region')
    page.fill('#newColor', '#1188ff')
    page.click('#createCategory')
    page.click('#close')
    draw('c', [(0, 0), (30, 40)], cancel=True)
    assert not snapshot()
    draw('c', [(-96, -80), (-66, -40)])
    assert page.evaluate('Math.abs((marks[0].u-marks[0].x)*height*scale-100)<0.01')
    page.select_option('#roiCategory', 'Stroma')
    draw('e', [(60, -90), (170, -45)])
    draw('r', [(60, 36), (125, 113)])
    draw('p', [(-150, 90), (-115, 53), (-61, 64), (-50, 124), (-106, 144)])
    draw('a', [(0, 0), (30, 30)])
    assert page.evaluate('marks.length===5 && marks.at(-1).type==="arrow"')
    page.click('#roiManager')
    page.locator('#areaList input').first.fill('Test 1, "A"')
    page.locator('#areaList select').last.select_option('Immune')
    page.fill('#categoryColor', '#00bb88')
    expected = snapshot()
    assert [a[0] for a in expected] == ['Circle', 'Oval', 'Rectangle', 'Polygon'], expected
    assert expected[0][2:4] == ['Test, region', '#1188ff']
    assert expected[1][3] == '#00bb88' and expected[3][2] == 'Immune'
    files = {'roiCSV': 'a.csv', 'roiGeo': 'b.geojson', 'roiQuPath': 'q.geojson'}
    for button, filename in files.items():
        download(button, filename)
    with (tmp/'a.csv').open(encoding='utf8', newline='') as f:
        row = next(csv.DictReader(f))
        assert abs(float(row['x']) - (19120 + expected[0][4][0]*1440*4)) < 1e-6
        assert abs(float(row['y']) - (34808 + expected[0][4][1]*1440*4)) < 1e-6
    features = json.loads((tmp/'q.geojson').read_text())['features']
    assert len(features) == 4 and features[0]['geometry']['isEllipse']
    assert features[0]['properties']['classification']['color'] == [17, 136, 255]
    for filename in files.values():
        # Each format is imported into an independent, empty local view.
        empty=tmp/(filename+'-blank.html')
        empty.write_bytes((tmp/'start.html').read_bytes())
        page.goto(empty.as_uri())
        ready()
        page.click('#roiManager')
        page.set_input_files('#roiFile', tmp/filename)
        page.click('#appendRegions')
        check(expected)
    page.click('#roiManager')
    page.click('#saveRegions')
    page.click('#save')
    page.click('#next')
    page.click('#prev')
    check(expected)
    for kind in ('html', 'zip'):
        page.click('#export')
        page.check('#openHere')
        download(kind, 'saved.'+kind)
        path = tmp/('saved.'+kind)
        if kind == 'zip':
            with ZipFile(path) as archive:
                archive.extractall(tmp/'out')
            path = tmp/'out'/'index.html'
        page.goto(path.as_uri())
        ready()
        check(expected)
    print('Rotated shapes, categories, source pixels, 3 exchanges and HTML/ZIP passed')

    # Exchange with the unrotated, full-resolution coordinate system of XT344.
    page.goto((ROOT/'tutorial'/'XT344.html').as_uri())
    ready()
    assert page.evaluate('angle!==0 && sourceFrame().k===8')
    page.click('#roiManager')
    (tmp/'bad.csv').write_text('roi_id,x,y\n1,0,1\n1,NaN,3\n')
    page.set_input_files('#roiFile', tmp/'bad.csv')
    page.locator('#error').get_by_text('Invalid ROI vertex').wait_for()
    assert not page.is_visible('#appendRegions')
    outer = [[400, 400], [800, 400], [800, 800], [400, 800], [400, 400]]
    hole = [[500, 500], [500, 600], [600, 600], [600, 500], [500, 500]]
    data = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'geometry': {'type': 'MultiPolygon', 'coordinates': [
            [outer, hole], [[[900, 800], [900, 1100], [1200, 1100], [900, 800]]]]},
         'properties': {'objectType': 'annotation', 'classification': {'name': 'Example', 'color': -65536}}},
        {'type': 'Feature', 'geometry': {'type': 'Polygon', 'coordinates': [outer]},
         'properties': {'objectType': 'detection'}},
        {'type': 'Polygon', 'coordinates': [[[20000, 0], [21000, 0], [21000, 500], [20000, 0]]]}
    ]}
    (tmp/'regions.geojson').write_text(json.dumps(data))
    page.set_input_files('#roiFile', tmp/'regions.geojson')
    page.locator('#appendRegions').wait_for()
    assert '2 areas to add to this waypoint · 1 unsupported · 1 outside' in page.inner_text('#roiSummary')
    page.click('#appendRegions')
    assert page.evaluate("categories.get('Example')==='#ff0000' && marks.at(-2).holes.length===1")
    assert page.evaluate('Math.abs(marks.at(-2).points[0][0]*height-50)<1e-6')
    page.click('#roiManager')
    page.check('#allRegions')
    download('roiQuPath', 'all.geojson')
    out = json.loads((tmp/'all.geojson').read_text())['features']
    obj = next(f for f in out if f['properties']['category'] == 'Example')
    assert obj['geometry']['coordinates'] == [outer, hole]
    assert not errors, errors
    print('XT344, QuPath classes, holes, MultiPolygon, skipped objects and invalid CSV passed')


if __name__ == '__main__':
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        test_viewer(browser, Path(folder))
        browser.close()
