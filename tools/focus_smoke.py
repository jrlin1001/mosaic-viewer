"""Exercise the floating channel controls and portable exports without network access."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check(browser, tmp):
    p = browser.new_page(offline=True, viewport={'width': 1536, 'height': 860})
    p.set_default_timeout(12000)
    problems = []
    p.on('pageerror', lambda exc: problems.append(str(exc)))
    p.on('request', lambda r: problems.append(r.url) if r.url.startswith('http') else None)
    p.on('dialog', lambda d: d.accept())

    def ready():
        p.wait_for_function('()=>!!im&&!dirty&&!waiting&&!missing&&canvas.clientHeight===H')

    def state():
        ready()
        return p.evaluate('({index,group,cx,cy,scale,angle,layers,marks,lens,comparison,editingB})')

    def standard():
        assert p.is_visible('aside #groups') and p.is_hidden('#channelDock')
        assert p.is_visible('aside #layers')

    def chip(name):
        return p.locator('#dockChips').get_by_role('button', name=name, exact=True)

    p.goto((ROOT/'tutorial/XT344.html').as_uri())
    ready()
    standard()
    p.click('#in')
    initial = state()
    original_width = p.evaluate('W')
    p.click('#focus')
    assert state() == initial
    assert p.evaluate('W') > original_width and p.is_hidden('aside')
    assert p.is_visible('#channelDock #groups')
    assert p.text_content('#focus') == 'Sidebar'
    assert chip('CD45').get_attribute('aria-pressed') == 'true'
    chip('CD45').click()
    assert chip('CD45').get_attribute('aria-pressed') == 'false'
    p.click('#dockAdjust')
    assert p.is_visible('#dockMixer #layers .off')
    p.locator('#layers input[type=range]').first.fill('132')
    assert chip('CD45').get_attribute('aria-pressed') == 'true'
    p.locator('#layers input[type=color]').first.fill('#55aacc')
    p.click('#others summary')
    extra = p.locator('#extra .clip').first.text_content()
    p.locator('#extra button').first.click()
    assert chip(extra).is_visible()
    p.keyboard.press('Escape')
    assert p.is_hidden('#dockMixer')
    chip('CD31').click()
    edited = state()
    p.click('#focus')
    standard()
    assert state() == edited
    assert p.locator('#layers input[type=range]').first.input_value() == '132'
    assert p.locator('#layers input[type=color]').first.input_value() == '#55aacc'
    p.keyboard.press('2')
    p.select_option('#groups', label='T cells')
    assert p.evaluate("groups[group].name==='T cells'")
    p.keyboard.press('1')
    standard()
    assert p.locator('#groups option:checked').text_content() == 'T cells'
    p.keyboard.press('2')
    p.keyboard.press('ArrowRight')
    ready()
    assert p.evaluate("index===1&&$('groups').value===String(group)")
    assert p.locator('#dockChips button:visible').count() == p.evaluate('groups[group].ids.length')
    p.keyboard.press('l')
    assert p.evaluate('!!lens')
    p.click('#dockAdjust')
    assert p.is_visible('#lensControls')
    p.click('#compare')
    p.click('#dockDone')
    assert p.is_visible('#slotA #groups') and p.is_visible('#slotB #compareGroup')
    p.click('#adjustB')
    left = state()['layers']
    right = state()['comparison']
    p.locator('#dockChips button:visible').first.click()
    pair = state()
    assert pair['comparison'] != right and pair['layers'] == left
    p.click('#focus')
    assert state() == pair and p.is_visible('aside #adjustB')
    p.click('#focus')
    p.click('#closeCompare')
    p.click('#dockFold')
    assert p.is_hidden('#dockChips') and p.is_visible('#dockGroup #groups')
    p.click('#dockFold')
    grip = p.locator('#dockGrip')
    pos = grip.bounding_box()
    x, y = pos['x']+8, pos['y']+8
    p.mouse.move(x, y)
    p.mouse.down()
    p.mouse.move(x+40, y+130, steps=6)
    p.mouse.up()
    assert grip.bounding_box()['y'] - pos['y'] > 125
    grip.dblclick()
    assert abs(grip.bounding_box()['y'] - pos['y']) < 2
    p.keyboard.press('f')
    assert p.is_hidden('#channelDock') and p.is_hidden('aside')
    p.keyboard.press('f')
    standard()
    p.keyboard.press('2')
    for w, h in [(1180,800), (844,390), (390,844), (320,680), (1440,850)]:
        p.set_viewport_size({'width': w, 'height': h})
        ready()
        p.wait_for_function("""()=>{
          const d=dock.getBoundingClientRect(),u=$('utils').getBoundingClientRect();
          return d.left>=0&&d.right<=innerWidth&&d.bottom<=innerHeight&&
                 (d.top>=u.bottom||d.right<=u.left)
        }""")
        p.click('#dockAdjust')
        assert p.is_visible('#dockMixer #layers')
        p.click('#dockDone')
    p.click('#export')
    p.check('#openHere')
    with p.expect_download() as dl:
        p.click('#html')
    file = tmp/'export.html'
    dl.value.save_as(file)
    p.goto(file.as_uri())
    ready()
    standard()
    p.click('#focus')
    assert p.locator('#dockChips button:visible').count()
    assert not problems, problems
    print('XT344 focus, mixer, layout round trip, comparisons, resizing and offline export passed.')
    p.close()


if __name__ == '__main__':
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        check(browser, Path(folder))
        browser.close()
