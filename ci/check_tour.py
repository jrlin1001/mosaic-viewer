import sys, hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
live=len(sys.argv)>1
home='https://jrlin1001.github.io/mosaic-viewer/'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if not live:
 import http.server,threading
 from RangeHTTPServer import RangeRequestHandler
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),RangeRequestHandler)
 threading.Thread(target=server.serve_forever,daemon=True).start()
 local=f'http://127.0.0.1:{server.server_port}/'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 for name,url in [('guide',home+'guide/' if live else local+'guide/'),('tutorial',home if live else local+'tutorial/')]:
  t=b.new_page(viewport=dict(width=1360,height=960),accept_downloads=True)
  errors=[]
  t.on('pageerror',lambda e:errors.append(str(e)))
  t.set_default_timeout(18000)
  t.goto(url+('#tour' if name=='guide' else ''),wait_until='load')
  t.locator('#tour summary').wait_for()
  v=t.locator('#tour video')
  if name=='tutorial':
   assert not v.is_visible()
   t.locator('#tour summary').click()
  v.wait_for()
  assert t.locator('#tour button').count()==7
  t.wait_for_timeout(650)
  t.locator('#tour').screenshot(path='check-'+name+'.jpg')
  for sec in [47,5,25,66,90,106,117]:
   print("Seeking",sec)
   t.locator(f'#tour button[data-at="{sec}"]').click()
   t.wait_for_function("""s=>{let v=document.getElementById('tour').shadowRoot.querySelector('video');return !v.paused&&v.readyState>=2&&v.currentTime>s&&v.currentTime<s+4}""",arg=sec)
   assert v.evaluate('v=>v.videoWidth===1920&&v.videoHeight===1080&&Math.abs(v.duration-142)<0.1')
   t.locator(f'#tour button[data-at="{sec}"][aria-current="true"]').wait_for()
  print('PASS all chapters',name)
  with t.expect_download() as dl:t.locator('#tour a[download]').click()
  assert sha(dl.value.path())==sha('tutorial/tour/mosaic-viewer.mp4')
  print('PASS movie download',name)
  t.locator('#tour summary').click()
  t.wait_for_timeout(300)
  assert v.evaluate('v=>v.paused')
  if name=='guide':
   t.locator('#lessons a').nth(2).click()
   t.locator('[data-pair="demo"]').click()
   assert t.frame_locator('#demo').locator('#compareGroup').input_value()=='H&E'
  else:
   t.locator('.steps button').nth(1).click()
   t.locator('#jump').click()
   assert t.frame_locator('iframe').locator('#rail button').count()==8
  t.set_viewport_size(dict(width=360,height=820))
  t.locator('#tour summary').click()
  t.wait_for_timeout(500)
  t.locator('#tour').screenshot(path='check-mobile-'+name+'.jpg')
  print('widths',t.evaluate('[document.documentElement.scrollWidth,innerWidth]'))
  assert t.locator('#tour').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
  t.locator('#tour button[data-at="66"]').click()
  t.wait_for_function("()=>!document.getElementById('tour').shadowRoot.querySelector('video').paused")
  print('PASS interactive exercise, pause and mobile',name)
  assert not errors,errors
  t.close()
 b.close()
