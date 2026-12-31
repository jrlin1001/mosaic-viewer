"""Browser tab for the MATLAB integration test only."""
import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(sys.argv[1])
    page.wait_for_function("() => !!im && !dirty && !waiting && !missing")
    page.wait_for_function("() => document.getElementById('status').textContent === 'API offline'",
                           timeout=120000)
