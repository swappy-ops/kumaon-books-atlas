# Kumaon Books — Geotagged Places and Trivia

**Live map:** https://swappy-ops.github.io/kumaon-books-atlas/

Every geographical point and trivia excerpt in this folder is derived from the local `Kumaon Books` corpus and geotagged against the published **Uttarakhand Atlas** data release. No coordinate was invented, interpolated, or substituted with a district headquarters.

## Open the map

`geo/kumaon-geotag-map.html` is a self-contained offline map (inline OSM/ODbL boundaries, no CDN, no tiles). Always-on floating labels name the mapped places and treks and stay a constant screen size through zoom; hovering any point opens a floating card, and clicking opens a movable detail card (drag its `DRAG TO MOVE` bar) with coordinates and cited book excerpts.

## Treks layer and difficulty ranking

22 treks are plotted as triangles on a dedicated toggleable layer, ranked 1-4 from the atlas's own `typical_duration`, `distance`, `safety_requirements` and `notes`:

- **R1 EASY**: half-day or <5 km village/forest/well-marked walks (Binsar Zero Point, Kasar Devi Ridge, Khirsu, Abbott Mount, Gularbhoj, Lansdowne Tip-n-Top, Purnagiri temple trek).
- **R2 MODERATE**: day walks with altitude or ridge exposure (Khaliya Top, Chopta-Tungnath, Dayara Bugyal, Kuari Pass).
- **R3 HARD**: multi-day or high-altitude/step routes (Gaurikund-Kedarnath, Pindari Glacier, Milam Glacier, Sunderdhunga Valley, Valley of Flowers, Gangotri-Gomukh, Har Ki Dun).
- **R4 EXPEDITION**: technical mountaineering objectives with permits and support crew (Nanda Devi Sanctuary, Panwali Dwar & Maiktoli, Nanda Devi East & Panchachuli, NIM Uttarkashi).

Every trek coordinate comes from a verified atlas point. Where that point is a trailhead, base village or protected-area centroid rather than the summit/pass/glacier itself, `geotag_basis` states so; 5 historical treks with no verified atlas coordinate stay blank in `treks-blank-coordinates.csv`.

## Measured coverage

- Corpus: **5,757 text pages / 11,877,516 characters** across **17 readable sources** (PDFs, OCR page ZIPs, loose OCR text).
- Atlas verified point locations: **133**; **63** of them are cited in the books.
- Page-level place mentions tied to atlas coordinates: **1,962** across **80** distinct matched names (including historical spellings `Dehra Dun`, `Dehra Doon`, `Naini Tal`, `Hardwar`, `Mussooree`).
- Trivia excerpts: **379** total = **140** attached to verified atlas points + **239** attached to named historical places with deliberately blank coordinates.
- Unmatched geographical names (historical register + pattern extraction): **139**, all with blank coordinates.
- Atlas entities with blank or unverified coordinates preserved untouched: **89** (`715` canonical name aliases in the gazetteer).

## Files

| File | Contents |
| --- | --- |
| `geo/kumaon-geotag-map.html` | Self-contained interactive map with boundaries, point filters, trivia panel and blank-coordinate ledger |
| `geo/geotagged-points.csv` | All verified atlas point locations, atlas IDs, representative names, corpus mention counts, best trivia |
| `geo/geotagged-points.geojson` | Same points as WGS84 GeoJSON with up to 6 trivia excerpts per feature |
| `geo/treks.csv`, `geo/treks.json`, `geo/treks.geojson` | 22 difficulty-ranked treks with duration, distance, geotag basis, book mentions, evidence and trivia |
| `geo/treks-blank-coordinates.csv` | Historical treks with no verified atlas coordinate, deliberately blank |
| `geo/place-mentions.csv` | Every matched name/alias tied to its canonical atlas point, page mention count, distinct books, best excerpt |
| `geo/trivia.csv` | Every selected trivia excerpt with place, coordinates (blank where unverified), book, source file, page, exact quote, score |
| `geo/unmatched-geography.csv` | Historical places, rivers, peaks, passes, glaciers, regions and pattern-extracted feature names with no verified atlas coordinate |
| `geo/atlas-blank-coordinates.csv` | Atlas records whose coordinates are blank or `UNVERIFIED` (district HQs), carried forward unchanged |
| `geo/gazetteer.json` | Verified point register, alias-to-point resolution with all candidate points, blank entities |
| `geo/corpus.jsonl` | Page-level extracted text used for matching (one JSON object per page) |
| `geo/atlas/` | Downloaded canonical bundle, manifest and OSM boundaries |
| `scripts/` | Reproducible pipeline: `extract_corpus.py`, `build_gazetteer.py`, `map_points.py`, `build_treks.py`, `build_map.py`, `build_readme.py`, `validate.py`, `historical-places.json` |

## Most-cited geotagged places

| Matched name | Geotag (lat, lon) | Atlas layer | Page mentions | Distinct books |
| --- | --- | --- | ---: | ---: |
| almora | 29.601699, 79.663264 | activities | 598 | 12 |
| naini tal | 29.3891, 79.4544 | events | 178 | 9 |
| dehra dun | 30.3255646, 78.0436813 | activities | 129 | 7 |
| binsar | 29.70017, 79.74976 | activities | 93 | 7 |
| askot | 29.92936, 80.43495 | protected_areas | 78 | 9 |
| ranikhet | 29.631298, 79.434414 | activities | 72 | 10 |
| corbett | 29.558632, 78.879361 | protected_areas | 70 | 4 |
| nainital | 29.3891, 79.4544 | events | 47 | 5 |
| dehra doon | 30.3255646, 78.0436813 | activities | 43 | 2 |
| pithoragarh | 29.5859, 80.2152 | events | 43 | 5 |
| nanda devi | 30.42, 79.85 | protected_areas | 40 | 5 |
| bageshwar | 29.809276, 79.781266 | activities | 38 | 5 |

## Method

1. **Corpus extraction** (`scripts/extract_corpus.py`): PDF text layers via PyMuPDF, OCR page text from Anna's Archive ZIPs and the extracted `04 Nature and Botany/319510002276707/` folder; one record per page with source path and page number.
2. **Gazetteer construction** (`scripts/build_gazetteer.py`): verified WGS84 points from `activities`, `protected_areas`, `facilities`, `events` and `safari_zones` (zone points inherit their parent protected-area centroid, flagged `INHERITED_PARENT_PA`). Identical coordinates are merged into one point with all source IDs. Name aliases come from settlement, tehsil, district, official names, alternate names, venue, location and zone fields; generic words are excluded. Where one name maps to several points (e.g. `Dehradun`, 29 candidate points), the canonical representative is the exact-name point closest to the median of candidates, and all candidates remain in `gazetteer.json` for audit. Historical spellings used in the books are mapped to the same verified representatives.
3. **Matching and trivia** (`scripts/map_points.py`): longest-first word-boundary regex over all pages. One mention per name per page. Context windows expand to sentence boundaries and are scored for dates, measurements and geographic/historical fact words; OCR noise is penalized. Up to 12 diverse-source excerpts per geotagged point and 8 per unmatched historical place are kept in `trivia.csv`.
4. **Unmatched geography**: a curated historical register (`scripts/historical-places.json`) plus pattern extraction for `Peak/River/Valley/Pass/Lake/Temple/Fort/...` names. Anything absent from the atlas keeps blank coordinates and status `NO_VERIFIED_COORDINATE_IN_ATLAS`. District HQ points from the atlas are marked `UNVERIFIED` upstream, so they are excluded from geotags and listed in `atlas-blank-coordinates.csv`.
5. **Map and report** (`scripts/build_map.py`, `scripts/build_readme.py`): inline OSM state/district SVG geometry using the atlas projection (`x = 26 + (lon - 77.5) * 104.5`, `y = 26 + (31.5 - lat) * 117.333…`, viewBox `470×580`), with the atlas site's paper-dossier palette.

## Source data and licensing

- Canonical endpoint: `https://swappy-ops.github.io/uttarakhand-atlas/data/uttarakhand-atlas.json` (bundle version 1.0, generated `2026-12-30T03:06:05+00:00`, source commit `29fa09f`).
- Local copy SHA-256: `b8b70e90d03d8b7387efdbba0f2a27a4c15a91c555c06526139bf6ae4f311b87`. Manifest SHA-256: `96adf0e709b9f8283cec08aac685f211585a8f9e02c2cc3667464cf00402a81d`. The two differ only because the manifest was hashed over CRLF line endings while GitHub Pages serves LF (466,734 vs 458,494 bytes); parsed JSON content and counts match.
- Manifest: `https://swappy-ops.github.io/uttarakhand-atlas/data/index.json`; boundaries: `https://swappy-ops.github.io/uttarakhand-atlas/data/boundaries.json` (local SHA-256 `85024a571d84e3ed8d67476f936085e8dc5b00c68e4ef1852a0a56ba7348eb2e`, matches manifest).
- Dataset: CC BY 4.0 · `Uttarakhand Atlas (swappy-ops/uttarakhand-atlas), CC BY 4.0`.
- Boundary geometry: Boundary geometry OpenStreetMap contributors, ODbL (https://www.openstreetmap.org/copyright).
- Atlas notice: Research dataset, not an official guide. Blank coordinates are deliberate; no coordinate was invented, interpolated or substituted with a district HQ. Verify operational status and dates with the cited source before relying on them.

## Corpus limitations

- Two large scanned PDFs in `01 History and Administration` (`British Administration in Kumaon Himalayas`, 261 pages; `British Kumaon: the law of the extra-regulation tracts`, 234 pages) have no text layer and were not OCR'd.
- Two proprietary ebook containers (`Life and Work in Benares and Kumaon, 1839-1877` `.mobi`; `The Temple Tiger and More Man-eaters of Kumaon` `.azw3`) were not parsed; no ebook conversion tool is installed.
- OCR spelling varies (`Dehra Dun`/`Dehradun`, `Naini Tal`/`Nainital`, `Kumaun`/`Kumaon`, `Gurhwal`/`Garhwal`). Historical aliases cover the main variants; residual OCR errors can hide mentions.
- Trivia excerpts are machine-selected quotations with source and page citations, not a curated fact-check. Verify dates and claims against the cited book and the atlas's own source register before relying on them.
