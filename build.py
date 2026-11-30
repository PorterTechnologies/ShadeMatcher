#!/usr/bin/env python3
# ShadeMatcher build · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
"""Assemble ShadeMatcher from src/ and data/shades.json into one deployable page. Standard library only.

    python build.py            # -> dist/
    python build.py --out DIR

dist/index.html       page with inline CSS, the shade database and JS. Its Content-Security-Policy
                      allows only its own inline script (pinned by SHA-256) and no network access
                      at all, so the browser enforces "nothing leaves this phone".
dist/LICENSE, LICENSE.txt                  GNU AGPL v3
dist/DATA-SOURCES.md, DATA-SOURCES.txt    where every shade colour came from, and its licence
                                          (.txt copies because the host serves .md and
                                          extensionless files as downloads, not text)
"""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / 'src'
DATA = ROOT / 'data' / 'shades.json'
PLACEHOLDER = re.compile(r'<!--@([A-Z]+)-->|/\*@([A-Z]+)\*/')
SHADE_FIELDS = ('id', 'label', 'undertone', 'desc', 'hex', 'lab')


def database() -> str:
    """The shade database as a JS constant, trimmed to what the page uses."""
    data = json.loads(DATA.read_text(encoding='utf-8'))
    db = {
        'sources': [{k: s[k] for k in ('title', 'url', 'license', 'collected', 'method')} for s in data['sources']],
        'lines': [{'id': l['id'], 'brand': l['brand'], 'product': l['product'],
                   'shades': [{k: s[k] for k in SHADE_FIELDS if k in s} for s in l['shades']]}
                  for l in data['lines']],
    }
    text = json.dumps(db, ensure_ascii=False, separators=(',', ':'))
    # "<" can't appear raw, so the data can never close the script element.
    return 'const DB = ' + text.replace('<', '\\u003c') + ';\n'


def script() -> str:
    """Database first, then src/js files in name order, in one strict-mode scope."""
    parts = sorted((SRC / 'js').glob('*.js'))
    if not parts:
        sys.exit('build: no files in src/js')
    body = database() + ''.join(p.read_text(encoding='utf-8') for p in parts)
    return "(()=>{'use strict';\n" + body + "})();"


def build_id() -> str:
    sha = os.environ.get('GITHUB_SHA', '')
    if not sha:
        try:
            sha = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True,
                                 text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            sha = ''
    return sha[:12] or 'local'


def render() -> str:
    # Porter Tech theme kit first (src/pt-theme.css, a copy of PorterTechnologies/vibecoded theme/), then the app's own styles.
    styles = (SRC / 'pt-theme.css').read_text(encoding='utf-8') + (SRC / 'styles.css').read_text(encoding='utf-8')
    js = script()
    if '</script' in js.lower():
        sys.exit('build: script contains "</script"; split it, e.g. "<\\/script"')
    if '</style' in styles.lower():
        sys.exit('build: styles.css contains "</style"')

    # The template wraps the script as "<script>\n/*@SCRIPT*/\n</script>", so the element's
    # text, and what the CSP hash must cover, is "\n" + js + "\n".
    digest = base64.b64encode(hashlib.sha256(('\n' + js + '\n').encode('utf-8')).digest()).decode()
    csp = ("default-src 'none'; "
           f"script-src 'sha256-{digest}'; "
           "style-src 'unsafe-inline'; "
           "img-src data:; "
           "base-uri 'none'; "
           "form-action 'none'")
    values = {
        'BUILD': f'<!-- build {build_id()} -->',
        'CSP': f'<meta http-equiv="Content-Security-Policy" content="{csp}">',
        'STYLES': styles,
        'SCRIPT': js,
    }
    template = (SRC / 'index.html').read_text(encoding='utf-8')
    found = [a or b for a, b in PLACEHOLDER.findall(template)]
    if sorted(found) != sorted(values):
        sys.exit(f'build: template placeholders {sorted(found)} != {sorted(values)}')
    html = PLACEHOLDER.sub(lambda m: values[m.group(1) or m.group(2)], template)

    blocks = re.findall(r'<script>(.*?)</script>', html, flags=re.S)
    if len(blocks) != 1:
        sys.exit(f'build: expected 1 inline script, found {len(blocks)}')
    if base64.b64encode(hashlib.sha256(blocks[0].encode('utf-8')).digest()).decode() != digest:
        sys.exit('build: CSP hash does not match the inline script')
    return html


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--out', type=Path, default=ROOT / 'dist', help='output directory (default dist/)')
    args = ap.parse_args()
    out = args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    html = render()
    (out / 'index.html').write_text(html, encoding='utf-8', newline='\n')
    shutil.copy2(ROOT / 'LICENSE', out / 'LICENSE')
    shutil.copy2(ROOT / 'DATA-SOURCES.md', out / 'DATA-SOURCES.md')
    shutil.copy2(ROOT / 'LICENSE', out / 'LICENSE.txt')
    shutil.copy2(ROOT / 'DATA-SOURCES.md', out / 'DATA-SOURCES.txt')
    total = sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
    print(f'build: -> {out} (index.html {len(html.encode()):,} bytes, {total:,} bytes total)')


if __name__ == '__main__':
    main()
