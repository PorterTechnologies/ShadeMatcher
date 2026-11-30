# ShadeMatcher data sources

Every shade colour in ShadeMatcher comes from one source, recorded below with its licence. ShadeMatcher does not scrape any retailer or brand site.

## The Pudding, "The Naked Truth" (2021)

- **What:** `foundation-names/allShades.csv`, 6,816 foundation shades from 107 brands, published with the essay [The Naked Truth](https://pudding.cool/2021/03/foundation-names).
- **Where:** https://github.com/the-pudding/data/tree/master/foundation-names (commit `381c59b1f076e68d29c79542e5b3658713f63828`)
- **Licence:** MIT, Copyright (c) 2019 The Pudding. The full licence is in [`data/sources/the-pudding/LICENSE`](data/sources/the-pudding/LICENSE).
- **How The Pudding made it:** shade lists from Sephora's and Ulta's US websites, collected on January 11 and 18, 2021. Each shade's colour is the most common colour in the retailer's swatch image.
- **What ShadeMatcher keeps:** brand, product, the shade's label and description, and the swatch colour, for the 20 lines below. Retailer URLs and image links are dropped, because product photos aren't ours to reuse. The subset is in [`data/sources/the-pudding/foundation-subset.csv`](data/sources/the-pudding/foundation-subset.csv).

### What that means for accuracy

- The colours are from product photos, not measurements, so lighting and photography differ between brands. A ΔE2000 under 4 is a good shortlist, not a guarantee.
- The data is from January 2021. Brands have since added, renamed and dropped shades.
- [`tools/build_seed.py`](tools/build_seed.py) drops swatches that are white or grey, or whose colour the retailer reused for several shades in one line (a placeholder image). It then evens out each line's lightness against the brand's own light-to-dark numbering, keeping each shade's hue. Every shade in [`data/shades.json`](data/shades.json) records its original colour (`source_hex`) and how far its lightness was moved (`adjusted`, in L* units).

## Lines in the database

| Brand | Product | Shades | With usable colour |
| --- | --- | ---: | ---: |
| Maybelline | Fit Me Matte + Poreless | 40 | 39 |
| L'Oréal | Infallible Fresh Wear 24HR | 40 | 40 |
| NYX | Can't Stop Won't Stop | 39 | 39 |
| CoverGirl | TruBlend Matte Made | 36 | 36 |
| Milani | Screen Queen | 45 | 44 |
| e.l.f. | Flawless Finish | 26 | 26 |
| Fenty Beauty | Pro Filt'r Soft Matte Longwear | 50 | 50 |
| Fenty Beauty | Pro Filt'r Hydrating Longwear | 50 | 50 |
| Estée Lauder | Double Wear Stay-in-Place | 56 | 54 |
| MAC | Studio Fix Fluid SPF 15 | 63 | 61 |
| NARS | Natural Radiant Longwear | 34 | 32 |
| Rare Beauty | Liquid Touch Weightless | 48 | 46 |
| Too Faced | Born This Way | 35 | 35 |
| Tarte | Face Tape | 49 | 49 |
| Clinique | Even Better Makeup SPF 15 | 55 | 53 |
| Huda Beauty | #FauxFilter Full Coverage Matte | 30 | 30 |
| Make Up For Ever | Ultra HD Invisible Cover | 50 | 50 |
| IT Cosmetics | Your Skin But Better | 40 | 40 |
| Charlotte Tilbury | Airbrush Flawless Longwear | 44 | 42 |
| Juvia's Place | I Am Magic | 42 | 40 |

Brand and product names belong to their owners. ShadeMatcher is not affiliated with any of them.

## Adding data

New data needs a source whose terms allow reuse, recorded in this file and in the `sources` list of `data/shades.json`. Measured swatches (a colorimeter reading of a swatch on a white card) are the best kind and are welcome. Don't add data scraped from retailer or brand sites whose terms forbid it.
