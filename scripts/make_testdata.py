#!/usr/bin/env python3
"""Regenerate the fixtures used by tests/src/.../TestJakim.java.

Outputs under tests/data/:
  - cities.tsv            160 FITPRAY Malaysian city points -> expected zone
  - zone_points.tsv       one representative coordinate per JAKIM zone
  - expected.tsv          43,800 official zone/day rows for 2026+2027
  - files/jakim_cache/WLY01_2028.bin   synthetic 2028 cache fixture
"""

import calendar
import datetime
import json
import math
import os
import struct
import sys
from collections import defaultdict
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TESTDATA = ROOT / "tests" / "data"
TESTDATA.mkdir(parents=True, exist_ok=True)
(TESTDATA / "files" / "jakim_cache").mkdir(parents=True, exist_ok=True)

SCALE = 100000
FIELDS = ("fajr", "syuruk", "dhuhr", "asr", "maghrib", "isha")
MONTHS = {
    "jan": 1, "feb": 2, "mac": 3, "mar": 3, "apr": 4, "mei": 5, "may": 5,
    "jun": 6, "jul": 7, "ogos": 8, "ogo": 8, "aug": 8, "sep": 9,
    "okt": 10, "oct": 10, "nov": 11, "dis": 12, "dec": 12,
}

zones = json.loads((DATA / "zones.json").read_text(encoding="utf-8"))
codes = [z["jakimCode"] for z in zones]
zidx = {c: i for i, c in enumerate(codes)}

mapping = json.loads(sorted((DATA / "geo").glob("ss_MY-adm2-mapping-*.json"))[-1].read_text(encoding="utf-8"))
geo = json.loads(sorted((DATA / "geo").glob("ss_MY-adm2-geojson-*.json"))[-1].read_text(encoding="utf-8"))
polys = []
for feature in geo["features"]:
    name = feature["properties"].get("shapeName")
    zc = mapping[name]["zone"]
    geom = feature["geometry"]
    raw_polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    for p in raw_polys:
        def conv(ring):
            pts = []
            for lon, lat in ring:
                x, y = int(round(lon * SCALE)), int(round(lat * SCALE))
                if not pts or pts[-1] != (x, y):
                    pts.append((x, y))
            if len(pts) > 1 and pts[0] == pts[-1]:
                pts.pop()
            return pts

        o = conv(p[0])
        if len(o) < 3:
            continue
        hs = [h for h in (conv(h) for h in p[1:]) if len(h) >= 3]
        xs = [q[0] for q in o]
        ys = [q[1] for q in o]
        polys.append((zidx[zc], min(xs), min(ys), max(xs), max(ys), o, hs))


def point_in_ring(x, y, ring):
    inside = False
    jx, jy = ring[-1]
    for ix, iy in ring:
        if ((iy > y) != (jy > y)) and (x < (jx - ix) * (y - iy) / (jy - iy) + ix):
            inside = not inside
        jx, jy = ix, iy
    return inside


def locate(lon, lat):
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


def nearest(lon, lat):
    x, y = int(round(lon * SCALE)), int(round(lat * SCALE))
    best = None
    for zi, minx, miny, maxx, maxy, o, hs in polys:
        for i in range(len(o) - 1):
            d = seg_d2(x, y, o[i][0], o[i][1], o[i + 1][0], o[i + 1][1])
            if best is None or d < best[0]:
                best = (d, codes[zi])
    return (math.sqrt(best[0]) / SCALE, best[1])


cities = json.loads((DATA / "my_cities.json").read_text(encoding="utf-8"))
city_rows = []
for c in cities:
    z = locate(c["lon"], c["lat"])
    if z is None:
        d, nz = nearest(c["lon"], c["lat"])
        if d <= 0.02:
            z = nz
    assert z, c
    city_rows.append((c["name"], c["lat"], c["lon"], z))
with (TESTDATA / "cities.tsv").open("w", encoding="utf-8", newline="\n") as f:
    for row in city_rows:
        f.write("%s\t%.6f\t%.6f\t%s\n" % row)

# One representative point per zone.
rep = {}
for name, lat, lon, z in city_rows:
    if z not in rep:
        rep[z] = (lat, lon, "city:" + name)
for code in codes:
    if code in rep:
        continue
    for zi, minx, miny, maxx, maxy, o, hs in polys:
        if codes[zi] != code:
            continue
        cands = [((minx + maxx) / 2 / SCALE, (miny + maxy) / 2 / SCALE)]
        for gx in range(1, 10):
            for gy in range(1, 10):
                lon = (minx + (maxx - minx) * gx / 10) / SCALE
                lat = (miny + (maxy - miny) * gy / 10) / SCALE
                cands.append((lon, lat))
        for lon, lat in cands:
            if locate(lon, lat) == code:
                rep[code] = (lat, lon, "interior")
                break
        if code in rep:
            break
assert len(rep) == 60, [c for c in codes if c not in rep]
with (TESTDATA / "zone_points.tsv").open("w", encoding="utf-8", newline="\n") as f:
    for code in codes:
        lat, lon, kind = rep[code]
        f.write("%s\t%.6f\t%.6f\t%s\n" % (code, lat, lon, kind))


def parse_date(s):
    d, m, y = s.split("-")
    return int(y), MONTHS[m.lower()], int(d)


def parse_time(s):
    h, m, sec = s.split(":")
    return int(h) * 60 + int(m)


with (TESTDATA / "expected.tsv").open("w", encoding="utf-8", newline="\n") as f:
    for year in (2026, 2027):
        for code in codes:
            payload = json.loads((DATA / "esolat" / str(year) / (code + ".json")).read_text(encoding="utf-8-sig"))
            for di, row in enumerate(payload["prayerTime"]):
                exp = datetime.date(year, 1, 1) + datetime.timedelta(days=di)
                assert parse_date(row["date"]) == (exp.year, exp.month, exp.day)
                vals = [parse_time(row[x]) for x in FIELDS]
                f.write("%d\t%d\t%s\n" % (year, di, "\t".join(str(v) for v in vals)))

# Synthetic 2028 cache fixture (leap year, based on 2027 rows; test only).
cache_dir = TESTDATA / "files" / "jakim_cache"
payload = json.loads((DATA / "esolat" / "2027" / "WLY01.json").read_text(encoding="utf-8-sig"))
out = bytearray(b"JKC1") + struct.pack("<ii", 2028, 366)
for di in range(366):
    row = payload["prayerTime"][min(di, 364)]
    for x in FIELDS:
        out += struct.pack("<H", parse_time(row[x]))
assert calendar.isleap(2028)
(cache_dir / "WLY01_2028.bin").write_bytes(bytes(out))
print("TESTDATA_OK cities", len(city_rows), "zones", len(rep), "expected rows", 2 * 60 * 365)
