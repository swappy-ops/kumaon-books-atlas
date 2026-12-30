"""Build a place-name gazetteer with verified coordinates from the Uttarakhand Atlas bundle."""
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE = os.path.join(ROOT, "geo", "atlas", "uttarakhand-atlas.json")

# Names too generic or non-geographic to use as standalone match keys.
STOP_ALIASES = {
    "india", "uttarakhand", "kumaon", "kumaun", "garhwal", "himalaya", "himalayas",
    "range", "valley", "river", "village", "district", "division", "tehsil", "town",
    "city", "road", "park", "falls", "cave", "lake", "pass", "peak", "temple",
    "national park", "wildlife sanctuary", "tiger reserve", "conservation reserve",
    "biosphere reserve", "forest", "garden", "gardens", "cantt", "cantonment",
    "north", "south", "east", "west", "central", "upper", "lower", "new", "old",
    "mela", "festival", "yatra", "safari", "jeep safari", "rafting", "trek",
    "breeding", "centre", "center", "zoo", "gate", "entry gate", "zone", "country",
    "state", "danda", "thana", "chowk", "bazaar", "market", "mall road", "ghat",
    "ashram", "beach", "meadows", "camp", "resort", "hotel", "guest house",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "year round", "open", "closed", "night", "day", "morning", "evening",
    "the", "and", "with", "near", "from", "via", "for", "all", "area", "areas",
    "ganga", "river ganga", "ganges", "shivalik", "shivaliks", "siwalik",
    "kumaon himalaya", "garhwal himalaya", "uttarakhand forest department",
    "start", "composite", "literal meaning", "sawan", "year round", "source",
    "entry", "fee", "timing", "hours", "days", "price", "per person", "note",
    "total", "open", "closed", "daily", "weekly", "season", "summer", "winter",
    "monsoon", "autumn", "spring", "morning", "afternoon", "evening", "night",
    "adult", "child", "indian", "foreigner", "vehicle", "guide", "permit",
    "ticket", "parking", "camping", "trekking", "angling", "boating", "sightseeing",
    "nature walk", "heritage walk", "bird watching", "cultural programme",
    "the hermitage", "hermitage", "designated angling beats", "angling beats",
}
LAYER_PRIORITY = {"facilities": 1, "protected_areas": 2, "events": 3, "activities": 4, "safari_zones": 5}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def split_names(value):
    """Split semicolon/comma/slash separated name lists and strip parenthetical qualifiers."""
    out = []
    for raw in re.split(r"[;|]+", str(value or "")):
        raw = raw.strip()
        if not raw:
            continue
        out.append(raw)
        # parenthetical content such as "(1936)" or "(formerly Malsi Deer Park)"
        for m in re.findall(r"\(([^)]{3,80})\)", raw):
            if ":" in m:
                continue
            if not re.search(r"\d{4}|km|INR|Rs|per |formerly known|locally also|composite|literal meaning|start", m, re.I):
                out.append(m)
        short = re.sub(r"\s*\([^)]*\)", "", raw).strip()
        if short != raw:
            out.append(short)
    return out


def candidate_names(rec, layer):
    """Names drawn only from point-identifying fields.

    District/tehsil/division are administrative attributes, not verified point
    positions, so they are never turned into geotag aliases.
    """
    names = []
    if layer == "activities":
        for field in ("settlement", "location_name", "activity_name"):
            names += split_names(rec.get(field, ""))
        if " - " in str(rec.get("activity_name", "")):
            names.append(rec["activity_name"].split(" - ", 1)[1])
        for part in str(rec.get("location_name", "")).split(","):
            if len(part.strip()) > 3:
                names.append(part.strip())
    elif layer == "protected_areas":
        for field in ("official_name", "alternate_names"):
            names += split_names(rec.get(field, ""))
        # short prefixes like "Corbett National Park" -> "Corbett"
        for n in split_names(rec.get("official_name", "")):
            short = re.sub(r"\b(national park|wildlife sanctuary|tiger reserve|conservation reserve|biosphere reserve|bird conservation reserve)\b", "", n, flags=re.I).strip()
            if len(short) > 3:
                names.append(short)
    elif layer == "facilities":
        for field in ("official_name", "settlement"):
            names += split_names(rec.get(field, ""))
        for n in split_names(rec.get("official_name", "")):
            short = re.sub(r"\([^)]*\)", "", n).strip()
            if len(short) > 3:
                names.append(short)
    elif layer == "events":
        for field in ("venue", "settlement", "event_name"):
            names += split_names(rec.get(field, ""))
        for part in str(rec.get("venue", "")).split(","):
            if len(part.strip()) > 3:
                names.append(part.strip())
    elif layer == "safari_zones":
        for field in ("zone_name", "entry_gate", "park_name"):
            names += split_names(rec.get(field, ""))
    elif layer == "districts":
        names += split_names(rec.get("hq_settlement", ""))
    return names


def coords(rec, layer):
    if layer == "districts":
        return rec.get("hq_lat", ""), rec.get("hq_lon", ""), rec.get("hq_coords_status", "")
    if layer in ("activities", "events"):
        return rec.get("latitude", ""), rec.get("longitude", ""), rec.get("coordinates_precision", "")
    return rec.get("lat", ""), rec.get("lon", ""), rec.get("coordinates_precision", "")


def valid_geo(lat, lon):
    try:
        a, b = float(lat), float(lon)
        return 28.0 <= a <= 32.0 and 76.0 <= b <= 82.0
    except (TypeError, ValueError):
        return False


def main():
    b = json.load(open(BUNDLE, encoding="utf-8"))
    # unique verified point records keyed by rounded coordinate
    points = {}
    alias_map = {}  # norm alias -> list of candidate point ids
    blank_entities = []
    id_field = {"activities": "activity_id", "operators": "operator_id",
                "protected_areas": "pa_id", "facilities": "facility_id",
                "safari_zones": "safari_id", "events": "event_id", "districts": "district_code"}

    for layer, rows in b["layers"].items():
        parent_geo = {r["pa_id"]: (r.get("lat"), r.get("lon")) for r in b["layers"]["protected_areas"]}
        for rec in rows:
            rid = rec.get(id_field[layer], "")
            lat, lon, precision = coords(rec, layer)
            inherited_from = ""
            if layer == "safari_zones" and not valid_geo(lat, lon):
                plat, plon = parent_geo.get(rec.get("pa_id", ""), ("", ""))
                if valid_geo(plat, plon):
                    lat, lon, inherited_from = plat, plon, rec.get("pa_id", "")
                    precision = "INHERITED_PARENT_PA"
            ok = valid_geo(lat, lon)
            # district HQ coordinates are marked UNVERIFIED by the atlas: do not use as geotags
            unverified_hq = layer == "districts" and rec.get("hq_coords_status") == "UNVERIFIED"
            names = candidate_names(rec, layer)
            primary = (names[0] if names else rid)
            label = primary
            for field in ("official_name", "activity_name", "event_name", "district", "zone_name", "settlement", "venue"):
                if rec.get(field) and not str(rec[field]).startswith("("):
                    label = str(rec[field]).split("(")[0].strip()[:120]
                    break
            if not ok or unverified_hq:
                blank_entities.append({"layer": layer, "id": rid, "label": label,
                                       "district": rec.get("district", ""),
                                       "reason": "UNVERIFIED_ATLAS_HQ" if unverified_hq else "BLANK_IN_ATLAS"})
                continue
            key = f"{float(lat):.5f},{float(lon):.5f}"
            p = points.setdefault(key, {
                "point_key": key, "latitude": float(lat), "longitude": float(lon),
                "precision": precision, "district": rec.get("district", ""),
                "division": rec.get("division", ""), "settlement": rec.get("settlement", ""),
                "layer": layer, "source_ids": [], "labels": [], "names": set(),
                "inherited_from": inherited_from, "confidence": rec.get("confidence", ""),
            })
            if rid:
                p["source_ids"].append(f"{layer}:{rid}")
            if label and label not in p["labels"]:
                p["labels"].append(label)
            for n in names:
                k = norm(n)
                if len(k) < 4 or k in STOP_ALIASES:
                    continue
                if re.fullmatch(r"[\d\s\-./]+", k):
                    continue
                if len(k.split()) > 8 or ":" in k:
                    continue
                p["names"].add(k)
                alias_map.setdefault(k, set()).add(key)

    # Resolve each alias to a canonical representative point (median-nearest) and
    # keep all candidate point keys so shared names stay auditable.
    clean_aliases = {}
    conf_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "": 3}
    for k, keys in alias_map.items():
        keys = sorted(keys)
        lats = sorted(points[q]["latitude"] for q in keys)
        lons = sorted(points[q]["longitude"] for q in keys)
        mid = len(keys) // 2
        med_lat = (lats[mid - 1] + lats[mid]) / 2 if len(keys) % 2 == 0 else lats[mid]
        med_lon = (lons[mid - 1] + lons[mid]) / 2 if len(keys) % 2 == 0 else lons[mid]
        def exactness(q):
            p = points[q]
            exact = [norm(p.get("settlement", ""))] + [norm(x) for x in p["labels"]]
            if k in exact:
                return 0
            if any(k in x for x in exact):
                return 1
            return 2

        best = min(keys, key=lambda q: (
            exactness(q),
            (points[q]["latitude"] - med_lat) ** 2 + (points[q]["longitude"] - med_lon) ** 2,
            LAYER_PRIORITY.get(points[q]["layer"], 9),
            conf_rank.get(points[q]["confidence"], 3),
        ))
        clean_aliases[k] = {"canonical": best, "candidates": keys}

    # Historical spellings used in the 19th/20th-century book corpus, mapped to the
    # same verified atlas representative coordinates (never newly invented).
    for alt, base in [("dehra dun", "dehradun"), ("dehra doon", "dehradun"),
                      ("naini tal", "nainital"), ("hardwar", "haridwar"),
                      ("mussooree", "mussoorie")]:
        if base in clean_aliases and alt not in clean_aliases:
            clean_aliases[alt] = dict(clean_aliases[base])

    for p in points.values():
        p["names"] = sorted(p["names"])

    out = {"points": sorted(points.values(), key=lambda x: (x["layer"], x["latitude"], x["longitude"])),
           "aliases": clean_aliases, "blank_entities": blank_entities}
    path = os.path.join(ROOT, "geo", "gazetteer.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print("verified points:", len(points), "aliases:", len(clean_aliases),
          "blank/unverified atlas entities:", len(blank_entities))
    amb = sorted(((len(v["candidates"]), k) for k, v in clean_aliases.items()), reverse=True)[:25]
    print("most shared aliases:", amb[:15])


if __name__ == "__main__":
    main()
