"""Browser tab for the MATLAB integration test only."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(sys.argv[1])
    page.wait_for_function("() => !!im && !dirty && !waiting && !missing")
    if len(sys.argv) > 2:
        page.keyboard.press('d')
        box = page.locator('#view').bounding_box()
        page.mouse.click(box['x']+box['width']/2, box['y']+box['height']/2)
        page.keyboard.press('Escape')
        page.wait_for_function("() => marks.some(m => m.type === 'point')")
        Path(sys.argv[2]).touch()
    page.wait_for_function("() => document.getElementById('status').textContent === 'API offline'",
                           timeout=120000)
