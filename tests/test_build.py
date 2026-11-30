# ShadeMatcher build and seed tests · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
"""Checks that need no browser: colour maths in the seed tool, the seed is in sync with its
source CSV, and the built page carries a CSP that pins its one inline script."""
import base64
import hashlib
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


seed = load('build_seed', ROOT / 'tools' / 'build_seed.py')


def close(a, b, tol=0.02):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_hex_to_lab_known_values():
    assert close(seed.hex_to_lab('#FFFFFF'), (100.0, 0.0, 0.0))
    assert close(seed.hex_to_lab('#000000'), (0.0, 0.0, 0.0))
    assert close(seed.hex_to_lab('#FF0000'), (53.24, 80.09, 67.20))


def test_lab_round_trip():
    for hx in ('#F1C9A5', '#9B6440', '#5A3825', '#E0AC8B'):
        assert seed.lab_to_hex(seed.hex_to_lab(hx)).upper() == hx


def test_seed_is_up_to_date():
    r = subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_seed.py'), '--check'],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_build_pins_its_only_script(tmp_path):
    subprocess.run([sys.executable, str(ROOT / 'build.py'), '--out', str(tmp_path)], check=True,
                   capture_output=True, text=True)
    html = (tmp_path / 'index.html').read_text(encoding='utf-8')
    scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
    assert len(scripts) == 1
    digest = base64.b64encode(hashlib.sha256(scripts[0].encode()).digest()).decode()
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html).group(1)
    assert f"'sha256-{digest}'" in csp
    assert "default-src 'none'" in csp
    assert 'connect-src' not in csp or "connect-src 'none'" in csp
    for f in ('LICENSE', 'LICENSE.txt', 'DATA-SOURCES.md', 'DATA-SOURCES.txt'):
        assert (tmp_path / f).is_file()
