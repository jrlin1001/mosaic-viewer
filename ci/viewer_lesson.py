"""Run the exact snippets published in the XT344 API lesson in a clean directory."""
from html import unescape
import os
from pathlib import Path
import re
from playwright.sync_api import sync_playwright

page = Path('tutorial/api/index.html').read_text(encoding='utf-8')
def block(key):
    match = re.search(r'id="' + key + r'"><code>(.*?)</code>', page, re.S)
    return unescape(match[1])

for part in ['file','show','read']:
    Path('mat-'+part+'.m').write_text(block('mat-'+part), encoding='utf-8')
ctx = {}
exec(block('py-file'), ctx)
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
    tab = browser.new_page()
    exec(block('py-show').replace('v.show()', 'v.show(False)'), ctx)
    tab.goto(ctx['url'])
    tab.wait_for_function("()=>!!im && !dirty && !waiting && !missing")
    assert tab.evaluate("index===8 && groups[group].name==='Vessel review'")
    tab.keyboard.press('d')
    box = tab.locator('#view').bounding_box()
    tab.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
    tab.keyboard.press('Escape')
    exec(block('py-read'), ctx)
    browser.close()
assert [r['type'] for r in ctx['regions']] == ['ellipse','point']
assert all(abs(a-b)<1e-5 for pair,expected in zip(ctx['regions'][0]['points'], [[6680,5400],[8040,6760]])
           for a,b in zip(pair,expected))
for fn in ('XT344-python.html','XT344-python-reviewed.html'):
    assert Path(fn).stat().st_size == Path('tutorial/XT344.html').stat().st_size
print('PASS Python tutorial, live point and source coordinates')
