"""Exercise the standalone Studio from file:// against a loopback CORS server."""
import io
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
REQUESTS = []
STORY = json.loads((ROOT/'exhibit.json').read_text())
STORY['PixelsPerMicron'] = 2
FILES = {'exhibit.json':json.dumps(STORY).encode()}
for f in (ROOT/'images').rglob('*.jpg'):
    FILES[f.relative_to(ROOT).as_posix()] = f.read_bytes()
archive = io.BytesIO()
with ZipFile(archive,'w') as z:
    for key,data in FILES.items():
        z.writestr('nested/'+key,data)
FILES['sample.zip'] = archive.getvalue()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        REQUESTS.append((self.path,self.headers.get('Cookie'),self.headers.get('Referer')))
        _,mode,path=self.path.split('/',2)
        data=FILES.get(path)
        if mode=='rotated' and path=='exhibit.json':
            data=json.dumps(dict(STORY,Rotation=79)).encode()
        if mode=='broken' and path.endswith('2_0_0.jpg'):
            data=None
        # Fail once during the final level, after verified overview tiles.
        first=sum(url==self.path for url,*_ in REQUESTS)==1
        status=200 if data else 404
        if first and path=='images/c0/0_0_0.jpg' and mode in ('busy','interrupted'):
            status=503 if mode=='busy' else 404
            data=None
        self.send_response(status)
        if mode!='blocked':
            self.send_header('Access-Control-Allow-Origin','*')
            self.send_header('Access-Control-Allow-Private-Network','true')
        self.send_header('Content-Length',str(len(data or b'')))
        self.end_headers()
        if data:self.wfile.write(data)


def run(pw,base,tmp):
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
    p=browser.new_page(viewport={'width':1280,'height':840})
    p.set_default_timeout(12000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    prompts=[]
    def confirm(dialog):
        prompts.append(len(REQUESTS))
        dialog.accept()
    p.on('dialog',confirm)

    def ready():
        for _ in range(160):
            assert not errors,errors
            if p.evaluate("!!im&&!dirty&&!waiting&&!document.getElementById('dlg').open"):
                assert not p.evaluate('missing'),p.inner_text('#loading')
                return
            p.wait_for_timeout(80)
        raise AssertionError((p.inner_text('#dlg'),p.inner_text('#loading'),errors))

    def inspect(url,target='#streamStory'):
        p.click('#fromURL')
        p.fill('#storyURL',url)
        p.click('#inspectURL')
        try:p.wait_for_selector(target)
        except Exception:raise AssertionError((p.inner_text('#dlg'),errors,REQUESTS[-3:]))

    p.goto(Path(os.environ.get('VIEWER',ROOT/'index.html')).resolve().as_uri())
    ready()
    assert not REQUESTS
    p.click('#studio');p.fill('#projectTitle','Review set');p.fill('#calibration','0.8')
    p.click('#saveProject');ready()
    assert p.inner_text('#title')=='Review set' and p.evaluate('ex.PixelsPerMicron')==1.25
    p.click('#list');p.click('#duplicate')
    p.locator('.entry.chosen button[title^="Move up"]').click()
    assert p.evaluate('index===0 && steps.length===6')
    p.click('#tab-mixes')
    p.locator('button[title^="Rename"]').first.click()
    p.fill('#rename','New context');p.click('#applyName')
    assert p.evaluate("steps[0].Group==='New context' && steps[1].Group==='New context'")
    p.click('#close')
    print('Project settings, duplicate, reorder and group references passed',flush=True)
    inspect(base+'/open/index.html#s=1&w=0')
    assert [r[0] for r in REQUESTS]==['/open/index.html','/open/exhibit.json']
    p.click('#streamStory');ready()
    assert p.inner_text('#status')=='Streaming'
    assert all('/c4/' not in url for url,*_ in REQUESTS)
    p.click('#next');ready()
    assert any('/c4/' in url for url,*_ in REQUESTS)
    assert p.evaluate("ctx.getImageData(450,300,1,1).data[2]")>0
    p.click('#export');p.fill('#exportName','Offline review');p.click('#makeCopy')
    p.select_option('#resolution','1');p.click('#downloadTiles');p.wait_for_selector('#html')
    with p.expect_download() as download:
        p.click('#html')
    html=tmp/'offline.html'
    download.value.save_as(html)
    assert base not in html.read_text()
    before=len(REQUESTS)
    p.context.set_offline(True)
    p.goto(html.as_uri());ready()
    assert p.evaluate('[width,height,ex.PixelsPerMicron,steps.length]')==[960,720,1,5]
    assert p.inner_text('#title')=='Offline review' and p.evaluate('index')==1
    p.click('#next');ready()
    assert len(REQUESTS)==before
    print('CORS streaming, embedded offline copy and scale passed',flush=True)
    p.context.set_offline(False)
    inspect(base+'/open/sample.zip#s=1#w=2#g=0','#importNow')
    p.click('#importNow');ready()
    assert p.evaluate('[files.size,index,group]')==[153,2,0]
    inspect(base+'/open/exhibit.json#s=1#w=3#g=1')
    p.click('#offlineStory');p.click('#downloadTiles');ready()
    assert p.evaluate('[files.size,index,group]')==[153,3,1] and p.inner_text('#status')=='Offline'
    p.click('#full')
    assert not p.is_visible('#storyTitle')
    inspect(base+'/busy/index.html#s=0#w=0#g=1#v=0.7_0.4997_0.5')
    p.click('#offlineStory')
    before=len(REQUESTS)
    p.click('#downloadTiles');ready()
    assert prompts[-1]==before
    assert p.is_visible('#storyTitle') and p.inner_text('#storyTitle')=='Introduction'
    assert p.evaluate('[files.size,index,group]')==[153,0,1]
    assert sum(url=='/busy/images/c0/0_0_0.jpg' for url,*_ in REQUESTS)==2
    p.set_viewport_size({'width':1280,'height':460})
    p.eval_on_selector('aside','panel=>panel.scrollTop=panel.scrollHeight')
    assert p.eval_on_selector('aside','panel=>panel.scrollTop')>0
    inspect(base+'/interrupted/index.html#s=1#w=2#g=0')
    p.click('#offlineStory');p.click('#downloadTiles')
    p.wait_for_selector('#error:visible')
    assert '404' in p.inner_text('#error') and 'images/c0/0_0_0' in p.inner_text('#transferText')
    assert p.evaluate('[files.size,index,group]')==[153,0,1]
    p.click('#downloadTiles');ready()
    assert p.eval_on_selector('aside','panel=>panel.scrollTop')==0
    assert p.evaluate('[files.size,index,group]')==[153,2,0]
    assert sum(url=='/interrupted/images/c0/2_0_0.jpg' for url,*_ in REQUESTS)==1
    assert sum(url=='/interrupted/images/c0/0_0_0.jpg' for url,*_ in REQUESTS)==2
    p.set_viewport_size({'width':1280,'height':840})
    print('Story visibility, early confirmation, automatic retry and resume passed',flush=True)
    inspect(base+'/broken/')
    p.click('#offlineStory');p.click('#downloadTiles')
    p.wait_for_selector('#error:visible')
    assert '404' in p.inner_text('#error')
    assert p.evaluate('files.size')==153
    p.click('#close')
    inspect(base+'/blocked/','#error:visible')
    assert 'CORS' in p.inner_text('#error')
    assert all(not cookie and not referrer for _,cookie,referrer in REQUESTS)
    assert not errors,errors
    print('ZIP URL, full pyramid, missing tile and blocked CORS passed',flush=True)
    p.click('#close')
    inspect(base+'/rotated/index.html#s=0#w=0#g=0#v=0.7_0.6667_0.5#r=100')
    assert '79°' in p.inner_text('#remoteStats')
    p.click('#streamStory');ready()
    assert p.evaluate('[ex.Title,index,steps[0].Name,ex.Rotation]')==[STORY['Title'],0,'Introduction',79]
    assert p.evaluate("""()=>{
        // Check the plot transform and the inverse used for pointer events.
        const theta=79*Math.PI/180,c=Math.cos(theta),s=Math.sin(theta);
        const pt=point({offsetX:W/2+100*c,offsetY:H/2+100*s});
        const near=(a,b)=>Math.abs(a-b)<1e-6;
        if(!near(pt[0],cx+100/scale)||!near(pt[1],cy))return false;
        const pos={offsetX:W/2+42,offsetY:H/2-66},before=point(pos);
        zoom(2,pos.offsetX,pos.offsetY);
        const after=point(pos);
        if(!near(before[0],after[0])||!near(before[1],after[1]))return false;
        fit();
        return near(scale,Math.min(W/(width*c+height*s),H/(width*s+height*c)));
    }""")
    ready()
    assert p.evaluate("Math.abs(ctx.getTransform().b-Math.sin(79*Math.PI/180))<1e-6")
    bounds=p.locator('#view').bounding_box()
    x=bounds['x']+bounds['width']/2
    y=bounds['y']+bounds['height']/2
    p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+40,y);p.mouse.up();ready()
    assert p.evaluate('cx<width/2 && cy>height/2')
    p.click('#arrow')
    p.mouse.move(x-40,y-10);p.mouse.down();p.mouse.move(x,y);p.mouse.up();ready()
    assert p.evaluate("""()=>{
        const a=capture().Arrows.at(-1);
        return Math.abs(a.Point[0]*height-cx)<2 && Math.abs(a.Point[1]*height-cy)<2 &&
          Math.abs(a.Angle-Math.atan2(10,40)*180/Math.PI)<0.01;
    }""")
    assert not errors,errors
    print('Rotated manifest, opening view, fit, cursor zoom, drag and arrow passed',flush=True)
    browser.close()


if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with TemporaryDirectory() as tmp,sync_playwright() as pw:
                run(pw,'http://127.0.0.1:'+str(server.server_port),Path(tmp))
        finally:
            server.shutdown()
