"""Black-box tests of two extracted Library packages with public Slideport stories.

The test driver alone requires Playwright. All catalogs, HTML and the shared
folder are temporary. Never print the private loopback URLs or upload images.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

SETS = {'1604831': '54604', '1917571': '120759'}
MARKER = b'<script id="payload" type="application/json">'


@contextmanager
def launch(work, edition):
    zip_path = work.parent / f'Mosaic-{edition}-1.2.0-Win64.zip'
    with ZipFile(zip_path) as package:
        package.extractall(work / edition)
    folder = work / edition / 'Mosaic Library'
    assert (folder / 'START HERE.txt').read_text(encoding='utf8').startswith('MOSAIC '+edition.upper()+' 1.2.0')
    env = dict(os.environ, LOCALAPPDATA=str(work), HOME=str(work))
    windows = sys.platform == 'win32'
    if windows:
        env['PATH'] = str(Path(os.environ['SystemRoot']) / 'System32')
        cmd = '"' + env['COMSPEC'] + '" /d /c call "Start Mosaic Library.cmd"'
    else:
        # Allow local checks of the extracted sources outside Windows CI.
        cmd = [sys.executable, '-B', 'library/server.py', '--no-browser']
        if edition == 'Collaborator':
            cmd.append('--collaborator')
    log = work / (edition + '.log')
    with log.open('wb') as stream:
        proc = subprocess.Popen(cmd, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                stdout=stream, stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            output = log.read_text(encoding='utf8', errors='replace')
            if proc.poll() is not None:
                raise RuntimeError(output.split('Open in a browser')[0])
            match = re.search(r'http://127\.0\.0\.1:\d+/[\w-]+/', output)
            if match:
                break
            time.sleep(.25)
        else:
            raise RuntimeError('Startup failed: '+output.split('Open in a browser')[0])
        assert 'Mosaic Library 1.2.0' in output
        if windows:
            assert (work / ('Mosaic'+edition) / 'catalog.sqlite').is_file()
            child = subprocess.check_output([
                'powershell.exe', '-NoProfile', '-Command',
                f"""(Get-CimInstance Win32_Process -Filter "ParentProcessId={proc.pid} AND Name='python.exe'").ExecutablePath"""
            ], text=True).strip()
            assert Path(child).resolve() == (folder / 'runtime/python.exe').resolve()
        print('PASS', edition, 'startup')
        yield match[0]
        assert proc.poll() is None
    finally:
        if proc.poll() is None:
            if windows:
                subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], check=False)
            else:
                proc.terminate()
            proc.wait(timeout=15)


def post(base, route, **data):
    origin = 'http://'+urlsplit(base).netloc
    req = Request(base+route, json.dumps(data).encode(),
                  {'Origin': origin, 'Content-Type': 'application/json'})
    with urlopen(req, timeout=60) as response:
        return json.load(response)


def fixture(work, image):
    from gateway import Client, HMS
    from story import plan, convert
    from annotations import fetch_rois
    import verify_1604831
    import verify_1917571
    path = work / (image+'.html')
    client = Client(HMS)
    try:
        info = client.inspect(f'{HMS}/pathviewer/viewer/#?slide={image}&cgs={SETS[image]}')
        info['_rois'] = fetch_rois(client, info)
        opts = dict(title='OMERO '+image, level=6, z=0, t=0, flipH=True, includeROIs=True)
        convert(client, info, plan(info, opts), path, Event(), lambda **kw: None)
        rois = client.request(f'/webgateway/get_rois_json/{image}/', kind='rois')
        groups = client.request(f'/pathviewer/viewer/{image}/multichannelgroups')
    finally:
        client.close()
    if image == '1604831':
        return path, lambda f: verify_1604831.verify(f, rois)
    assert len(rois) == 0, 'Recheck the expected public ROI count'
    return path, lambda f: verify_1917571.verify(f, groups)


def read(path):
    data = path.read_bytes().split(MARKER, 1)[1]
    doc = json.loads(data.split(b'</script>', 1)[0])
    blocks = data.split(b'class="mosaic-block">data:image/jpeg;base64,')[1:]
    assert len(blocks) == len(doc['tiles']) > 0
    return doc['exhibit'], [(tile, hashlib.sha256(block.split(b'</script>', 1)[0]).digest())
                            for tile, block in zip(doc['tiles'], blocks)]


def ready(tab):
    tab.wait_for_function('()=>!!personal&&!!im&&!dirty&&!waiting&&!missing')


def check_groups(tab, ex):
    ready(tab)
    assert tab.evaluate('flipH')
    for i, group in enumerate(ex['Groups']):
        tab.evaluate('i=>visit(i)', i)
        ready(tab)
        expected = ex['Stories'][0]['Waypoints'][i]['MosaicLayers']
        assert tab.evaluate('layers.map(l=>l.on)') == [l['on'] for l in expected]
        tab.select_option('#groups', str(i))
        ready(tab)
        actual = tab.evaluate("""groups[group].ids.map(i=>
            [channels[i].name,layers[i].on,layers[i].color.toUpperCase(),layers[i].gain])""")
        assert actual == [[n, flag, '#'+c.upper(), 100] for n, flag, c in
                          zip(group['Channels'], group['MosaicChannelActive'], group['Colors'])]
        if not any(group['MosaicChannelActive']):
            tab.click('#showSavedGroup')
            assert tab.evaluate('groups[group].ids.every(i=>layers[i].on)')
            tab.select_option('#groups', str(i))
            assert tab.evaluate('groups[group].ids.every(i=>!layers[i].on)')
        if ex['PathViewerGroupSet'] == '54604':
            assert tab.evaluate("marks.filter(m=>m.omero?.kind==='rectangle').length") == 3
    tab.evaluate('visit(0)')
    ready(tab)


def exercise(browser, work, publisher, follower, source, verify):
    verify(source)
    original, tiles = read(source)
    errors = []

    def check(path):
        verify(path)
        ex, saved = read(path)
        assert saved == tiles
        for key in ('OMEROImageID', 'PathViewerGroupSet', 'Channels', 'Groups', 'SlideportROIReport'):
            assert ex.get(key) == original.get(key), key
        for a, b in zip(ex['Stories'][0]['Waypoints'], original['Stories'][0]['Waypoints']):
            def metadata(w):
                return [row.get('omero') for row in w.get('MosaicRegionInfo', {}).get('box', [])]
            assert metadata(a) == metadata(b)
            assert a.get('MosaicPaths', []) == b.get('MosaicPaths', [])

    for base in (publisher, follower):
        page = browser.new_page()
        page.goto(base)
        page.wait_for_selector('.local small', state='attached')
        assert page.text_content('.local small') == 'v1.2.0'
        page.close()
    project = post(publisher, 'create', kind='project', name='Review')
    ds = post(publisher, 'create', kind='dataset', name='Public', parent=project)
    key, = post(publisher, 'add', dataset=ds, paths=[str(source)])
    shared = work / 'Shared stories'
    shared.mkdir()
    for base, publish in [(publisher, True), (follower, False)]:
        post(base, 'sharing', action='connect', previous='', path=str(shared), publish=publish)
    post(publisher, 'live', action='publish', projects=[project], path=str(shared), confirm=True, editable=True)
    post(follower, 'live', action='follow', path=str(shared))
    master, = shared.rglob('*.html')
    for base, record, path in [(publisher, key, source), (follower, 'shared-'+key, master)]:
        before = path.read_bytes()
        tab = browser.new_page(viewport={'width': 1440, 'height': 920})
        tab.set_default_timeout(60000)
        tab.on('pageerror', lambda exc: errors.append(str(exc)))
        tab.goto(base+'view/'+record+'/')
        check_groups(tab, original)
        tab.keyboard.press('Shift+v')
        flip = tab.evaluate('flipV')
        tab.keyboard.press('Control+s')
        tab.wait_for_function("()=>$('notice').textContent.includes('Saved locally')")
        tab.reload()
        ready(tab)
        assert tab.evaluate('flipV') == flip
        assert path.read_bytes() == before
        tab.click('#publishProfile')
        tab.fill('#profileName', 'Reviewer')
        tab.click('#allParts')
        tab.click('#commitParts')
        tab.wait_for_function("()=>!$('dlg').open||$('error').textContent.length")
        assert not tab.locator('#dlg').is_visible(), tab.inner_text('#error')
        assert path.read_bytes().split(b',"tiles":',1)[1] == before.split(b',"tiles":',1)[1]
        check(path)
        tab.click('#export')
        tab.check('#openHere')
        with tab.expect_download() as result:
            tab.click('#html')
        output = work / 'Offline.html'
        result.value.save_as(output)
        tab.close()
        check(output)
        offline = browser.new_page(offline=True)
        offline.on('pageerror', lambda exc: errors.append(str(exc)))
        offline.goto(output.as_uri())
        check_groups(offline, original)
        assert offline.evaluate('flipV') == flip
        offline.close()
        print('PASS', source.stem, 'shared' if path == master else 'regular',
              'Local, Master, offline export, visibility,', len(tiles), 'unchanged tiles')
    assert not errors, errors


def main():
    root = Path(os.environ['RUNNER_TEMP']).resolve()
    sys.path.insert(0, str(root / 'Slideport'))
    with TemporaryDirectory(dir=root) as tmp, sync_playwright() as pw:
        work = Path(tmp)
        source, verify = fixture(work, sys.argv[1])
        with launch(work, 'Library') as pub, launch(work, 'Collaborator') as member:
            browser = pw.chromium.launch(**({'executable_path': os.environ['CHROMIUM']}
                                            if 'CHROMIUM' in os.environ else {'channel': 'chrome'}))
            try:
                exercise(browser, work, pub, member, source, verify)
            finally:
                browser.close()


if __name__ == '__main__':
    main()
