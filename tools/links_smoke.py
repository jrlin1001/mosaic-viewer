"""Playwright regression for Minerva URLs. All network responses are local fixtures."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = 'https://www.cycif.org/data/liu-lin-2019/PG.html'
SOURCE = 'https://raw.githubusercontent.com/labsyspharm/cycif.org/master/_data/config-liu-lin-2019/PG.json'
HASH = '#s=2#w=1#g=0#m=-1#a=-100_-100#v=17.1993_0.2911_0.3772#o=-100_-100_1_1#p=Q'


def example():
    # Mimic the legacy page structure without bundling third-party patient data.
    if os.getenv('PG_JSON'):
        return json.loads(Path(os.environ['PG_JSON']).read_text())
    return {
        'Name': 'Example with "quotes", a } brace and a \\ slash',
        'Images': [{'Name': 'i0', 'Width': 10121, 'Height': 15961, 'MaxLevel': 4,
                    'Path': 'https://tiles.example.org/image'}],
        'Groups': [{'Name': 'A', 'Path': 'Architecture'}, {'Name': 'B', 'Path': 'Other'}],
        'Stories': [
            {'Waypoints': [{'Name': 'Whole tissue', 'Group': 'A'}]},
            {'Waypoints': []},
            {'Waypoints': [{'Name': 'Part I', 'Group': 'A'},
                           {'Name': 'Part II', 'Group': 'B', 'Zoom': 6.912, 'Pan': [.2895, .3784],
                            'Overlay': {'x': .25, 'y': .35, 'width': .06, 'height': .05}}]}
        ]
    }


def run(pw, tmp):
    d = example()
    config = json.dumps(d)
    html = ('<img src="https://invalid.example/inert"><script>window.injected=true;'
            'MinervaStory.default.build_page({embedded:true, exhibit: ' + config +
            ', markerData: {}});</script>')
    tile = next((ROOT/'images').rglob('2_0_0.jpg')).read_bytes()
    base = d['Images'][0]['Path']+'/'
    browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
    page = browser.new_page(viewport={'width': 1280, 'height': 840})
    page.set_default_timeout(10000)
    requests, errors = [], []
    blocked = False

    def respond(route):
        url = route.request.url
        requests.append(url)
        if url == PAGE and blocked:
            return route.abort()
        if url == PAGE:
            body, mime = html, 'text/html'
        elif url == SOURCE:
            body, mime = config, 'application/json'
        elif url.startswith(base):
            body, mime = tile, 'image/jpeg'
        else:
            errors.append(url)
            return route.abort()
        route.fulfill(body=body, content_type=mime, headers={'Access-Control-Allow-Origin': '*'})

    def ready():
        for _ in range(160):
            if page.evaluate("!dirty && !waiting && !document.getElementById('dlg').open"):
                return
            page.wait_for_timeout(75)
        raise AssertionError((page.inner_text('#dlg'), errors, requests[-3:]))

    def check_view():
        ready()
        assert not errors, errors
        assert page.evaluate('[index,group,steps.length,missing,marks.length]') == [2, 0, 3, 0, 1]
        assert page.evaluate('[scale*height/W,cx/height,cy/height].map(n=>+n.toFixed(6))') == [
            17.1993, .2911, .3772]

    page.route('https://**/*', respond)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda dlg: dlg.accept())
    page.goto(Path(os.environ.get('VIEWER', ROOT/'index.html')).resolve().as_uri())
    page.click('#fromURL')
    page.fill('#storyURL', PAGE+HASH)
    page.click('#inspectURL')
    page.wait_for_selector('#streamStory')
    assert requests == [PAGE] and not page.evaluate('window.injected')
    assert page.inner_text('#remoteTitle') == d['Name']
    assert d['Stories'][-1]['Waypoints'][1]['Name'] in page.inner_text('#openingView')
    page.click('#streamStory')
    check_view()
    assert all(url.startswith(base+d['Groups'][0]['Path']+'/0_') for url in requests[1:])
    assert len(requests) > 1 and page.evaluate('steps[index].Zoom') == 6.912
    page.click('#prev')
    page.click('#next')
    ready()
    assert page.evaluate('group') != 0
    print('Embedded exhibit, inert markup, correct tile group and temporary view passed', flush=True)

    blocked = True
    page.click('#fromURL')
    page.fill('#storyURL', PAGE+HASH)
    page.click('#inspectURL')
    page.wait_for_selector('#cycifSource')
    assert SOURCE not in requests
    page.click('#cycifSource')
    page.wait_for_selector('#offlineStory')
    assert requests[-1] == SOURCE
    page.click('#offlineStory')
    page.select_option('#resolution', '4')
    page.click('#downloadTiles')
    check_view()
    page.click('#export')
    assert page.is_checked('#openHere')
    with page.expect_download() as download:
        page.click('#html')
    output = tmp/'saved.html'
    download.value.save_as(output)
    before = len(requests)
    page.context.set_offline(True)
    page.goto(output.as_uri())
    check_view()
    assert len(requests) == before
    print('Opt-in CyCIF fallback, reduced-resolution copy and offline reopening passed', flush=True)

    page.click('#fromURL')
    page.fill('#storyURL', PAGE+HASH.replace('#', '&').replace('&', '#', 1))
    page.set_input_files('#localConfig', {'name': 'saved.html', 'mimeType': 'text/html',
                                         'buffer': html.encode()})
    page.wait_for_selector('#streamStory')
    assert '17.1993' in page.inner_text('#openingView') and len(requests) == before
    assert page.evaluate("""d=>{
      const read=hash=>minervaOpening(structuredClone(d),hash);
      const bad=read('#s=90#w=2#g=80#v=NaN_0_1');
      const example={Stories:[{Waypoints:[{Lensing:{Group:'H&E',Rad:150}}]}]};
      const shared=minervaOpening(example,'#s=1#w=0#r=133');
      const invalid=minervaOpening(example,'#s=1#w=0#r=50000');
      if(shared.view.Lensing.Rad!==133||example.Stories[0].Waypoints[0].Lensing.Rad!==150||
         invalid.view.Lensing||!invalid.ignored.includes('lens radius'))return false;
      const shapes=read('#a=0.1_0.2#o=0.2_0.3_0.4_0.5').view;
      const intro=structuredClone(d);
      minervaOpening(intro,'#s=0#w=0');
      const data='<script type="application/json">'+JSON.stringify({exhibit:d})+'</script>';
      return bad.index===0 && bad.ignored.length===3 && !bad.view.Pan &&
        shapes.Arrows[0].Point[1]===0.2 && shapes.Overlays[0].height===0.5 &&
        read('#s=2%23w=1').index===2 && intro.Stories[0].Name==='Introduction' &&
        embeddedExhibit(data).Name===d.Name &&
        !embeddedExhibit('<script>exhibit: {x:run()}</script>') &&
        !cycifSource(new URL('https://www.cycif.org.example.org/data/doc/PG.html'));
    }""", d)
    assert not errors, errors
    print('Saved source, alternate fragments, annotations and invalid inputs passed', flush=True)
    browser.close()


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        run(pw, Path(tmp))
