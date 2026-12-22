#!/usr/bin/env python3
"""Download raw yearly JAKIM e-Solat timetables for the 60 official zones.

Saved to: data/esolat/<year>/<ZONE>.json
The endpoint returns the whole year when given datestart/dateend. Years that
JAKIM has not published yet return a non-JSON "NO_RECORD!" body; those are
reported and skipped.

Examples:
  python scripts/fetch_esolat.py --years 2026 2027
  python scripts/fetch_esolat.py --years 2028
  python scripts/fetch_esolat.py --years 2026 --zones WLY01 JHR01 --force
"""

import argparse
import calendar
import datetime
import json
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
ZONES_FILE = ROOT / "data" / "zones.json"
OUT_ROOT = ROOT / "data" / "esolat"
ENDPOINT = "https://www.e-solat.gov.my/index.php?r=esolatApi/takwimsolat&period=duration&zone="
MONTHS = {
    "jan": 1, "feb": 2, "mac": 3, "mar": 3, "apr": 4, "mei": 5, "may": 5,
    "jun": 6, "jul": 7, "ogos": 8, "ogo": 8, "aug": 8, "sep": 9,
    "okt": 10, "oct": 10, "nov": 11, "dis": 12, "dec": 12,
}


def parse_date(s):
    d, m, y = s.split("-")
    return int(y), MONTHS[m.lower()], int(d)


def validate_year(payload, year, codes):
    rows = payload.get("prayerTime")
    days = 366 if calendar.isleap(year) else 365
    if not isinstance(rows, list) or len(rows) != days:
        raise ValueError(f"expected {days} rows, got {0 if not isinstance(rows, list) else len(rows)}")
    seen = set()
    for di, row in enumerate(rows):
        exp = datetime.date(year, 1, 1) + datetime.timedelta(days=di)
        if parse_date(row["date"]) != (exp.year, exp.month, exp.day):
            raise ValueError(f"day {di}: expected {exp}, got date {row.get('date')!r}")
        for field in ("fajr", "syuruk", "dhuhr", "asr", "maghrib", "isha"):
            h, m, sec = row[field].split(":")
            v = int(h) * 60 + int(m)
            if not (0 <= v < 1440):
                raise ValueError(f"day {di}: invalid {field}={row[field]!r}")
        seen.add(di)
    if len(seen) != days:
        raise ValueError("duplicate/missing days")
    if len(codes) != 60:
        raise ValueError("zone table is not 60 zones")


def fetch_zone(code, year, timeout=40, retries=3):
    body = f"datestart={year}-01-01&dateend={year}-12-31".encode("ascii")
    url = ENDPOINT + urllib.parse.quote(code, safe="")
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                data=body,
                method="POST",
                headers={
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "User-Agent": "Mozilla/5.0 (fitpray-jakim updater)",
                },
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if resp.status != 200:
                    raise urllib.error.HTTPError(url, resp.status, "HTTP error", resp.headers, None)
                return raw
        except Exception as exc:  # noqa: BLE001 - retry all network/HTTP errors
            last_err = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"download failed after {retries} attempts: {last_err}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--years", nargs="+", type=int, required=True, help="calendar years to fetch")
    parser.add_argument("--zones", nargs="*", help="optional zone subset (default: all 60)")
    parser.add_argument("--force", action="store_true", help="overwrite files that already exist")
    parser.add_argument("--delay", type=float, default=0.25, help="pause between requests in seconds")
    parser.add_argument("--timeout", type=float, default=40.0)
    args = parser.parse_args(argv)

    zones = json.loads(ZONES_FILE.read_text(encoding="utf-8"))
    codes = [z["jakimCode"] for z in zones]
    if len(codes) != 60:
        raise SystemExit("data/zones.json must contain 60 zones")
    if args.zones:
        unknown = [z for z in args.zones if z not in codes]
        if unknown:
            raise SystemExit("Unknown zone code(s): " + ", ".join(unknown))
        codes = [z for z in codes if z in set(args.zones)]

    ssl_ctx = ssl.create_default_context()
    # Keep default verification; only assigned so linters/readers see the intent.
    _ = ssl_ctx

    failures = []
    unavailable = []
    downloaded = 0
    skipped = 0
    for year in args.years:
        out_dir = OUT_ROOT / str(year)
        out_dir.mkdir(parents=True, exist_ok=True)
        for code in codes:
            out_file = out_dir / f"{code}.json"
            if out_file.is_file() and not args.force:
                try:
                    existing = json.loads(out_file.read_text(encoding="utf-8-sig"))
                    validate_year(existing, year, codes)
                    skipped += 1
                    print(f"SKIP {year} {code} (valid existing)")
                    continue
                except Exception as exc:  # noqa: BLE001
                    print(f"REFETCH {year} {code}: existing file invalid ({exc})")
            try:
                raw = fetch_zone(code, year, timeout=args.timeout)
                text = raw.decode("utf-8-sig", errors="replace").strip()
                if "NO_RECORD" in text.upper() or not text.startswith("{"):
                    unavailable.append((year, code, text[:80]))
                    print(f"NO_RECORD {year} {code}: {text[:80]!r}")
                    continue
                payload = json.loads(text)
                validate_year(payload, year, codes)
                # Store the official response bytes (compact UTF-8) for reproducibility.
                out_file.write_bytes(raw)
                downloaded += 1
                print(f"OK   {year} {code} rows={len(payload['prayerTime'])}")
            except Exception as exc:  # noqa: BLE001
                failures.append((year, code, str(exc)))
                print(f"FAIL {year} {code}: {exc}")
            if args.delay:
                time.sleep(args.delay)

    print(
        f"DONE downloaded={downloaded} skipped={skipped} "
        f"unavailable={len(unavailable)} failed={len(failures)}"
    )
    if failures:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
