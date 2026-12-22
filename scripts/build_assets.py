#!/usr/bin/env python3
"""Build the binary JAKIM zone geometry and timetable assets.

Inputs (committed under data/):
  - data/zones.json                              60 official JAKIM zones (ordered)
  - data/geo/ss_MY-adm2-geojson-*.json           ADM2 district polygons
  - data/geo/ss_MY-adm2-mapping-*.json           district -> JAKIM zone mapping
  - data/esolat/<year>/<ZONE>.json               raw e-Solat yearly responses
  - data/my_cities.json                          city list bundled by FITPRAY

Outputs:
  - assets/jakim/geo_60zones.bin                 magic JKG1
  - assets/jakim/times_2026_2027.bin             magic JKT1
"""

import calendar
import datetime
import hashlib
import json
import os
import random
import struct
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets" / "jakim"
ASSETS.mkdir(parents=True, exist_ok=True)

BUNDLED_YEARS = (2026, 2027)
SCALE = 100000
FIELDS = ("fajr", "syuruk", "dhuhr", "asr", "maghrib", "isha")
MONTHS = {
    "jan": 1, "feb": 2, "mac": 3, "mar": 3, "apr": 4, "mei": 5, "may": 5,
    "jun": 6, "jul": 7, "ogos": 8, "ogo": 8, "aug": 8, "sep": 9,
    "okt": 10, "oct": 10, "nov": 11, "dis": 12, "dec": 12,
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_geo():
    zones = json.loads((DATA / "zones.json").read_text(encoding="utf-8"))
    codes = [z["jakimCode"] for z in zones]
    zidx = {c: i for i, c in enumerate(codes)}
    assert len(codes) == 60 and len(zidx) == 60

    geo_files = sorted((DATA / "geo").glob("ss_MY-adm2-geojson-*.json"))
    map_files = sorted((DATA / "geo").glob("ss_MY-adm2-mapping-*.json"))
    if not geo_files or not map_files:
        raise SystemExit("Missing ADM2 geo/mapping files under data/geo")
    geo = json.loads(geo_files[-1].read_text(encoding="utf-8"))
    mapping = json.loads(map_files[-1].read_text(encoding="utf-8"))

    polys = []
    for feature in geo["features"]:
        name = feature["properties"].get("shapeName")
        if name not in mapping:
            raise SystemExit("Unmapped ADM2 feature: " + repr(name))
        zc = mapping[name]["zone"]
        geom = feature["geometry"]
        raw_polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        for poly in raw_polys:
            outer, holes = poly[0], poly[1:]

            def conv(ring):
                pts = []
                for lon, lat in ring:
                    x, y = int(round(lon * SCALE)), int(round(lat * SCALE))
                    if not pts or pts[-1] != (x, y):
                        pts.append((x, y))
                if len(pts) > 1 and pts[0] == pts[-1]:
                    pts.pop()
                return pts

            o = conv(outer)
            if len(o) < 3:
                continue
            hs = [h for h in (conv(h) for h in holes) if len(h) >= 3]
            xs = [q[0] for q in o]
            ys = [q[1] for q in o]
            polys.append((zidx[zc], min(xs), min(ys), max(xs), max(ys), o, hs))
    return codes, zidx, polys


def build_geo(codes, polys):
    print(
        "polygons", len(polys),
        "vertices", sum(len(o) + sum(len(h) for h in hs) for *_, o, hs in polys),
        "holes", sum(len(hs) for *_, hs in polys),
    )
    present = Counter(p[0] for p in polys)
    missing = [codes[i] for i in range(60) if i not in present]
    print("zones in geo", len(present), "missing", missing)
    assert len(present) == 60
    buf = bytearray(b"JKG1") + struct.pack("<i", len(polys))
    for zi, minx, miny, maxx, maxy, o, hs in polys:
        buf += struct.pack("<iiiii", zi, minx, miny, maxx, maxy)
        buf += struct.pack("<i", len(o))
        for x, y in o:
            buf += struct.pack("<ii", x, y)
        buf += struct.pack("<i", len(hs))
        for h in hs:
            buf += struct.pack("<i", len(h))
            for x, y in h:
                buf += struct.pack("<ii", x, y)
    out = bytes(buf)
    (ASSETS / "geo_60zones.bin").write_bytes(out)
    print("geo asset  ", len(out), "bytes sha256", sha256(out))
    return polys


def parse_date(s):
    d, m, y = s.split("-")
    return int(y), MONTHS[m.lower()], int(d)


def parse_time(s):
    h, m, sec = s.split(":")
    v = int(h) * 60 + int(m)
    assert 0 <= v < 1440 and int(sec) == 0
    return v


def build_times(codes):
    # JKT1 header: magic(4) + zoneCount(4) + yearCount(4) + daysPerYear(4).
    # The Java reader currently expects exactly the two non-leap years below.
    for year in BUNDLED_YEARS:
        assert not calendar.isleap(year), "JKT1 v1 expects 365-day years"
    raw = bytearray(b"JKT1") + struct.pack("<iii", len(codes), len(BUNDLED_YEARS), 365)
    rows_written = 0
    for year in BUNDLED_YEARS:
        for code in codes:
            path = DATA / "esolat" / str(year) / (code + ".json")
            if not path.is_file():
                raise SystemExit(f"Missing e-Solat file: {path}")
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            rows = payload["prayerTime"]
            assert len(rows) == 365, (year, code, len(rows))
            for di, row in enumerate(rows):
                exp = datetime.date(year, 1, 1) + datetime.timedelta(days=di)
                assert parse_date(row["date"]) == (exp.year, exp.month, exp.day), (
                    year, code, di, row["date"], exp,
                )
                for field in FIELDS:
                    raw += struct.pack("<H", parse_time(row[field]))
                rows_written += 1
    out = bytes(raw)
    (ASSETS / "times_2026_2027.bin").write_bytes(out)
    print("time asset ", len(out), "bytes rows", rows_written, "sha256", sha256(out))
    assert rows_written == len(BUNDLED_YEARS) * 60 * 365


def point_in_ring(x, y, ring):
    inside = False
    jx, jy = ring[-1]
    for ix, iy in ring:
        if ((iy > y) != (jy > y)) and (x < (jx - ix) * (y - iy) / (jy - iy) + ix):
            inside = not inside
        jx, jy = ix, iy
    return inside


def locate(codes, polys, lon, lat):
    x, y = int(round(lon * SCALE)), int(round(lat * SCALE))
    for zi, minx, miny, maxx, maxy, o, hs in polys:
        if minx <= x <= maxx and miny <= y <= maxy and point_in_ring(x, y, o):
            if not any(point_in_ring(x, y, h) for h in hs):
                return codes[zi]
    return None


def seg_d2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    den = dx * dx + dy * dy
    if den == 0:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / den))
    qx, qy = ax + t * dx, ay + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def nearest(codes, polys, lon, lat):
    x, y = int(round(lon * SCALE)), int(round(lat * SCALE))
    best = None
    for zi, minx, miny, maxx, maxy, o, hs in polys:
        for i in range(len(o) - 1):
            d = seg_d2(x, y, o[i][0], o[i][1], o[i + 1][0], o[i + 1][1])
            if best is None or d < best[0]:
                best = (d, codes[zi])
    return (best[0] ** 0.5 / SCALE, best[1])


def validate(codes, polys):
    cities = json.loads((DATA / "my_cities.json").read_text(encoding="utf-8"))
    counts = Counter()
    unmatched = []
    for city in cities:
        z = locate(codes, polys, city["lon"], city["lat"])
        if not z:
            dist, nz = nearest(codes, polys, city["lon"], city["lat"])
            unmatched.append((city["name"], city["lat"], city["lon"], round(dist, 4), nz))
            if dist <= 0.02:
                z = nz
        counts[z] += 1
    print("city zones", len(counts), "unmatched", len(unmatched))
    for item in unmatched:
        print("  within-tolerance fallback:", item)
    print("zones without listed city:", [c for c in codes if c not in counts])

    random.seed(1)
    in_my = sum(
        1 for _ in range(2000)
        if locate(codes, polys, random.uniform(99.2, 119.8), random.uniform(0.8, 7.6))
    )
    print("random points inside polygons", in_my, "/2000")


def main():
    codes, _zidx, polys = load_geo()
    polys = build_geo(codes, polys)
    build_times(codes)
    validate(codes, polys)


if __name__ == "__main__":
    main()
