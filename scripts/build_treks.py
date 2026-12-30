"""Build a difficulty-ranked trek layer from verified atlas records and book trivia."""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.join(ROOT, "geo")
ATLAS = json.load(open(os.path.join(GEO, "atlas", "uttarakhand-atlas.json"), encoding="utf-8"))
ACTS = {r["activity_id"]: r for r in ATLAS["layers"]["activities"]}
PAS = {r["pa_id"]: r for r in ATLAS["layers"]["protected_areas"]}


def read(name):
    with open(os.path.join(GEO, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


MENTIONS = read("place-mentions.csv")
TRIVIA = read("trivia.csv")
UNMATCHED = read("unmatched-geography.csv")

# Difficulty rubric (documented, derived from atlas duration, distance and notes):
# 1 EASY: <= half day, village/forest/well-marked path, <5 km
# 2 MODERATE: day hike / short overnight, 5-15 km, altitude or ridge exposure
# 3 HARD: multi-day (1-10 days), >15 km or high-altitude/pass/steep terrain
# 4 EXPEDITION: mountaineering objectives, technical kit, permits, support crew
TREKS = [
    # (trek_name, difficulty, duration, distance, basis, atlas_refs, keywords, note)
    ("Binsar Zero Point walk", "EASY", "1-2 h", "2 km one way", "exact activity site",
     ["activities:ACT-ALM-LAND-001"], ["binsar"], "2 km walk to watchtower at ~2,412 m; uneven forest path."),
    ("Kasar Devi & Cranks Ridge walk", "EASY", "1-2 h", "", "exact activity site",
     ["activities:ACT-ALM-LAND-002"], ["kasar devi"], "Village paths and sunset ridge; no fees reported."),
    ("Khirsu pine & oak forest trails", "EASY", "1-3 h", "", "exact activity site",
     ["activities:ACT-PAU-LAND-003"], ["khirsu"], "Well-marked village trails; leeches in monsoon."),
    ("Abbott Mount nature walks", "EASY", "Half day", "", "exact activity site",
     ["activities:ACT-CPW-LAND-001"], ["abbott mount"], "Forest paths and colonial cottage ruins at ~1,981 m."),
    ("Gularbhoj wetland walk", "EASY", "Half day", "", "exact activity site",
     ["activities:ACT-USN-LAND-001"], ["gularbhoj"], "Village and wetland paths; no formal trail."),
    ("Lansdowne Tip-n-Top & Tarkeshwar walk", "EASY", "2-4 h", "", "exact activity site",
     ["activities:ACT-PAU-LAND-001"], ["lansdowne"], "Marked ridge and temple paths; slip risk in mist."),
    ("Purnagiri temple trek", "EASY", "2-4 h", "", "trailhead (Tanakpur town)",
     ["activities:ACT-CPW-LAND-002"], ["purnagiri", "tanakpur"], "Short steep pilgrimage path; temple hill is away from town coordinate."),
    ("Khaliya Top trek", "MODERATE", "Half day - 1 day", "6 km one way", "exact activity site",
     ["activities:ACT-PID-LAND-002"], ["khaliya"], "Beginner-friendly ridge walk to ~3,500 m meadow; weather turns fast."),
    ("Chopta - Tungnath - Chandrashila", "MODERATE", "2-6 h (overnight base)", "3.5 km one way to Tungnath", "exact activity site",
     ["activities:ACT-RPR-LAND-004", "activities:ACT-RPR-CAMP-002"], ["chopta", "tungnath"],
     "Altitude gain and freezing nights at 2,600-3,000 m; monal and musk deer habitat."),
    ("Dayara Bugyal trek", "MODERATE", "1 day from base (9 km)", "9 km to meadow", "base villages Raithal / Barsu",
     ["activities:ACT-UKT-CAMP-001"], ["dayara", "raithal", "barsu"], "Base at 2,400 m+; village-run homestays and mules available."),
    ("Kuari Pass trek", "MODERATE", "Multi-day", "", "expedition base (Joshimath / Auli)",
     ["activities:ACT-CHM-LAND-001"], ["kuari pass", "joshimath", "auli"], "Point is Joshimath/Auli base, not the pass; named in district portal."),
    ("Gaurikund - Kedarnath trek", "HARD", "1-2 days", "16 km", "exact activity site",
     ["activities:ACT-RPR-LAND-002"], ["kedarnath", "gaurikund"], "Steep stone path, altitude gain to 3,583 m; medical posts en route."),
    ("Pindari Glacier trek", "HARD", "5-6 days", "~55 km return", "trailhead base (Bageshwar)",
     ["activities:ACT-BGS-LAND-001"], ["pindari"], "Song 1,920 m, Dwali 3,048 m, Phurkia 3,254 m to snout 3,820 m; river crossing."),
    ("Milam Glacier trek", "HARD", "6-8 days", "59 km one way official route", "base camp (Munsiyari)",
     ["activities:ACT-PID-LAND-001"], ["milam"], "Cold-weather kit; glacier approach with guide; Johar Valley route."),
    ("Sunderdhunga Valley trek", "HARD", "8-10 days", "", "trailhead base (Bageshwar)",
     ["activities:ACT-BGS-LAND-002"], ["sunderdhunga", "sundardunga"], "Remote terrain; experienced trekkers; guide advised."),
    ("Valley of Flowers trek", "HARD", "Multi-day", "", "protected-area centroid",
     ["protected_areas:PA-NP-004"], ["valley of flowers"], "Centroid of Valley of Flowers NP; UNESCO site, monsoon seasonal."),
    ("Gangotri - Gomukh glacier trek", "HARD", "Multi-day", "", "protected-area centroid",
     ["protected_areas:PA-NP-005"], ["gangotri", "gomukh"], "Centroid of Gangotri NP; high-altitude Ganga source trail."),
    ("Har Ki Dun valley trek", "HARD", "Multi-day", "", "protected-area centroid",
     ["protected_areas:PA-WLS-003"], ["har ki dun"], "Centroid of Govind Pashu Vihar WLS, not the trailhead."),
    ("Nanda Devi Sanctuary / Inner Sanctuary", "EXPEDITION", "Multi-day expedition", "", "protected-area centroid",
     ["protected_areas:PA-NP-003"], ["nanda devi"], "Core zone of UNESCO World Heritage Site; restricted access, permits required."),
    ("Panwali Dwar & Maiktoli expedition", "EXPEDITION", "Multi-day expedition", "", "trailhead base (Bageshwar)",
     ["activities:ACT-BGS-LAND-005"], ["panwali dwar", "maiktoli"], "High-altitude expedition kit and permits; no current operator verified."),
    ("Nanda Devi East & Panchachuli expeditions", "EXPEDITION", "Multi-day expedition", "", "base camp (Munsiyari)",
     ["activities:ACT-PID-LAND-004"], ["nanda devi east", "panchachuli", "panchchuli"], "High-altitude expedition kit, acclimatisation and support crew."),
    ("NIM Uttarkashi mountaineering & expedition base", "EXPEDITION", "Adventure / BMC 28 days / AMC 28 days", "", "exact activity site",
     ["activities:ACT-UKT-LAND-001"], ["nehru institute of mountaineering", "uttarkashi"], "Institutional training: rock, snow and ice craft; established 14 Nov 1965."),
]


def geo_of(ref):
    layer, rid = ref.split(":")
    table = ACTS if layer == "activities" else PAS
    r = table[rid]
    lat = r.get("latitude") or r.get("lat") or ""
    lon = r.get("longitude") or r.get("lon") or ""
    return lat, lon, r.get("district", "")


def trivia_for(keywords, limit=3):
    out = []
    seen = set()
    for t in sorted(TRIVIA, key=lambda x: -int(x["trivia_score"])):
        hay = (t["matched_name"] + " " + t["trivia_excerpt"]).lower()
        if any(k in hay for k in keywords):
            sig = (t["book"], t["page"], t["trivia_excerpt"][:60])
            if sig in seen:
                continue
            seen.add(sig)
            out.append({"book": t["book"], "page": t["page"], "quote": t["trivia_excerpt"],
                        "score": int(t["trivia_score"]), "place": t["place"]})
            if len(out) >= limit:
                break
    return out


rows = []
for idx, (name, diff, duration, dist, basis, refs, keywords, note) in enumerate(TREKS, 1):
    lat = lon = ""
    districts = []
    for ref in refs:
        a, b, d = geo_of(ref)
        if a and b and not lat:
            lat, lon = a, b
        if d and d not in districts:
            districts.append(d)
    mention_sum = (sum(int(m["page_mentions"]) for m in MENTIONS
                       if any(k in m["matched_name"] for k in keywords))
                   + sum(int(m["corpus_mentions"]) for m in UNMATCHED
                         if any(k in m["normalized"] for k in keywords)))
    rows.append({
        "trek_id": f"TRK-{idx:03d}", "trek_name": name, "difficulty": diff,
        "difficulty_rank": {"EASY": 1, "MODERATE": 2, "HARD": 3, "EXPEDITION": 4}[diff],
        "duration": duration, "distance": dist, "latitude": lat, "longitude": lon,
        "geotag_basis": basis, "district": "; ".join(districts),
        "atlas_ids": ";".join(refs), "book_mentions": mention_sum,
        "evidence": note, "trivia": trivia_for(keywords),
    })

write_csv = lambda path, rs: None
with open(os.path.join(GEO, "treks.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=[k for k in rows[0] if k != "trivia"])
    w.writeheader()
    for r in rows:
        w.writerow({k: r[k] for k in w.fieldnames})

geojson = {"type": "FeatureCollection",
           "crs": {"type": "name", "properties": {"name": "EPSG:4326"}},
           "features": [{
               "type": "Feature",
               "geometry": {"type": "Point", "coordinates": [float(r["longitude"]), float(r["latitude"])]},
               "properties": r,
           } for r in rows if r["latitude"]]}
with open(os.path.join(GEO, "treks.geojson"), "w", encoding="utf-8") as f:
    json.dump(geojson, f, indent=2, ensure_ascii=False)
with open(os.path.join(GEO, "treks.json"), "w", encoding="utf-8") as f:
    json.dump(rows, f, indent=2, ensure_ascii=False)

# Historical treks that appear in the books but have no verified atlas coordinate.
HIST_TREKS = [
    ("Kafni Glacier trek", "HARD", "Multi-day", "Bageshwar / Kafni valley"),
    ("Rupin Pass trek", "HARD", "Multi-day", "High pass between Uttarakhand and Himachal"),
    ("Niti-Mana & Lipulekh trade routes", "HARD", "Multi-day", "Bhotiya trade routes to Tibet"),
    ("Mandani Parbat / Nandakot approach", "EXPEDITION", "Multi-day expedition", "Pithoragarh / Johar valley"),
    ("Panchchuli & Nanda Devi East base camp approach", "EXPEDITION", "Multi-day expedition", "Munsiyari / Johar valley"),
]
with open(os.path.join(GEO, "treks-blank-coordinates.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["trek_name", "difficulty", "duration", "region_note",
                                      "latitude", "longitude", "geotag_status"])
    w.writeheader()
    for name, diff, dur, note in HIST_TREKS:
        w.writerow({"trek_name": name, "difficulty": diff, "duration": dur,
                    "region_note": note, "latitude": "", "longitude": "",
                    "geotag_status": "NO_VERIFIED_COORDINATE_IN_ATLAS"})

print("treks:", len(rows), "geotagged:", len(geojson["features"]),
      "blank:", len(HIST_TREKS))
