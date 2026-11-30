#!/usr/bin/env python3
# ShadeMatcher · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
"""Turn the source swatches into data/shades.json, the database the page ships with.

    python tools/build_seed.py           # rewrite data/shades.json
    python tools/build_seed.py --check   # exit 1 if data/shades.json is out of date

Data flow:
  data/lines.json + data/sources/the-pudding/foundation-subset.csv
    -> CIELAB (sRGB, D65) per swatch
    -> drop swatches that can't be skin-tone foundation colour (near white, grey, or a colour
       the retailer reused for several shades of one line, which means a placeholder image)
    -> smooth lightness against the brand's own light-to-dark order (isotonic regression),
       because one product photo's lightness is noisier than the brand's numbering
    -> data/shades.json

Standard library only.
"""
import argparse
import csv
import json
import math
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINES = ROOT / 'data' / 'lines.json'
SUBSET = ROOT / 'data' / 'sources' / 'the-pudding' / 'foundation-subset.csv'
OUT = ROOT / 'data' / 'shades.json'

SOURCE = {
    'id': 'the-pudding-2021',
    'title': "The Pudding, “The Naked Truth” foundation shade data (allShades.csv)",
    'url': 'https://github.com/the-pudding/data/tree/master/foundation-names',
    'license': 'MIT',
    'license_file': 'data/sources/the-pudding/LICENSE',
    'commit': '381c59b1f076e68d29c79542e5b3658713f63828',
    'collected': '2021-01',
    'method': ("Shade lists from Sephora's and Ulta's US sites (January 2021); each colour is the most "
               "common colour in the retailer's swatch image, extracted by The Pudding."),
}

MAX_L = 96.0      # brighter than this is a white or blown-out swatch image
MIN_CHROMA = 5.0  # greyer than this is not a foundation colour


# ---- colour ---------------------------------------------------------------------------

def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gam(c: float) -> float:
    c = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    return min(1.0, max(0.0, c))


_XN, _YN, _ZN = 0.95047, 1.0, 1.08883  # D65 white


def hex_to_lab(h: str) -> tuple:
    r, g, b = (_lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    fx, fy, fz = f(x / _XN), f(y / _YN), f(z / _ZN)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def lab_to_hex(lab) -> str:
    L, a, b = lab
    fy = (L + 16) / 116
    fx, fz = fy + a / 500, fy - b / 200

    def finv(t):
        return t ** 3 if t ** 3 > 216 / 24389 else (116 * t - 16) / (24389 / 27)
    x, y, z = finv(fx) * _XN, finv(fy) * _YN, finv(fz) * _ZN
    r = 3.2404542 * x - 1.5371385 * y - 0.4985314 * z
    g = -0.9692660 * x + 1.8760108 * y + 0.0415560 * z
    bb = 0.0556434 * x - 0.2040259 * y + 1.0572252 * z
    return '#' + ''.join(f'{round(_gam(c) * 255):02X}' for c in (r, g, bb))


# ---- labels and undertones ------------------------------------------------------------

_JUNK = re.compile(r'\s*(selected|out of stock|-?\s*online only\)?|- sel\b.*)\s*', re.I)
_COOL = ('cool', 'pink', 'rosy', 'rose', 'red')
_WARM = ('warm', 'golden', 'gold', 'yellow', 'peach', 'peachy', 'honey', 'caramel')


def clean(s: str) -> str:
    s = s.replace(' ', ' ').strip()
    return '' if s.upper() == 'NA' else re.sub(r'\s+', ' ', s)


def label_of(name: str, code: str) -> str:
    if code and len(name) == 1:          # e.g. Rare Beauty "570" + "N"
        return code + name
    return ' '.join(p for p in (code, name) if p)


def desc_of(description: str, name: str, code: str) -> str:
    d = _JUNK.sub(' ', description).strip()
    if '(' in d:
        inner = d[d.index('(') + 1:]
        d = inner[:inner.rindex(')')] if ')' in inner else inner
    else:
        for part in (code, name):
            if part and d.lower().startswith(part.lower()):
                d = d[len(part):].strip()
    d = re.sub(r'^(for|-)\s+', '', d.strip(' -,()'), flags=re.I)
    d = re.sub(r'\bw/', 'with', d)
    d = re.sub(r'\s+', ' ', _JUNK.sub(' ', d)).strip(' -,()')
    return '' if d.lower() in (name.lower(), code.lower()) else d


def undertone_of(desc: str, name: str, code: str):
    words = re.findall(r'[a-z]+', f'{desc} {name}'.lower())
    if 'olive' in words:
        return 'olive'
    cool = any(w in words for w in _COOL)
    warm = any(w in words for w in _WARM)
    if cool and not warm:
        return 'cool'
    if warm and not cool:
        return 'warm'
    if 'neutral' in words or (cool and warm):
        return 'neutral'
    m = re.fullmatch(r'\d+(?:\.\d+)?([WNC])', code) or re.fullmatch(r'\d([WNC])\d(?:\.\d+)?', code)
    if m:
        return {'W': 'warm', 'N': 'neutral', 'C': 'cool'}[m.group(1)]
    return None


# ---- brand order and smoothing -------------------------------------------------------

def _num(code: str):
    m = re.search(r'\d+(?:\.\d+)?', code)
    return float(m.group()) if m else None


def order_key(rule: str, line: dict, code: str, description: str, index: int):
    """A number that grows from light to dark in the brand's own order, or None if unknown.
    Shades with the same key are one depth group, unordered among themselves."""
    if rule == 'list':
        return None if 'selected' in description.lower() else index
    if rule == 'code-number':
        return _num(code)
    if rule == 'code-number-desc':
        n = _num(code)
        return None if n is None else -n
    if rule == 'code-hundreds':
        n = _num(code)
        return None if n is None else n // 100
    if rule == 'code-first-digit':
        return int(code[0]) if code[:1].isdigit() else None
    if rule == 'code-letter-group':
        groups = line['letter_groups']
        return groups.index(code[0]) if code[:1] in groups else None
    if rule == 'mac':
        return _num(code) if code[:2] in ('NC', 'NW') else None
    if rule == 'none':
        return None
    sys.exit(f'build_seed: unknown order rule {rule!r} for {line["id"]}')


def isotonic_decreasing(values, weights):
    """Weighted pool-adjacent-violators fit of a non-increasing sequence."""
    blocks = []  # [mean, weight, count]
    for v, w in zip(values, weights):
        blocks.append([v, w, 1])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            m2, w2, n2 = blocks.pop()
            m1, w1, n1 = blocks.pop()
            blocks.append([(m1 * w1 + m2 * w2) / (w1 + w2), w1 + w2, n1 + n2])
    out = []
    for m, _, n in blocks:
        out.extend([m] * n)
    return out


def smooth(shades):
    """Shift each depth group's lightness onto the isotonic fit; keep within-group spread."""
    groups = OrderedDict()
    for s in sorted((s for s in shades if s['_key'] is not None and s['_lab']), key=lambda s: s['_key']):
        groups.setdefault(s['_key'], []).append(s)
    if len(groups) < 3:
        return
    means = [sum(s['_lab'][0] for s in g) / len(g) for g in groups.values()]
    fit = isotonic_decreasing(means, [len(g) for g in groups.values()])
    for g, raw, fitted in zip(groups.values(), means, fit):
        for s in g:
            L, a, b = s['_lab']
            s['_lab'] = (min(100.0, max(0.0, L + fitted - raw)), a, b)
            s['adjusted'] = round(fitted - raw, 1)


# ---- build -----------------------------------------------------------------------------

def build() -> dict:
    lines = json.loads(LINES.read_text(encoding='utf-8'))['lines']
    with open(SUBSET, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    out_lines = []
    for line in lines:
        src = [r for r in rows if (r['brand'], r['product']) == (line['source_brand'], line['source_product'])]
        dup = Counter(r['hex'].upper() for r in src)
        shades, seen = [], Counter()
        for i, r in enumerate(src):
            name, code = clean(r['name']), clean(r['specific'])
            label = label_of(name, code)
            if not label:
                continue
            desc = desc_of(clean(r['description']), name, code)
            lab = hex_to_lab(r['hex'])
            chroma = math.hypot(lab[1], lab[2])
            problem = None
            if dup[r['hex'].upper()] > 1:
                problem = 'same swatch colour as another shade in this line'
            elif lab[0] > MAX_L or chroma < MIN_CHROMA:
                problem = 'swatch image is white or grey'
            slug = re.sub(r'[^a-z0-9]+', '-', label.lower()).strip('-')
            seen[slug] += 1
            if seen[slug] > 1:
                slug = f'{slug}-{seen[slug]}'
            shades.append({
                'id': slug, 'label': label, 'code': code, 'name': name, 'desc': desc,
                'undertone': undertone_of(desc, name, code), 'source_hex': r['hex'].upper(),
                '_lab': None if problem else lab, 'problem': problem,
                '_key': order_key(line['order'], line, code, r['description'], i),
            })
        smooth(shades)
        # Brand order (light to dark) where the brand's numbering gives one; page order otherwise.
        if line['order'] != 'list':
            shades.sort(key=lambda s: (s['_key'] is None, s['_key'] if s['_key'] is not None else 0))
        cleaned = []
        for s in shades:
            lab = s.pop('_lab')
            s.pop('_key')
            entry = {k: v for k, v in s.items() if v not in (None, '') or k == 'undertone'}
            if lab:
                entry['lab'] = [round(v, 2) for v in lab]
                entry['hex'] = lab_to_hex(lab)
            cleaned.append(entry)
        out_lines.append({'id': line['id'], 'brand': line['brand'], 'product': line['product'],
                          'tier': line['tier'], 'source': SOURCE['id'], 'shades': cleaned})
    return {'version': 1, 'sources': [SOURCE], 'lines': out_lines}


def dump(data: dict) -> str:
    # One shade per line keeps diffs readable.
    head = {k: v for k, v in data.items() if k != 'lines'}
    parts = [json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "lines": [\n']
    for i, line in enumerate(data['lines']):
        meta = {k: v for k, v in line.items() if k != 'shades'}
        parts.append('  ' + json.dumps(meta, ensure_ascii=False)[:-1] + ', "shades": [\n')
        parts.append(',\n'.join('   ' + json.dumps(s, ensure_ascii=False) for s in line['shades']))
        parts.append('\n  ]}' + (',' if i < len(data['lines']) - 1 else '') + '\n')
    parts.append(' ]\n}\n')
    text = ''.join(parts)
    assert json.loads(text) == data
    return text


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    text = dump(build())
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding='utf-8') != text:
            sys.exit('build_seed: data/shades.json is out of date; run python tools/build_seed.py')
        print('build_seed: data/shades.json is up to date')
        return
    OUT.write_text(text, encoding='utf-8', newline='\n')
    data = json.loads(text)
    n = sum(len(l['shades']) for l in data['lines'])
    usable = sum(1 for l in data['lines'] for s in l['shades'] if 'lab' in s)
    print(f'build_seed: {len(data["lines"])} lines, {n} shades ({usable} with usable colour) -> data/shades.json')


if __name__ == '__main__':
    main()
