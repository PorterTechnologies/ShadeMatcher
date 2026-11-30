#!/usr/bin/env python3
# ShadeMatcher · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
"""Cut the foundation lines named in data/lines.json out of The Pudding's allShades.csv.

    python tools/extract_pudding_subset.py path/to/the-pudding/data/foundation-names/allShades.csv

Writes data/sources/the-pudding/foundation-subset.csv. Only facts are kept: brand, product,
the shade's label and description as listed by the retailer, and the swatch colour The Pudding
extracted. Retailer URLs and image links are dropped, since product photos aren't ours to reuse.
Rows keep their original order, which is the order the shades were listed on the product page.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'sources' / 'the-pudding' / 'foundation-subset.csv'
FIELDS = ['brand', 'product', 'description', 'name', 'specific', 'hex']


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    lines = json.loads((ROOT / 'data' / 'lines.json').read_text(encoding='utf-8'))['lines']
    wanted = {(l['source_brand'], l['source_product']) for l in lines}
    with open(sys.argv[1], newline='', encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if (r['brand'], r['product'].strip()) in wanted]
    found = {(r['brand'], r['product'].strip()) for r in rows}
    missing = wanted - found
    if missing:
        sys.exit(f'extract: not found in source: {sorted(missing)}')
    with open(OUT, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k: (r[k].strip() if k == 'product' else r[k]) for k in FIELDS})
    print(f'extract: {len(rows)} shades from {len(found)} lines -> {OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
