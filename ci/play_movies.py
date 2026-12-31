import sys,os
from pathlib import Path
from playwright.sync_api import sync_playwright
site=sys.argv[1] if len(sys.argv)>1 else Path('tutorial/api/index.html').resolve().as_uri()
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 t=b.new_page(viewport={'width':1350,'height':1100},ignore_https_errors=False)
 errors=[]
 t.on('pageerror',lambda e:errors.append(str(e)))
 t.set_default_timeout(25000)
 t.goto(site+'#matlab',wait_until='domcontentloaded')
 for lang in ('matlab','python'):
  t.locator('#'+lang).click()
  v=t.locator('video:visible')
  t.wait_for_function("() => active.getAttribute('src').includes(location.hash.slice(1))")
  assert v.count()==1 and t.locator('button:visible').count()==7
  assert lang in v.get_attribute('src')
  t.wait_for_timeout(550)
  t.screenshot(path='site-'+lang+'.jpg')
  for seek in [39,5,22,55]:
   t.locator(f'[data-seek="{seek}"]').click()
   t.wait_for_function('(s)=>!active.paused && active.readyState>=2 && active.currentTime>s && active.currentTime < s+7',arg=seek)
   print(lang,seek,v.evaluate('v=>[v.duration,v.currentTime,v.videoWidth,v.videoHeight]'),flush=True)
   assert v.evaluate('v=>v.videoWidth===1920 && Math.abs(v.duration-78)<0.1')
  t.locator('#get-code').click()
  assert v.evaluate('v=>v.paused')
  assert t.locator('pre:visible').count()==3 and t.url.endswith('#'+lang)
  t.set_viewport_size({'width':360,'height':720})
  t.locator('#'+lang).scroll_into_view_if_needed()
  t.wait_for_timeout(500)
  print('width check',t.evaluate('''()=>[document.documentElement.scrollWidth,innerWidth, [...document.querySelectorAll("body *")].filter(e=>e.getBoundingClientRect().right>innerWidth+1 && !e.closest('pre')).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right]).slice(0,14)]'''))
  assert t.locator('.chapters').evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(' ').length===2")
  t.screenshot(path='narrow-'+lang+'.jpg')
  assert t.evaluate('document.documentElement.scrollWidth<=innerWidth')
  t.set_viewport_size({'width':1350,'height':1100})
 assert not errors,errors
 print('PASS',site)
 b.close()
