"""Offline Playwright regressions for legacy CyCIF pages and a sparse tile pyramid."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    'https://www.cycif.org/data/lin-wang-coy-2021/viz.html',
    'https://www.cycif.org/data/HTA-CRCATLAS-1/crc01-introduction',
    'https://www.cycif.org/data/orion-crc/P37_S30-CRC02'
]
TILES = 'https://tiles.example.org/test/'
HASH = '#s=0#w=0#g=0#m=-1#a=-100_-100#v=1_0.4819_0.5#o=-100_-100_1_1#p=Q'


def exhibit(i):
    image = dict(Name='i0', Width=256, Height=256, MaxLevel=2, TileSize=64, Path=TILES)
    dummy = dict(Name='WORKAROUND-decouple-storyname-image-description')
    d = dict(Images=[image], Layout={'Grid':[['i0']]},
             Groups=[dict(Name='Overview', Path='overview', Format='png')],
             Stories=[dict(Name='', Waypoints=[])])
    if i == 0:
        d['Images'].insert(0, dummy)
    elif i == 1:
        d['Images'].append(dict(Name=dummy['Name'].lower()))
    return d


def run(pw):
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or None)
    page = browser.new_page()
    page.set_default_timeout(10000)
    errors, requests = [], []
    page.on('pageerror',lambda error: errors.append(str(error)))
    page.goto(Path(os.getenv('VIEWER',ROOT/'index.html')).resolve().as_uri())
    page.wait_for_function('()=>!!im')
    pixels = page.evaluate("""()=>['red','lime','blue','yellow'].map(color=>{
      const c=document.createElement('canvas');c.width=c.height=64;
      const ctx=c.getContext('2d');ctx.fillStyle=color;ctx.fillRect(0,0,64,64);
      return c.toDataURL().split(',')[1]
    })""")
    blocked = False

    def respond(route):
        url = route.request.url
        requests.append(url)
        status, mime, body = 200,'text/html',''
        if url in PAGES:
            data = json.dumps(exhibit(PAGES.index(url)))
            body = '<script>window.injected=true; build_page({exhibit: '+data+'});</script>'
        elif url.startswith(TILES):
            z,x,y = map(int,Path(url).stem.split('_'))
            if z==1 or blocked:
                status = 404
            else:
                import base64
                mime = 'image/png'
                body = base64.b64decode(pixels[x%2+2*(y%2)])
        elif url.startswith('https://example.org/locked.json'):
            status = 403
        elif url.endswith('bad.json'):
            body = '<html>Please sign in</html>'
        elif url.endswith('multi.json'):
            d = exhibit(2)
            d['Images'].append(dict(d['Images'][0],Name='i1'))
            body = json.dumps(d)
        else:
            errors.append(url)
            return route.abort()
        route.fulfill(status=status, content_type=mime, body=body,
                      headers={'Access-Control-Allow-Origin':'*'})

    page.route('https://**/*',respond)
    page.click('#fromURL')

    def inspect(url,target):
        page.fill('#storyURL',url)
        page.click('#inspectURL')
        page.wait_for_selector(target)

    for url,reason in [('locked.json?token=private#s=1','HTTP 403'),('bad.json','instead of JSON'),
                       ('multi.json','2 images')]:
        inspect('https://example.org/'+url,'#error:visible')
        message = page.inner_text('#error')
        assert reason in message and 'private' not in message,message
    for url in PAGES:
        inspect(url+HASH,'#streamStory')
        assert requests[-1]==url and not page.evaluate('window.injected')
        assert 'zoom 1' in page.inner_text('#openingView')
    assert page.evaluate("url=>cycifSource(new URL(url)).pathname",PAGES[0]).endswith('/data-viz-97.json')
    assert page.inner_text('#remoteTitle')=='P37_S30-CRC02'
    page.click('#offlineStory')
    page.select_option('#resolution','1')
    page.click('#downloadTiles')
    page.wait_for_function("()=>!$('dlg').open && !dirty && !waiting")
    assert page.evaluate('[files.size,ex.MosaicReducedTiles,missing]')==[5,4,0]
    colors = page.evaluate("""async()=>{
      const blob=files.get('images/overview/0_0_0').value;
      const c=document.createElement('canvas');c.width=c.height=64;
      const ctx=c.getContext('2d');ctx.drawImage(await createImageBitmap(blob),0,0);
      return [[8,8],[40,8],[8,40],[40,40]].map(([x,y])=>Array.from(ctx.getImageData(x,y,1,1).data));
    }""")
    assert colors==[[255,0,0,255],[0,255,0,255],[0,0,255,255],[255,255,0,255]],colors
    blocked = True
    page.on('dialog',lambda d:d.accept())
    page.click('#fromURL')
    inspect(PAGES[2]+HASH,'#streamStory')
    page.click('#streamStory')
    page.wait_for_selector('#tileError')
    page.click('#tileError')
    assert 'HTTP 404' in page.inner_text('#tileFailure') and TILES in page.inner_text('#tileFailure')
    assert not errors, errors
    browser.close()
    print('CyCIF URL routing, placeholders, diagnostics and preview quadrants passed')


if __name__ == '__main__':
    with sync_playwright() as pw:
        run(pw)
