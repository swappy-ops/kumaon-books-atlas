"""Verify outputs against the corpus, the atlas manifest and the HTML payload."""
import csv
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.join(ROOT, "geo")


def rows(name):
    with open(os.path.join(GEO, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    manifest = json.load(open(os.path.join(GEO, "atlas", "index.json"), encoding="utf-8"))
    bundle = json.load(open(os.path.join(GEO, "atlas", "uttarakhand-atlas.json"), encoding="utf-8"))
    assert sha(os.path.join(GEO, "atlas", "boundaries.json")) == manifest["geometry"]["sha256"]
    assert bundle["generated"] == manifest["generated"]
    assert bundle["source_commit"] == manifest["source_commit"]
    man_counts = {k.replace("-", "_"): v for k, v in manifest["counts"].items()}
    for k, v in bundle["counts"].items():
        assert man_counts[k] == v, f"count mismatch for {k}"

    pts = rows("geotagged-points.csv")
    mentions = rows("place-mentions.csv")
    trivia = rows("trivia.csv")
    unmatched = rows("unmatched-geography.csv")
    blanks = rows("atlas-blank-coordinates.csv")
    gj = json.load(open(os.path.join(GEO, "geotagged-points.geojson"), encoding="utf-8"))
    assert len(gj["features"]) == len(pts)

    for r in pts:
        lat, lon = float(r["latitude"]), float(r["longitude"])
        assert 27.0 <= lat <= 31.5 and 77.5 <= lon <= 81.5, r["point_key"]
    for r in unmatched + blanks:
        assert r["latitude"] == "" and r["longitude"] == "", "blank coordinate was filled"

    # Verify every trivia quote appears on its cited page
    pages = {}
    for line in open(os.path.join(GEO, "corpus.jsonl"), encoding="utf-8"):
        rec = json.loads(line)
        pages[(rec["source"], rec["page"])] = rec["text"]
    missing = []
    for t in trivia:
        page = pages.get((t["source_file"], int(t["page"])), "")
        if t["trivia_excerpt"] not in page:
            # whitespace-normalized fallback
            if re.sub(r"\s+", " ", t["trivia_excerpt"]) not in re.sub(r"\s+", " ", page):
                missing.append((t["place"], t["source_file"], t["page"]))
    assert not missing, f"{len(missing)} trivia quotes not found on cited page: {missing[:3]}"

    html = open(os.path.join(GEO, "kumaon-geotag-map.html"), encoding="utf-8").read()
    m = re.search(r"const DATA = (\{.*?\});\nconst X0=", html, re.S)
    assert m, "HTML payload not found"
    payload = json.loads(m.group(1))
    assert 0 < len(payload["points"]) <= len(pts)  # near-identical atlas points are clustered into one marker
    assert payload["boundary"]["state"]["name"] == "Uttarakhand"

    print("VALIDATED", {
        "geotagged_points": len(pts), "place_mentions": len(mentions),
        "trivia_excerpts": len(trivia), "unmatched": len(unmatched),
        "blank_entities": len(blanks), "corpus_pages": len(pages),
        "boundary_sha256": sha(os.path.join(GEO, "atlas", "boundaries.json"))[:12],
    })


if __name__ == "__main__":
    main()
