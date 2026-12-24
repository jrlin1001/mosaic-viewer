"""Exercise waypoint playback and settings persistence in offline Chromium."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from zipfile import ZipFile
from playwright.sync_api import sync_playwright

from mosaic import package

ROOT = Path(__file__).resolve().parents[1]


def run(tmp, pw):
    browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
    p = browser.new_page(offline=True, viewport={'width': 1280, 'height': 820})
    p.set_default_timeout(30000)
    errors = []
    p.on('pageerror', lambda error: errors.append(str(error)))
    p.on('dialog', lambda dialog: dialog.accept())
    viewer = Path(os.environ.get('VIEWER', tmp/'example.html')).resolve()
    if 'VIEWER' not in os.environ:
        package(json.loads((ROOT/'exhibit.json').read_text(encoding='utf-8')), ROOT, viewer)
    p.goto(viewer.as_uri())

    def wait_at(n):
        p.wait_for_selector(f'#rail button:nth-child({n}).here')
        assert not errors, errors

    def set_interval(seconds):
        p.fill('#interval', str(seconds))
        p.press('#interval', 'Tab')

    def stopped():
        p.wait_for_selector('#autoplay[aria-pressed="false"]')

    wait_at(1)
    stopped()
    assert p.input_value('#interval') == '5'
    set_interval(0)
    assert p.input_value('#interval') == '1'
    set_interval(601)
    assert p.input_value('#interval') == '600'
    p.click('#autoplay')
    p.wait_for_selector('#autoplay.counting')
    start = monotonic()
    set_interval(1)
    wait_at(2)
    assert monotonic() - start >= .95
    p.click('#autoplay')
    stopped()
    p.wait_for_timeout(1200)
    assert p.evaluate('index') == 1
    p.click('#autoplay')
    p.click('#next')
    stopped()
    wait_at(3)
    p.click('#autoplay')
    p.click('#studio')
    stopped()
    p.click('#close')
    p.click('#rail button:nth-child(4)')
    p.click('#autoplay')
    wait_at(5)
    stopped()
    p.check('#loop')
    p.click('#autoplay')
    wait_at(1)
    p.press('#autoplay', 'Escape')
    stopped()
    p.click('#rail button:nth-child(4)')
    p.click('#autoplay')
    wait_at(5)
    wait_at(1)
    p.click('#autoplay')
    stopped()
    print('Timing, pause, dialogs, navigation, end, restart and loop passed', flush=True)
    set_interval(2)
    p.check('#loop')
    for kind in ('html','zip'):
        p.click('#export')
        with p.expect_download() as dl:
            p.click('#'+kind)
        dest = tmp/('story.'+kind)
        dl.value.save_as(dest)
        if kind == 'zip':
            with ZipFile(dest) as z:
                assert json.loads(z.read('exhibit.json'))['MosaicPlayback'] == {'seconds':2,'loop':True}
                z.extractall(tmp/'extracted')
            dest = tmp/'extracted'/'index.html'
        p.goto(dest.as_uri())
        wait_at(1)
        stopped()
        assert p.input_value('#interval') == '2' and p.is_checked('#loop')
        p.click('#autoplay')
        wait_at(2)
        p.click('#autoplay')
    assert not errors, errors
    print('HTML and ZIP playback settings and paused startup passed', flush=True)
    browser.close()


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        run(Path(tmp), pw)
