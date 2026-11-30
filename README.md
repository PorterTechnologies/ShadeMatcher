# ShadeMatcher

Wear one foundation? Find your shade in another.

**Live:** https://portertech.llc/vibecoded/ShadeMatcher/

Pick the brand and shade you wear now. ShadeMatcher compares its colour with 20 foundation lines from 19 brands and shows the closest shades, ranked by how different they look to the eye. No account, no camera, nothing leaves your phone.

## What it does

- **Every brand at once.** The closest shade in each of the other 19 lines, closest line first, with the runner-up shade.
- **One brand.** Pick a target line to see its three closest shades.
- **Plain-English differences.** Each match says how it compares with yours: lighter or darker, more golden or more rosy, richer or more muted.
- **Undertone.** Optionally rank shades with the same undertone (warm, cool, neutral, olive) first.
- **My shades.** Save the shades you wear on this device and match from them with one tap.
- **Share.** The address always holds the current comparison, so a link opens the same answer.

Matches are ranked by CIEDE2000 (ΔE00) on CIELAB colours: under 2 is very close, 2 to 4 close, 4 to 7 nearby, over 7 a rough match.

## Privacy

No accounts, cookies, analytics or tracking. The page's Content-Security-Policy is `default-src 'none'` with its one inline script pinned by SHA-256, so the browser blocks every network request after the page loads. Saved shades stay in the browser's `localStorage`.

## Shade data

Every colour comes from The Pudding's 2021 foundation dataset (MIT licence), which took the most common colour of each Sephora and Ulta swatch photo. ShadeMatcher filters out placeholder and blank swatches and evens out each line's lightness against the brand's own shade order. See [DATA-SOURCES.md](DATA-SOURCES.md) for the source, licence, method and the list of lines.

```
python tools/extract_pudding_subset.py path/to/allShades.csv   # refresh the subset CSV
python tools/build_seed.py                                     # data/lines.json + CSV -> data/shades.json
python tools/build_seed.py --check                             # fail if shades.json is out of date
```

To add a line, add it to `data/lines.json` with its brand's light-to-dark order rule, and add its rows to a source CSV whose licence allows reuse. Record any new source in DATA-SOURCES.md.

## Build and test

The build needs only Python 3.10+.

```
python build.py          # dist/: index.html, LICENSE(.txt), DATA-SOURCES(.md/.txt)
```

```
node --test tests/engine.test.mjs        # colour maths and matching (Node 20+)
pip install -r requirements-dev.txt
python -m playwright install chromium
pytest -q                                # build checks + UI at phone and desktop sizes
```

The UI tests serve the build from `/vibecoded/ShadeMatcher/`. A test fails on any page error, console error, CSP violation or off-origin request.

## Layout

```
data/lines.json            which product lines to include, and how each brand orders its shades
data/shades.json           generated shade database (CIELAB + display hex per shade)
data/sources/              source data subsets with their licences
tools/                     data extraction and seed build
src/index.html             page markup (template with build placeholders)
src/styles.css
src/js/                    app code, concatenated in name order into one strict-mode script
build.py
tests/
.github/workflows/publish.yml
```

## How it deploys

Each push to `main` runs [publish.yml](.github/workflows/publish.yml): seed check, engine tests, build, UI tests, then commit `dist/` to the `site` branch. WordPress.com GitHub Deployments watches `site` and copies it to `/vibecoded/ShadeMatcher` on portertech.llc. A change that fails a test never reaches the site.

## Not affiliated

ShadeMatcher is not affiliated with any brand it lists. Brand and product names belong to their owners.

## License

Copyright (C) 2026 Porter Tech LLC.

ShadeMatcher is free software: you can redistribute it and/or modify it under the terms of the GNU Affero General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. See [LICENSE](LICENSE).

The shade data subset in `data/sources/the-pudding/` is © 2019 The Pudding under the MIT licence.
