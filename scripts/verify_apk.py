#!/usr/bin/env python3
"""Verify the contents and metadata of the patched FITPRAY APK."""

import argparse
import hashlib
import re
import struct
import sys
import zipfile
from pathlib import Path

from project_tools import (
    MIN_SDK,
    PACKAGE_NAME,
    ROOT,
    TARGET_SDK,
    VERSION_CODE,
    VERSION_NAME,
    find_android,
    run,
)

REQUIRED = (
    "AndroidManifest.xml",
    "resources.arsc",
    "classes.dex",
    "classes2.dex",
    "classes3.dex",
    "classes4.dex",
    "classes5.dex",
    "classes6.dex",
    "assets/jakim/geo_60zones.bin",
    "assets/jakim/times_2026_2027.bin",
)

# Native libraries merged from the arm64_v8a config split of the upstream
# App Bundle. The manifest sets extractNativeLibs=false, so these must be
# stored uncompressed and page-aligned (zipalign -p 4).
REQUIRED_LIBS = (
    "lib/arm64-v8a/libabpartool.so",
    "lib/arm64-v8a/libbmp_rle.so",
    "lib/arm64-v8a/libezip.so",
    "lib/arm64-v8a/libhello-libs.so",
    "lib/arm64-v8a/libimage_processing_util_jni.so",
    "lib/arm64-v8a/libsurface_util_jni.so",
)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(apk, base=None, expected_dex=None, aapt2=None):
    apk = Path(apk).resolve()
    if not apk.is_file():
        raise SystemExit("APK not found: %s" % apk)
    assets_dir = ROOT / "assets" / "jakim"
    expected_assets = {
        "assets/jakim/geo_60zones.bin": assets_dir / "geo_60zones.bin",
        "assets/jakim/times_2026_2027.bin": assets_dir / "times_2026_2027.bin",
    }

    with zipfile.ZipFile(apk) as zf:
        bad = zf.testzip()
        assert bad is None, "corrupt zip entry: " + bad
        names = set(zf.namelist())
        missing = [n for n in REQUIRED if n not in names]
        assert not missing, "missing entries: %s" % missing

        if zf.getinfo("resources.arsc").compress_type != zipfile.ZIP_STORED:
            raise AssertionError("resources.arsc must be stored uncompressed")
        missing_libs = [n for n in REQUIRED_LIBS if n not in names]
        assert not missing_libs, "missing native libraries: %s" % missing_libs
        for name in REQUIRED_LIBS:
            if zf.getinfo(name).compress_type != zipfile.ZIP_STORED:
                raise AssertionError("%s must be stored uncompressed (extractNativeLibs=false)" % name)

        geo = zf.read("assets/jakim/geo_60zones.bin")
        tim = zf.read("assets/jakim/times_2026_2027.bin")
        if geo[:4] != b"JKG1":
            raise AssertionError("bad geo asset magic")
        if tim[:4] != b"JKT1":
            raise AssertionError("bad timetable asset magic")
        if struct.unpack_from("<III", tim, 4) != (60, 2, 365):
            raise AssertionError("bad timetable header")
        if len(tim) != 16 + 60 * 2 * 365 * 6 * 2:
            raise AssertionError("bad timetable size")
        for name, disk in expected_assets.items():
            data = zf.read(name)
            if sha256_bytes(data) != sha256_file(disk):
                raise AssertionError("%s differs from %s" % (name, disk))

        d6 = zf.read("classes6.dex")
        if not (d6[:4] == b"dex\n" and d6[7] == 0):
            raise AssertionError("classes6.dex is not a valid dex file")
        if expected_dex:
            expected_dex = Path(expected_dex)
            if not expected_dex.is_file():
                raise SystemExit("Expected dex not found: %s" % expected_dex)
            if sha256_bytes(d6) != sha256_file(expected_dex):
                raise AssertionError("classes6.dex differs from %s" % expected_dex)

        print("APK entries:", len(names))
        for name in REQUIRED:
            info = zf.getinfo(name)
            print(
                "  %-42s size=%9d compressed=%9d method=%d"
                % (name, info.file_size, info.compress_size, info.compress_type)
            )

        if base:
            base = Path(base)
            if base.is_file():
                with zipfile.ZipFile(base) as zb:
                    orig = set(zb.namelist())
                added = names - orig
                removed = orig - names
                # apktool normalizes some resource folder names and re-signs, so
                # compare counts and list only non-resource additions.
                print("Entry diff vs base: +%d / -%d" % (len(added), len(removed)))
                meaningful = sorted(
                    n for n in added
                    if not n.startswith("res/") and not n.startswith("META-INF/")
                    and n != "stamp-cert-sha256"
                )
                print("New app entries:", meaningful)
                required_new = {
                    "classes6.dex",
                    "assets/jakim/geo_60zones.bin",
                    "assets/jakim/times_2026_2027.bin",
                }
                if not required_new <= added:
                    raise AssertionError("expected patched entries were not added: %s" % (required_new - added))

    if aapt2:
        import subprocess

        out = subprocess.run(
            [str(aapt2), "dump", "badging", str(apk)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        ).stdout
        package_line = next((l for l in out.splitlines() if l.startswith("package:")), "")
        sdk_line = next(
            (l for l in out.splitlines() if l.startswith(("minSdkVersion:", "sdkVersion:"))), ""
        )
        target_line = next((l for l in out.splitlines() if l.startswith("targetSdkVersion:")), "")
        native_line = next((l for l in out.splitlines() if l.startswith("native-code:")), "")
        checks = [
            ("package name", "name='%s'" % PACKAGE_NAME in package_line),
            ("versionCode", "versionCode='%s'" % VERSION_CODE in package_line),
            ("versionName", "versionName='%s'" % VERSION_NAME in package_line),
            ("minSdk", MIN_SDK in re.findall(r"'(\d+)'", sdk_line)),
            ("targetSdk", TARGET_SDK in re.findall(r"'(\d+)'", target_line)),
            ("native-code", "arm64-v8a" in native_line),
        ]
        for label, ok in checks:
            if not ok:
                raise AssertionError("badging mismatch for %s" % label)

        manifest = subprocess.run(
            [str(aapt2), "dump", "xmltree", "--file", "AndroidManifest.xml", str(apk)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        ).stdout
        # The mod must be a standalone APK: no split requirement from the
        # upstream App Bundle, and native libs loaded directly from the APK.
        if "isSplitRequired" in manifest or "requiredSplitTypes" in manifest:
            raise AssertionError("manifest still requires App Bundle split APKs")
        if "extractNativeLibs(0x010104ea)=false" not in manifest:
            raise AssertionError("extractNativeLibs=false missing from manifest")
        print("Badging OK: %s %s (%s), minSdk %s, targetSdk %s, native-code arm64-v8a" % (
            PACKAGE_NAME, VERSION_NAME, VERSION_CODE, MIN_SDK, TARGET_SDK
        ))

    print("APK_SHA256", sha256_file(apk))
    print("APK_VERIFY_OK", apk, apk.stat().st_size, "bytes")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk")
    parser.add_argument("--base", default=str(ROOT / "base" / "FITPRAY_v2.1.11.apk"))
    parser.add_argument("--expected-dex", help="compare classes6.dex with this built classes.dex")
    parser.add_argument("--aapt2", help="path to aapt2 for badging verification")
    parser.add_argument("--sdk", help="Android SDK folder (used to find aapt2)")
    parser.add_argument("--skip-badging", action="store_true")
    args = parser.parse_args(argv)

    aapt2 = args.aapt2
    if not aapt2 and not args.skip_badging:
        try:
            found = find_android(args.sdk)
            aapt2 = found["aapt2"]
        except SystemExit as exc:
            print("aapt2 unavailable (%s); skipping badging check" % exc)
    verify(args.apk, args.base, args.expected_dex, aapt2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
