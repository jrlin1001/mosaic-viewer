"""Real embedded stories, no network or image decoding in the API itself."""
import hashlib
from math import isclose
import os
from pathlib import Path
import sys
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'python'))
from mosaicviewer import Viewer
from mosaicviewer.storage import Story


def digest(path):
    s = Story(path)
    data = path.read_bytes()
    prefix = data[:s.start]
    tail = data[s.start+s.info['room']:]
    return len(data), hashlib.sha256(prefix + tail).hexdigest()


def check(path, folder, browser):
    dest = folder / path.name
    size = digest(path)
    with Viewer.open(path) as v:
        m = v.metadata()
        print(path.name, m['width'], m['height'], len(v.channels()), m['tiles'], flush=True)
        assert m['width'] in (1901, 2511, 628)
        groups = len(v.groups())
        v.create_group('API test', {'CD45':'#00aa00', 'SMA':'ff0000'})
        v.set_group('API test')
        v.set_channel('CD45', gain=125, on=True, color='#abcdef')
        v.add_waypoint('API view')
        v.add_roi('point', [[800,920]], units='source', layer='Test')
        v.add_circle(300,310,20, units='um', category='Tissue', color='#ffaa00')
        v.add_roi('polygon', [[50,50],[180,50],[180,180],[50,180]],
                  holes=[[[60,60],[100,60],[100,100]]], layer='Test')
        v.add_roi('box', [[20,20],[40,40]], name='µm </script>')
        v.add_roi('arrow', [[100,120],[150,150]], name='Review')
        v.save_as(dest)
    assert digest(dest) == size
    stale = Viewer.open(dest)
    with Viewer.open(dest) as v:
        assert len(v.groups()) == groups+1
        saved = v.get_rois('source','Test')
        assert saved[1]['points'][0] == [800,920] and saved[0]['holes']
        assert isclose(v.get_rois('um')[1]['points'][0][0],280)
        assert v.state()['group'] == 'API test'
        assert next(c for c in v.state()['layers'] if c['name']=='CD45')['gain'] == 125
        v.zoom_to(m['width']/2, m['height']/2, 3)
        patch = v.update_master()
        assert 0 < patch['bytes_written'] < m['settings_capacity']
        assert digest(dest) == size
        before = dest.read_bytes()
        try:
            stale.update_master()
            raise AssertionError('Stale save accepted')
        except ValueError:
            pass
        assert dest.read_bytes() == before
        url = v.show(False)
        try:
            urlopen(Request(url+'rpc', data=b'{}', headers={
                'Origin':'https://example.org','Content-Type':'application/json'}))
            raise AssertionError('Cross-origin command accepted')
        except HTTPError as err:
            assert err.code == 403
        page = browser.new_page(viewport={'width':1440, 'height':900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(url)
        ready = '() => !!im && !dirty && !waiting && !missing'
        page.wait_for_function(ready)
        assert not page.evaluate("shell.includes('API connected') || shell.includes(location.href)")
        with Viewer.attach(url) as client:
            assert client.state()['group']=='API test'
            assert len(client.get_rois(layer='Test'))==2
            client.command(group='Lymphocytes', rotation=32, flip_h=True)
            assert page.evaluate('flipH && viewDegrees === 32 && groups[group].name === "Lymphocytes"')
            client.command(comparison='API test')
            assert page.evaluate('comparison.Group') == 'API test'
            client.command(lens='API test')
            assert page.evaluate('lens.Group') == 'API test'
            client.command(lens=False)
            client.add_roi('line',[[100,120],[220,260]],layer='Python')
            page.wait_for_function(ready)
            assert page.evaluate("marks.some(m=>m.layer==='Python' && m.type==='line')")
            n = len(client.get_rois())
            page.click('#point')
            r = page.locator('#view').bounding_box()
            page.mouse.click(r['x']+r['width']/2, r['y']+r['height']/2)
            assert len(client.get_rois()) == n+1
            assert len(v.get_rois()) == n+1
            try:
                client.update_master()
                raise AssertionError('Attached client permitted to write')
            except ValueError:
                pass
        v.update_master()
        assert digest(dest) == size
        # A normal viewer export must not include either the bridge or its private URL.
        assert page.evaluate('''async () => {
            const blob = await embeddedHTML(savedStory(true,ex.Title,true), relevant(), 0);
            const text = await blob.text();
            return !text.includes(location.href) && !text.includes('API connected') &&
                !text.includes('private session URL');
        }''')
        assert not errors, errors
        page.close()
    with Viewer.open(dest) as v:
        assert v.state()['flip_h'] and len(v.get_rois()) == n+1
        assert v.get_rois(layer='Python')[0]['points'] == [[100,120],[220,260]]
    page = browser.new_page(offline=True)
    page.goto(dest.as_uri())
    page.wait_for_function(ready)
    assert page.evaluate('marks.length') == n+1
    page.close()
    assert digest(path) == size
    print('PASS file, live, offline, bytes unchanged and matching shell + tile index + blocks:', *size)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        for src in [ROOT/'tutorial/XT344.html', *map(Path,sys.argv[1:])]:
            check(src, Path(tmp), browser)
        browser.close()
