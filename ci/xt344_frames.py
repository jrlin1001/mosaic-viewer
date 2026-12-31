"""Capture the walkthrough views using live API and offline files in Chromium."""
from pathlib import Path
from html import unescape
import re, sys, json, os
from playwright.sync_api import sync_playwright
root = Path.cwd()
dest = root/'frames'
dest.mkdir(exist_ok=True)
def code(k):
    page=(root/'tutorial/api/index.html').read_text()
    return unescape(re.search(r'id="'+k+r'"><code>(.*?)</code>',page,re.S)[1])
def play(lang, url=None, offline=False):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu'])
        t=browser.new_page(viewport={'width':1280,'height':800},offline=offline)
        def shot(name,src=None):
            if src:
                t.goto(src)
            t.wait_for_function("()=>!!im && !dirty && !waiting && !missing")
            t.wait_for_timeout(400)
            t.screenshot(path=dest/(lang+'-'+name+'.jpg'),quality=94)
        if offline:
            if lang=='python':
                shot('open',(root/'tutorial/XT344.html').as_uri())
                shot('group',(root/'group.html').as_uri())
                shot('circle',(root/'circle.html').as_uri())
            shot('saved',(root/('XT344-'+lang+'-reviewed.html')).as_uri())
            assert t.evaluate("index===8 && marks.length===2 && groups[group].name==='Vessel review'")
        else:
            shot('live',url)
            assert t.evaluate("index===8 && marks.length===1 && groups[group].name==='Vessel review'")
            b=t.locator('#view').bounding_box()
            x,y=round(b['x']+b['width']/2)+(73 if lang=='python' else -55),round(b['y']+b['height']/2)+(44 if lang=='python' else -57)
            t.keyboard.press('d')
            shot('tool')
            t.mouse.move(x,y)
            t.mouse.click(x,y)
            t.keyboard.press('Escape')
            t.mouse.move(4,5)
            t.wait_for_function("()=>marks.length===2")
            shot('point')
            data=dict(x=x,y=y,canvas=b,point=t.locator('#point').bounding_box(),status=t.locator('#status').bounding_box(),count=t.locator('#roiTotal').bounding_box())
            (dest/(lang+'-ui.json')).write_text(json.dumps(data))
            if lang=='python':
                t.wait_for_function("()=>document.getElementById('status').textContent==='API offline'", timeout=60000)
            if lang=='matlab':
                (root/'done.ready').touch()
                t.wait_for_function("()=>document.getElementById('status').textContent==='API offline'", timeout=60000)
        browser.close()
if __name__=='__main__':
    if len(sys.argv)>1:
        play('matlab',sys.argv[1],sys.argv[1]=='offline')
    else:
        for part in ['file','show','read']:
            (root/('mat-'+part+'.m')).write_text(code('mat-'+part))
        ctx={}
        filecode=code('py-file').replace('v.add_waypoint(', 'v.save_as("group.html")\nv.add_waypoint(').replace('v.zoom_to(', 'v.save_as("circle.html")\nv.zoom_to(')
        exec(filecode,ctx)
        exec(code('py-show').replace('v.show()', 'v.show(False)'),ctx)
        # Keep the live tab open while the owner reads back the point.
        import threading
        def read_python():
            import time
            for _ in range(600):
                if (dest/'python-ui.json').exists():
                    exec(code('py-read'),ctx)
                    (dest/'python-out.json').write_text(json.dumps(ctx['regions']))
                    return
                time.sleep(.1)
        thread=threading.Thread(target=read_python,daemon=True)
        thread.start()
        play('python',ctx['url'])
        thread.join(30)
        assert (dest/'python-out.json').exists()
        play('python',offline=True)
