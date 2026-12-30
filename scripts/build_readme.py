"""Generate the methodology and provenance README from measured outputs."""
import csv
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.join(ROOT, "geo")
s = json.load(open(os.path.join(GEO, "summary.json"), encoding="utf-8"))
stats = json.load(open(os.path.join(GEO, "corpus-stats.json"), encoding="utf-8"))
gaz = json.load(open(os.path.join(GEO, "gazetteer.json"), encoding="utf-8"))


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def rows(name):
    with open(os.path.join(GEO, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


pts = rows("geotagged-points.csv")
mentions = rows("place-mentions.csv")
trivia = rows("trivia.csv")
unmatched = rows("unmatched-geography.csv")
blanks = rows("atlas-blank-coordinates.csv")

top_places = sorted((r for r in mentions if r["page_mentions"]), key=lambda r: -int(r["page_mentions"]))[:12]

manifest = json.load(open(os.path.join(GEO, "atlas", "index.json"), encoding="utf-8"))
bundle_hash = sha(os.path.join(GEO, "atlas", "uttarakhand-atlas.json"))
bounds_hash = sha(os.path.join(GEO, "atlas", "boundaries.json"))

lines = []
A = lines.append
A("# Kumaon Books — Geotagged Places and Trivia")
A("")
A("**Live map:** https://swappy-ops.github.io/kumaon-books-atlas/")
A("")
A("Every geographical point and trivia excerpt in this folder is derived from the local `Kumaon Books` corpus and geotagged against the published **Uttarakhand Atlas** data release. No coordinate was invented, interpolated, or substituted with a district headquarters.")
A("")
A("## Open the map")
A("")
A("`geo/kumaon-geotag-map.html` is a self-contained offline map (inline OSM/ODbL boundaries, no CDN, no tiles). Always-on floating labels name the mapped places and treks and stay a constant screen size through zoom; hovering any point opens a floating card, and clicking opens a movable detail card (drag its `DRAG TO MOVE` bar) with coordinates and cited book excerpts.")
A("")
A("## Treks layer and difficulty ranking")
A("")
A("22 treks are plotted as triangles on a dedicated toggleable layer, ranked 1-4 from the atlas's own `typical_duration`, `distance`, `safety_requirements` and `notes`:")
A("")
A("- **R1 EASY**: half-day or <5 km village/forest/well-marked walks (Binsar Zero Point, Kasar Devi Ridge, Khirsu, Abbott Mount, Gularbhoj, Lansdowne Tip-n-Top, Purnagiri temple trek).")
A("- **R2 MODERATE**: day walks with altitude or ridge exposure (Khaliya Top, Chopta-Tungnath, Dayara Bugyal, Kuari Pass).")
A("- **R3 HARD**: multi-day or high-altitude/step routes (Gaurikund-Kedarnath, Pindari Glacier, Milam Glacier, Sunderdhunga Valley, Valley of Flowers, Gangotri-Gomukh, Har Ki Dun).")
A("- **R4 EXPEDITION**: technical mountaineering objectives with permits and support crew (Nanda Devi Sanctuary, Panwali Dwar & Maiktoli, Nanda Devi East & Panchachuli, NIM Uttarkashi).")
A("")
A("Every trek coordinate comes from a verified atlas point. Where that point is a trailhead, base village or protected-area centroid rather than the summit/pass/glacier itself, `geotag_basis` states so; 5 historical treks with no verified atlas coordinate stay blank in `treks-blank-coordinates.csv`.")
A("")
A("## Measured coverage")
A("")
A(f"- Corpus: **{s['corpus_pages_scanned']:,} text pages / {s['corpus_chars']:,} characters** across **{len(stats)} readable sources** (PDFs, OCR page ZIPs, loose OCR text).")
A(f"- Atlas verified point locations: **{s['atlas_verified_points']}**; **{s['atlas_points_mentioned_in_books']}** of them are cited in the books.")
A(f"- Page-level place mentions tied to atlas coordinates: **{s['total_page_level_mentions']:,}** across **{s['distinct_matched_names']}** distinct matched names (including historical spellings `Dehra Dun`, `Dehra Doon`, `Naini Tal`, `Hardwar`, `Mussooree`).")
A(f"- Trivia excerpts: **{s['trivia_excerpts']}** total = **{s['geotagged_trivia_excerpts']}** attached to verified atlas points + **{s['unmatched_trivia_excerpts']}** attached to named historical places with deliberately blank coordinates.")
A(f"- Unmatched geographical names (historical register + pattern extraction): **{s['unmatched_geographic_candidates']}**, all with blank coordinates.")
A(f"- Atlas entities with blank or unverified coordinates preserved untouched: **{s['atlas_blank_or_unverified_entities']}** (`{len(gaz['aliases'])}` canonical name aliases in the gazetteer).")
A("")
A("## Files")
A("")
A("| File | Contents |")
A("| --- | --- |")
A("| `geo/kumaon-geotag-map.html` | Self-contained interactive map with boundaries, point filters, trivia panel and blank-coordinate ledger |")
A("| `geo/geotagged-points.csv` | All verified atlas point locations, atlas IDs, representative names, corpus mention counts, best trivia |")
A("| `geo/geotagged-points.geojson` | Same points as WGS84 GeoJSON with up to 6 trivia excerpts per feature |")
A("| `geo/treks.csv`, `geo/treks.json`, `geo/treks.geojson` | 22 difficulty-ranked treks with duration, distance, geotag basis, book mentions, evidence and trivia |")
A("| `geo/treks-blank-coordinates.csv` | Historical treks with no verified atlas coordinate, deliberately blank |")
A("| `geo/place-mentions.csv` | Every matched name/alias tied to its canonical atlas point, page mention count, distinct books, best excerpt |")
A("| `geo/trivia.csv` | Every selected trivia excerpt with place, coordinates (blank where unverified), book, source file, page, exact quote, score |")
A("| `geo/unmatched-geography.csv` | Historical places, rivers, peaks, passes, glaciers, regions and pattern-extracted feature names with no verified atlas coordinate |")
A("| `geo/atlas-blank-coordinates.csv` | Atlas records whose coordinates are blank or `UNVERIFIED` (district HQs), carried forward unchanged |")
A("| `geo/gazetteer.json` | Verified point register, alias-to-point resolution with all candidate points, blank entities |")
A("| `geo/corpus.jsonl` | Page-level extracted text used for matching (one JSON object per page) |")
A("| `geo/atlas/` | Downloaded canonical bundle, manifest and OSM boundaries |")
A("| `scripts/` | Reproducible pipeline: `extract_corpus.py`, `build_gazetteer.py`, `map_points.py`, `build_treks.py`, `build_map.py`, `build_readme.py`, `validate.py`, `historical-places.json` |")
A("")
A("## Most-cited geotagged places")
A("")
A("| Matched name | Geotag (lat, lon) | Atlas layer | Page mentions | Distinct books |")
A("| --- | --- | --- | ---: | ---: |")
for r in top_places:
    A(f"| {r['matched_name']} | {r['latitude']}, {r['longitude']} | {r['atlas_layer']} | {r['page_mentions']} | {r['distinct_books']} |")
A("")
A("## Method")
A("")
A("1. **Corpus extraction** (`scripts/extract_corpus.py`): PDF text layers via PyMuPDF, OCR page text from Anna's Archive ZIPs and the extracted `04 Nature and Botany/319510002276707/` folder; one record per page with source path and page number.")
A("2. **Gazetteer construction** (`scripts/build_gazetteer.py`): verified WGS84 points from `activities`, `protected_areas`, `facilities`, `events` and `safari_zones` (zone points inherit their parent protected-area centroid, flagged `INHERITED_PARENT_PA`). Identical coordinates are merged into one point with all source IDs. Name aliases come from settlement, tehsil, district, official names, alternate names, venue, location and zone fields; generic words are excluded. Where one name maps to several points (e.g. `Dehradun`, 29 candidate points), the canonical representative is the exact-name point closest to the median of candidates, and all candidates remain in `gazetteer.json` for audit. Historical spellings used in the books are mapped to the same verified representatives.")
A("3. **Matching and trivia** (`scripts/map_points.py`): longest-first word-boundary regex over all pages. One mention per name per page. Context windows expand to sentence boundaries and are scored for dates, measurements and geographic/historical fact words; OCR noise is penalized. Up to 12 diverse-source excerpts per geotagged point and 8 per unmatched historical place are kept in `trivia.csv`.")
A("4. **Unmatched geography**: a curated historical register (`scripts/historical-places.json`) plus pattern extraction for `Peak/River/Valley/Pass/Lake/Temple/Fort/...` names. Anything absent from the atlas keeps blank coordinates and status `NO_VERIFIED_COORDINATE_IN_ATLAS`. District HQ points from the atlas are marked `UNVERIFIED` upstream, so they are excluded from geotags and listed in `atlas-blank-coordinates.csv`.")
A("5. **Map and report** (`scripts/build_map.py`, `scripts/build_readme.py`): inline OSM state/district SVG geometry using the atlas projection (`x = 26 + (lon - 77.5) * 104.5`, `y = 26 + (31.5 - lat) * 117.333…`, viewBox `470×580`), with the atlas site's paper-dossier palette.")
A("")
A("## Source data and licensing")
A("")
A(f"- Canonical endpoint: `{manifest['base_url']}data/uttarakhand-atlas.json` (bundle version {manifest['version']}, generated `{manifest['generated']}`, source commit `{manifest['source_commit']}`).")
A(f"- Local copy SHA-256: `{bundle_hash}`. Manifest SHA-256: `{manifest['bundle']['sha256']}`. The two differ only because the manifest was hashed over CRLF line endings while GitHub Pages serves LF ({manifest['bundle']['bytes']:,} vs {os.path.getsize(os.path.join(GEO, 'atlas', 'uttarakhand-atlas.json')):,} bytes); parsed JSON content and counts match.")
A(f"- Manifest: `{manifest['base_url']}data/index.json`; boundaries: `{manifest['base_url']}data/boundaries.json` (local SHA-256 `{bounds_hash}`, matches manifest).")
A(f"- Dataset: {manifest['license']['identifier']} · `{manifest['license']['attribution']}`.")
A(f"- Boundary geometry: {manifest['license']['geometry_attribution']}.")
A(f"- Atlas notice: {manifest['notice']}")
A("")
A("## Corpus limitations")
A("")
A("- Two large scanned PDFs in `01 History and Administration` (`British Administration in Kumaon Himalayas`, 261 pages; `British Kumaon: the law of the extra-regulation tracts`, 234 pages) have no text layer and were not OCR'd.")
A("- Two proprietary ebook containers (`Life and Work in Benares and Kumaon, 1839-1877` `.mobi`; `The Temple Tiger and More Man-eaters of Kumaon` `.azw3`) were not parsed; no ebook conversion tool is installed.")
A("- OCR spelling varies (`Dehra Dun`/`Dehradun`, `Naini Tal`/`Nainital`, `Kumaun`/`Kumaon`, `Gurhwal`/`Garhwal`). Historical aliases cover the main variants; residual OCR errors can hide mentions.")
A("- Trivia excerpts are machine-selected quotations with source and page citations, not a curated fact-check. Verify dates and claims against the cited book and the atlas's own source register before relying on them.")
A("")

out = os.path.join(GEO, "README.md")
with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("wrote", out, len(lines), "lines")
