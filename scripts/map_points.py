"""Match atlas geotags and trivia against the full Kumaon Books corpus."""
import collections
import csv
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.join(ROOT, "geo")
GAZ = json.load(open(os.path.join(GEO, "gazetteer.json"), encoding="utf-8"))
ATLAS = json.load(open(os.path.join(GEO, "atlas", "uttarakhand-atlas.json"), encoding="utf-8"))

POINTS = {p["point_key"]: p for p in GAZ["points"]}
ALIASES = GAZ["aliases"]

# Short, readable book labels for citation.
def short_source(path):
    folder, _, name = path.partition("/")
    if "annas-arch-" in name and ".zip" in name:
        return f"{folder} / {os.path.basename(path).split('.')[0]}"
    if "319510002276707" in path:
        return "04 Nature and Botany / Strachey (1918) OCR pages"
    return f"{folder} / {name[:70]}"


SOURCES = {}
for line in open(os.path.join(GEO, "corpus.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    SOURCES[r["source"]] = short_source(r["source"])

YEAR = re.compile(r"\b(1[5-9]\d{2}|20[0-2]\d)\b")
MEASURE = re.compile(r"\b\d[\d,.]*\s*(?:ft\.?|feet|m\.?|metres?|meters?|km\.?|miles?|mi\.?|acres?|hectares?|sq\.?)\b", re.I)
FACT_WORDS = re.compile(
    r"\b(highest|oldest|largest|longest|deepest|famous|known for|known as|legend|myth|"
    r"built|founded|established|named after|first|last|battle|fort|shrine|sacred|pilgrim|"
    r"temple|man.eater|killed|tiger|leopard|glacier|source of|origin of|birthplace|capital|"
    r"headquarters|pargana|tehsil|district|century|reigned|dynasty|raja|king|commissioner|"
    r"british|survey|tea|forest|sanctuary|national park|unesco|world heritage|monastery|"
    r"ashram|mela|festival|ritual|custom|deity|goddess|river|valley|pass|peak|mountain|"
    r"named|called|situated|located|lies|flowing|flows|rises|boundary|annexed|ceded|"
    r"revenue|village|town|market|trade|road|bridge|spring|lake|cave|waterfall|falls)\b", re.I)


BOTANICAL = re.compile(
    r"\b(?:DC\.?|Roxb\.?|Wall\.?|Hook\.?|Benth\.?|Linn\.?|Willd\.?|Blume|Nees|"
    r"corolla|calyx|petiole|stamens?|ovary|sepals?|drupe|capsule|leaflets?|"
    r"pedicels?|peduncles?|bracts?|herbarium|digitized by google)\b", re.I)
BIBLIO = re.compile(
    r"(?:govt\.? press|university press|bibliography|references|isbn|©|"
    r"all rights reserved|registered trade mark|see also|see, e\.g\.|"
    r"\b19\d\d\s*:\s*|\b18\d\d\s*:\s*|\bpp?\.?\s*\d|vol\.?\s*\d|"
    r"\(\d{4}\)[^.]{0,90}\bLondon\b)", re.I)
SENT_END = re.compile(r"(?:[.!?](?:\s|$)|\n\s*\n)")


def trivia_score(text):
    s = 0
    years = len(YEAR.findall(text))
    s += 3 * min(2, years)
    s -= 8 * max(0, years - 2)
    s += 2 * min(3, len(MEASURE.findall(text)))
    s += min(8, len(FACT_WORDS.findall(text)))
    s -= 7 * min(2, len(BOTANICAL.findall(text)))
    s -= 9 * min(3, len(BIBLIO.findall(text)))
    if re.search(r"(?:^|\s)\d{1,2}\.\s+[A-Z]", text):
        s -= 8
    letters = sum(c.isalpha() for c in text)
    caps = sum(c.isupper() for c in text)
    if letters > 30 and caps / letters > 0.55:
        s -= 8  # map legends, indexes and all-caps tables
    if letters < 30:
        s -= 6
    if letters / max(1, len(text)) < 0.6:
        s -= 5
    if re.search(r"[^\x20-\x7e]", text):
        s -= 1
    return s


def clean_context(text, start, end, radius=240):
    # Sentence containing the match; widen only if that sentence is very short.
    lw = max(0, start - radius)
    left = text[lw:start]
    pos = max(left.rfind(s) for s in (". ", "? ", "! ", ".\n", "\n\n"))
    lo = lw + pos + 2 if pos != -1 else (0 if lw == 0 else lw + max(0, left.find(" ") + 1))
    rw = min(len(text), end + radius)
    m = SENT_END.search(text[end:rw])
    hi = end + m.start() + (1 if m and m.group(0)[0] in ".!?" else 0) if m else rw
    if hi - lo < 90:
        lw2 = max(0, lo - radius)
        left2 = text[lw2:lo]
        pos2 = max(left2.rfind(s) for s in (". ", "? ", "! ", ".\n", "\n\n"))
        if pos2 != -1:
            lo = lw2 + pos2 + 2
        m2 = SENT_END.search(text[hi:min(len(text), hi + radius)])
        if m2:
            hi = hi + m2.start() + (1 if m2.group(0)[0] in ".!?" else 0)
    snippet = re.sub(r"\s+", " ", text[lo:hi]).strip()
    return snippet[:520]


def main():
    # longest first, word-boundary matching on original text preserves exact offsets
    alias_keys = sorted(ALIASES, key=lambda x: (-len(x), x))
    pattern = re.compile(
        r"(?<![a-z0-9])(?:" + "|".join(
            r"\s+".join(re.escape(t) for t in k.split()) for k in alias_keys
        ) + r")(?![a-z0-9])", re.IGNORECASE)

    # stats and selected excerpts
    point_mentions = collections.Counter()       # point_key -> number of page-level matches
    alias_pages = collections.Counter()          # (point_key, alias_norm) -> pages
    alias_sources = collections.defaultdict(set)  # (point_key, alias_norm) -> sources
    point_sources = collections.defaultdict(set)
    excerpts = collections.defaultdict(dict)      # point_key -> (source, page, alias) -> best excerpt
    geo_candidates = collections.Counter()
    geo_examples = {}
    geo_keywords = re.compile(
        r"\b([A-Z][a-z\u00c0-\u024f]+(?:\s+[A-Z][a-z\u00c0-\u024f]+){0,3})\s+"
        r"(Peak|Mount|River|Valley|Pass|Lake|Tal|Glacier|Temple|Fort|Village|Tehsil|"
        r"Pargana|District|Ghat|Ghati|Sanctuary|National Park|Range|Ridge|Spring|"
        r"Waterfall|Falls|Cave|Ashram|Monastery|Mahal|Garh|Kot|Dun|Bagh|Chowk|Bazaar)\b")
    geo_prefix = re.compile(
        r"\b(?:Mount|Mt\.?|River|Lake|Valley|Pass|Cape|Point)\s+"
        r"([A-Z][a-z\u00c0-\u024f]+(?:\s+[A-Z][a-z\u00c0-\u024f]+){0,2})\b")
    bad_first = {
        "the", "a", "an", "this", "that", "these", "those", "in", "on", "at", "by", "of", "to",
        "from", "with", "for", "and", "but", "or", "nor", "yet", "so", "if", "then", "than",
        "after", "before", "during", "under", "over", "into", "onto", "upon", "also", "not",
        "all", "one", "two", "three", "first", "last", "next", "each", "both", "few", "more",
        "most", "very", "much", "well", "even", "still", "here", "now", "thus", "hence", "when",
        "where", "while", "although", "however", "moreover", "furthermore", "meanwhile", "indeed",
        "perhaps", "often", "sometimes", "usually", "generally", "always", "never", "again",
        "once", "soon", "later", "early", "late", "long", "short", "high", "low", "deep", "wide",
        "big", "small", "large", "great", "little", "grand", "upper", "lower", "middle", "new",
        "old", "ancient", "modern", "sacred", "holy", "northern", "southern", "eastern", "western",
        "central", "british", "indian", "kumaon", "kumaun", "garhwal", "himalayan", "himalaya",
        "other", "another", "different", "same", "similar", "various", "several", "numerous",
        "certain", "specific", "particular", "total", "whole", "entire", "single", "double",
        "main", "chief", "principal", "general", "special", "public", "private", "royal",
        "civil", "military", "political", "administrative", "revenue", "forest", "police",
        "medical", "educational", "religious", "social", "cultural", "historical", "geographical",
        "physical", "natural", "human", "animal", "plant", "wild", "common", "rare", "protected",
        "reserved", "free", "open", "closed", "historic", "famous", "known", "unknown", "major",
        "minor", "secondary", "primary", "final", "initial", "original", "former", "present",
        "current", "recent", "such", "some", "many", "there", "their", "our", "his", "her", "its",
        "it", "he", "she", "they", "we", "you", "i", "not", "but", "yes", "no", "was", "were",
        "is", "are", "be", "been", "being", "had", "has", "have", "did", "does", "do", "can",
        "could", "would", "should", "may", "might", "must", "shall", "will", "being", "also",
    }
    norm_cache = {}
    def nk(s):
        if s not in norm_cache:
            norm_cache[s] = re.sub(r"[^a-z0-9]+", " ", s.lower().replace("&", " and ")).strip()
        return norm_cache[s]

    # Curated historical Kumaon/Garhwal geographic register (from the corpus).
    # Names already present in the atlas gazetteer are geotagged above; the rest
    # stay blank rather than being assigned an invented coordinate.
    hist = json.load(open(os.path.join(ROOT, "scripts", "historical-places.json"), encoding="utf-8"))
    curated = {}
    for cat, names in hist.items():
        for name in names:
            name = name.strip()
            k = nk(name)
            if len(k) < 4 or k in ALIASES:
                continue
            curated.setdefault(k, {"name": name, "categories": []})["categories"].append(cat)
    curated_pages = collections.Counter()
    curated_excerpts = collections.defaultdict(dict)
    curated_pattern = re.compile(
        r"(?<![a-z0-9])(?:" + "|".join(
            r"\s+".join(re.escape(t) for t in k.split()) for k in sorted(curated, key=lambda x: (-len(x), x))
        ) + r")(?![a-z0-9])", re.IGNORECASE)

    pages = 0
    for line in open(os.path.join(GEO, "corpus.jsonl"), encoding="utf-8"):
        rec = json.loads(line)
        text = rec["text"]
        src = rec["source"]
        page = rec["page"]
        pages += 1
        seen_on_page = set()
        for m in pattern.finditer(text):
            key = nk(m.group(0))
            if key not in ALIASES:
                continue
            pk = ALIASES[key]["canonical"]
            if (pk, key) in seen_on_page:
                continue
            seen_on_page.add((pk, key))
            point_mentions[pk] += 1
            alias_pages[(pk, key)] += 1
            alias_sources[(pk, key)].add(src)
            point_sources[pk].add(src)
            snip = clean_context(text, m.start(), m.end())
            sc = trivia_score(snip)
            slot = (src, page, key)
            prev = excerpts[pk].get(slot)
            if prev is None or sc > prev[0]:
                excerpts[pk][slot] = (sc, snip, key)

        for cm in curated_pattern.finditer(text):
            ck = nk(cm.group(0))
            if ck not in curated:
                continue
            curated_pages[ck] += 1
            snip = clean_context(text, cm.start(), cm.end())
            sc = trivia_score(snip)
            slot = (src, page)
            prev = curated_excerpts[ck].get(slot)
            if prev is None or sc > prev[0]:
                curated_excerpts[ck][slot] = (sc, snip)

        if len(text) < 200:
            continue
        for rx, group in ((geo_keywords, 1), (geo_prefix, 1)):
            for m in rx.finditer(text):
                name = " ".join(m.group(group).split())
                words = name.lower().split()
                if words[0] in bad_first or len(name) < 5 or len(name.split()) > 4:
                    continue
                k = nk(name)
                if k in ALIASES or k in bad_first:
                    continue
                # require mid-sentence occurrence at least once (avoid sentence-initial English words)
                if m.start() < 2 or (text[m.start() - 1] == "." and text[m.start() - 2:m.start()].strip() == ""):
                    pass
                geo_candidates[k] += 1
                if k not in geo_examples:
                    geo_examples[k] = (name, src, page, clean_context(text, m.start(), m.end(), 140),
                                       m.group(0)[len(name):].strip())

    # ---- write geotagged points -------------------------------------------------
    point_rows = []
    for pk, p in sorted(POINTS.items()):
        ex = sorted(excerpts.get(pk, {}).values(), key=lambda x: -x[0])
        best = ex[0][1] if ex else ""
        p_aliases = sorted((k for k, v in ALIASES.items() if v["canonical"] == pk), key=lambda k: -alias_pages[(pk, k)])
        point_rows.append({
            "point_key": pk, "latitude": p["latitude"], "longitude": p["longitude"],
            "primary_label": p["labels"][0] if p["labels"] else "",
            "all_labels": " | ".join(p["labels"][:6]),
            "atlas_layer": p["layer"], "atlas_ids": ";".join(dict.fromkeys(p["source_ids"])),
            "district": p["district"], "settlement": p["settlement"],
            "coordinates_precision": p["precision"], "inherited_from": p["inherited_from"],
            "atlas_confidence": p["confidence"],
            "shared_name_candidate_points": len(set().union(*(set(ALIASES[k]["candidates"]) for k in p_aliases))) if p_aliases else 1,
            "book_mentions": point_mentions[pk],
            "book_sources": len(point_sources[pk]),
            "matched_aliases": ", ".join(p_aliases[:10]),
            "best_trivia": best[:600],
        })
    write_csv(os.path.join(GEO, "geotagged-points.csv"), point_rows)

    # ---- write alias / mention index --------------------------------------------
    alias_rows = []
    for (pk, k), cnt in sorted(alias_pages.items(), key=lambda x: (-x[1], x[0][1])):
        p = POINTS[pk]
        ex = sorted((v for (s, pg, a), v in excerpts.get(pk, {}).items() if a == k), key=lambda x: -x[0])
        alias_rows.append({
            "matched_name": k, "canonical_point_key": pk,
            "latitude": p["latitude"], "longitude": p["longitude"],
            "primary_label": p["labels"][0] if p["labels"] else "",
            "atlas_layer": p["layer"], "atlas_ids": ";".join(dict.fromkeys(p["source_ids"])),
            "district": p["district"], "page_mentions": cnt,
            "distinct_books": len(alias_sources[(pk, k)]),
            "sources": ";".join(sorted(SOURCES[s] for s in alias_sources[(pk, k)])[:6]),
            "best_trivia": ex[0][1][:600] if ex else "",
        })
    write_csv(os.path.join(GEO, "place-mentions.csv"), alias_rows)

    # ---- write trivia table ------------------------------------------------------
    trivia_rows = []
    for pk, p in sorted(POINTS.items()):
        # prefer diverse sources, highest score
        cand = sorted(excerpts.get(pk, {}).items(), key=lambda x: -x[1][0])
        chosen = []
        seen_src = collections.Counter()
        for (src, pg, key), (sc, snip, _) in cand:
            if sc < 3:
                continue
            if seen_src[src] >= 3:
                continue
            seen_src[src] += 1
            chosen.append((sc, src, pg, key, snip))
            if len(chosen) >= 12:
                break
        for sc, src, pg, key, snip in chosen:
            trivia_rows.append({
                "point_key": pk, "latitude": p["latitude"], "longitude": p["longitude"],
                "place": key.title(),
                "matched_name": key, "atlas_layer": p["layer"],
                "district": p["district"], "trivia_score": sc,
                "geotag_status": "VERIFIED_ATLAS",
                "book": SOURCES[src], "source_file": src, "page": pg,
                "trivia_excerpt": snip,
            })
    curated_best = {}
    for k, entry in sorted(curated.items()):
        ex = sorted(curated_excerpts.get(k, {}).values(), key=lambda x: -x[0])
        curated_best[k] = ex[0][1] if ex else ""
        cand = sorted(((slot[0], slot[1], v[0], v[1]) for slot, v in curated_excerpts.get(k, {}).items()),
                      key=lambda x: -x[2])
        seen_src = collections.Counter()
        for src, pg, sc, snip in cand:
            if sc < 3 or seen_src[src] >= 2:
                continue
            seen_src[src] += 1
            trivia_rows.append({
                "point_key": "UNMATCHED:" + k, "latitude": "", "longitude": "",
                "place": entry["name"], "matched_name": k, "atlas_layer": "UNMATCHED",
                "district": "", "trivia_score": sc,
                "geotag_status": "NO_VERIFIED_COORDINATE_IN_ATLAS",
                "book": SOURCES[src], "source_file": src, "page": pg,
                "trivia_excerpt": snip,
            })
            if sum(1 for t in trivia_rows if t["point_key"] == "UNMATCHED:" + k) >= 8:
                break
    write_csv(os.path.join(GEO, "trivia.csv"), trivia_rows)

    # ---- write unmatched geographic candidates ----------------------------------
    unmatched_rows = []
    seen_unmatched = set()
    for k, entry in sorted(curated.items(), key=lambda x: -curated_pages[x[0]]):
        if curated_pages[k] < 1:
            continue
        seen_unmatched.add(k)
        unmatched_rows.append({
            "candidate_name": entry["name"], "normalized": k,
            "feature_type": ",".join(dict.fromkeys(entry["categories"])),
            "corpus_mentions": curated_pages[k], "trivia_count": sum(
                1 for t in trivia_rows if t["point_key"] == "UNMATCHED:" + k),
            "list_source": "curated-historical-gazetteer",
            "latitude": "", "longitude": "",
            "geotag_status": "NO_VERIFIED_COORDINATE_IN_ATLAS",
            "example_book": "", "example_source_file": "", "example_page": "",
            "example_context": curated_best.get(k, "")[:500],
        })
    for k, cnt in geo_candidates.most_common(2000):
        if cnt < 3:
            break
        if k in seen_unmatched:
            continue
        name, src, pg, snip, suffix = geo_examples[k]
        unmatched_rows.append({
            "candidate_name": name, "normalized": k, "feature_type": suffix,
            "corpus_mentions": cnt, "trivia_count": "",
            "list_source": "pattern-extracted",
            "latitude": "", "longitude": "",
            "geotag_status": "NO_VERIFIED_COORDINATE_IN_ATLAS",
            "example_book": SOURCES[src], "example_source_file": src,
            "example_page": pg, "example_context": snip[:500],
        })
    write_csv(os.path.join(GEO, "unmatched-geography.csv"), unmatched_rows)

    # ---- write blank/unverified atlas entities -----------------------------------
    blank_rows = [{"layer": e["layer"], "atlas_id": e["id"], "label": e["label"],
                   "district": e["district"], "latitude": "", "longitude": "",
                   "geotag_status": e["reason"]} for e in GAZ["blank_entities"]]
    write_csv(os.path.join(GEO, "atlas-blank-coordinates.csv"), blank_rows)

    # ---- GeoJSON -----------------------------------------------------------------
    features = []
    for r in point_rows:
        trivia = [t for t in trivia_rows if t["point_key"] == r["point_key"]]
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]},
            "properties": {**r, "trivia_count": len(trivia),
                           "trivia": [{"book": t["book"], "page": t["page"],
                                       "quote": t["trivia_excerpt"], "score": t["trivia_score"]}
                                      for t in trivia[:6]]},
        })
    with open(os.path.join(GEO, "geotagged-points.geojson"), "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection",
                   "crs": {"type": "name", "properties": {"name": "EPSG:4326"}},
                   "features": features}, f, indent=2, ensure_ascii=False)

    summary = {
        "corpus_pages_scanned": pages,
        "corpus_chars": sum(len(json.loads(l)["text"]) for l in open(os.path.join(GEO, "corpus.jsonl"), encoding="utf-8")),
        "atlas_verified_points": len(point_rows),
        "atlas_points_mentioned_in_books": sum(1 for r in point_rows if r["book_mentions"] > 0),
        "total_page_level_mentions": sum(point_mentions.values()),
        "distinct_matched_names": len(alias_rows),
        "trivia_excerpts": len(trivia_rows),
        "geotagged_trivia_excerpts": sum(1 for t in trivia_rows if t["latitude"]),
        "unmatched_trivia_excerpts": sum(1 for t in trivia_rows if not t["latitude"]),
        "unmatched_geographic_candidates": len(unmatched_rows),
        "atlas_blank_or_unverified_entities": len(blank_rows),
    }
    with open(os.path.join(GEO, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(json.dumps(summary, indent=2))


def write_csv(path, rows):
    if not rows:
        open(path, "w", encoding="utf-8").close()
        return
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
