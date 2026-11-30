# ShadeMatcher UI tests · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
"""Builds the site into a temp folder, serves it from /vibecoded/ShadeMatcher/ like production,
and drives it in Chromium at phone and desktop sizes.

    pip install -r requirements-dev.txt && python -m playwright install chromium
    pytest -q                       # CHROME_PATH=/path/to/chrome to use an installed Chrome

Every test also fails on page errors, console errors or warnings, Content-Security-Policy
violations, and any request that leaves the page's own origin.
"""
import functools
import http.server
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SUBPATH = 'vibecoded/ShadeMatcher'
REPO_URL = 'https://github.com/PorterTechnologies/ShadeMatcher'
VIEWPORTS = {'phone': (390, 844), 'desktop': (1280, 900)}

WATCH_CSP = """
window.__csp = [];
document.addEventListener('securitypolicyviolation',
  e => window.__csp.push(e.violatedDirective + ' ' + (e.blockedURI || 'inline')));
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      '.html': 'text/html; charset=utf-8', '.md': 'text/markdown; charset=utf-8'}

    def log_message(self, *args):
        pass


@pytest.fixture(scope='session')
def base_url(tmp_path_factory):
    webroot = tmp_path_factory.mktemp('webroot')
    subprocess.run([sys.executable, str(ROOT / 'build.py'), '--out', str(webroot / SUBPATH)],
                   check=True, capture_output=True, text=True)
    server = http.server.ThreadingHTTPServer(
        ('127.0.0.1', 0), functools.partial(QuietHandler, directory=str(webroot)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}/{SUBPATH}/'
    server.shutdown()


@pytest.fixture(scope='session')
def browser():
    with sync_playwright() as p:
        args = ['--no-sandbox'] if hasattr(os, 'geteuid') and os.geteuid() == 0 else []
        b = p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None, args=args)
        yield b
        b.close()


class Watched:
    """A page plus everything it did that a clean page should never do."""

    def __init__(self, browser, size, origin):
        w, h = VIEWPORTS[size]
        self.ctx = browser.new_context(viewport={'width': w, 'height': h})
        self.page = self.ctx.new_page()
        self.problems, self.external = [], []
        self.page.add_init_script(WATCH_CSP)
        self.page.on('pageerror', lambda e: self.problems.append(f'pageerror: {e}'))
        self.page.on('console', lambda m: self.problems.append(f'console.{m.type}: {m.text}')
                     if m.type in ('error', 'warning') else None)

        def gate(route):
            url = route.request.url
            if url.startswith(origin) or url.startswith('data:'):
                route.continue_()
            else:
                self.external.append(url)
                route.abort()
        self.page.route('**/*', gate)

    def open(self, url):
        self.page.goto(url)
        self.page.wait_for_selector('#fromCard .lbl')
        self.page.wait_for_selector('#resList li')
        settle(self.page)
        return self.page

    def assert_clean(self):
        csp = self.page.evaluate('window.__csp')
        assert not self.problems, self.problems
        assert not csp, f'CSP violations: {csp}'
        assert not self.external, f'requests left the origin: {self.external}'

    def close(self):
        self.ctx.close()


@pytest.fixture(params=list(VIEWPORTS))
def watched(request, browser, base_url):
    origin = re.match(r'https?://[^/]+', base_url).group(0)
    w = Watched(browser, request.param, origin)
    w.base = base_url
    yield w
    w.close()


def settle(page):
    page.evaluate('() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))')


def select(page, sel, value):
    page.select_option(sel, value)
    settle(page)


def results(page):
    return page.eval_on_selector_all(
        '#resList li', 'els => els.map(e => [e.dataset.line, e.dataset.shade])')


def no_overflow(page):
    over = page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
    assert over <= 0, f'page scrolls sideways by {over}px'


def test_default_page_shows_matches_across_brands(watched):
    page = watched.open(watched.base)
    assert page.text_content('#fromCard .lbl').startswith('220')
    rows = results(page)
    assert len(rows) >= 15
    assert 'maybelline-fit-me-matte' not in {line for line, _ in rows}
    # every row has a closeness pill with a ΔE value
    pills = page.eval_on_selector_all('#resList .pill small', 'els => els.map(e => e.textContent)')
    assert all(p.startswith('ΔE ') for p in pills)
    des = [float(p.split()[1]) for p in pills]
    assert des == sorted(des), 'brands are not listed closest first'
    assert '#from=maybelline-fit-me-matte/220-natural-beige' in page.url
    no_overflow(page)
    watched.assert_clean()


def test_pick_a_target_line_gives_three_ranked_shades(watched):
    page = watched.open(watched.base)
    select(page, '#toLine', 'fenty-soft-matte-longwear')
    rows = results(page)
    assert len(rows) == 3
    assert {line for line, _ in rows} == {'fenty-soft-matte-longwear'}
    assert 'to=fenty-soft-matte-longwear' in page.url
    # changing the shade you wear changes the answer
    before = rows[0]
    select(page, '#fromLine', 'mac-studio-fix-fluid')
    page.wait_for_selector('#resList li')
    assert page.text_content('#fromCard .line').startswith('MAC')
    assert results(page)[0] != before
    no_overflow(page)
    watched.assert_clean()


def test_same_line_as_target_is_explained(watched):
    page = watched.open(watched.base + '#from=nyx-cant-stop-wont-stop/' )
    select(page, '#toLine', 'nyx-cant-stop-wont-stop')
    # choosing the line you already wear as the target is cleared or explained, never an empty list
    text = page.text_content('#results')
    assert results(page) or 'already wear' in text
    watched.assert_clean()


def test_undertone_preference_and_share_link(watched):
    page = watched.open(watched.base)
    select(page, '#toLine', 'estee-lauder-double-wear')
    page.check('#prefUT')
    settle(page)
    assert 'ut=1' in page.url
    shared = page.url
    first = results(page)
    # a fresh page opened from the link shows the same answer
    page.goto('about:blank')
    page.goto(shared)
    page.wait_for_selector('#resList li')
    settle(page)
    assert page.is_checked('#prefUT')
    assert page.input_value('#toLine') == 'estee-lauder-double-wear'
    assert results(page) == first
    watched.assert_clean()


def test_saved_shades_persist_and_can_be_used(watched):
    page = watched.open(watched.base + '#from=fenty-soft-matte-longwear/')
    label = page.text_content('#fromCard .lbl')
    page.click('#saveBtn')
    settle(page)
    assert page.get_attribute('#saveBtn', 'aria-pressed') == 'true'
    assert page.text_content('#mineN') == '1'
    # switch away, reload, and come back through My shades
    select(page, '#fromLine', 'elf-flawless-finish')
    page.reload()
    page.wait_for_selector('#mine button.use')
    assert page.text_content('#mineN') == '1'
    page.click('#mine button.use')
    settle(page)
    assert page.text_content('#fromCard .lbl') == label
    assert page.input_value('#fromLine') == 'fenty-soft-matte-longwear'
    page.click('#mine button.rm')
    settle(page)
    assert page.text_content('#mineN') == ''
    watched.assert_clean()


def test_shades_without_colour_cannot_be_picked(watched):
    page = watched.open(watched.base)
    lines = page.eval_on_selector_all('#fromLine option', 'els => els.map(e => e.value)')
    assert len(lines) >= 15
    for line in lines[:4]:
        select(page, '#fromLine', line)
        assert page.text_content('#fromCard .lbl')
        bad = page.eval_on_selector_all('#fromShade option[disabled]', 'els => els.length')
        good = page.eval_on_selector_all('#fromShade option:not([disabled])', 'els => els.length')
        assert good >= 20 and bad < good
    watched.assert_clean()


def test_about_names_the_data_source_and_code(watched):
    page = watched.open(watched.base)
    page.click('#about summary')
    assert 'The Pudding' in page.text_content('#srcText')
    hrefs = page.eval_on_selector_all('#about a', 'els => els.map(e => e.getAttribute("href"))')
    assert REPO_URL in hrefs and 'LICENSE.txt' in hrefs and 'DATA-SOURCES.txt' in hrefs
    for rel in ('LICENSE.txt', 'DATA-SOURCES.txt'):
        resp = page.request.get(watched.base + rel)
        assert resp.ok, rel
    no_overflow(page)
    watched.assert_clean()
