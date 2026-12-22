#!/usr/bin/env python3
"""Build, align, sign, and verify the FITPRAY JAKIM mod APK.

Pipeline:
  1. apktool d  base/FITPRAY_v2.1.11.apk -> build/apk_out
  2. patch resources/smali: algorithm list, paramsChoose, JAKIM gate hook,
     Kemenag/MUIS offset hook, and remove the original Compass classes
  3. copy the generated JAKIM assets into assets/jakim
  4. javac + d8 compile all src/**/*.java (JakimPrayer, PrayerAlgorithmExtras,
     Compass) into build/dexout/classes.dex
  5. apktool b -> append classes.dex as classes6.dex -> zipalign
  6. apksigner sign -> verify zip/assets/badging and apksigner verify

Signing credentials are read from signing/keystore.properties (gitignored).
Use scripts/make_keystore.py to create a new keystore.
"""

import argparse
import hashlib
import os
import shutil
import sys
import zipfile
from pathlib import Path

from apply_smali_patch import patch_decoded
from project_tools import ROOT, find_android, find_jdk, run
from verify_apk import sha256_file, verify

BASE_APK = ROOT / "base" / "FITPRAY_v2.1.11.apk"
APKTOOL_JAR = ROOT / "tools" / "apktool.jar"
SIGNING_PROPS = ROOT / "signing" / "keystore.properties"
DEFAULT_OUT = ROOT / "dist" / "FITPRAY_v2.1.11_JAKIM.apk"

# Generated deterministically by scripts/build_assets.py.
EXPECTED_ASSETS = {
    "geo_60zones.bin": "2eb88869027eccc5ba9b93a2fe252ece644dfd0dd05abbc235d13af7208489ea",
    "times_2026_2027.bin": "d01131b49c8ea126f4d58be8493cd204ebe5e3be2c1c22a1e595efcce78afbe5",
}


def load_signing(args):
    store_file = None
    store_password = None
    key_alias = None
    key_password = None
    props = Path(args.signing_properties).resolve()
    if props.is_file():
        values = {}
        for raw in props.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
        sf = values.get("storeFile")
        if sf:
            store_file = (props.parent / sf).resolve() if not Path(sf).is_absolute() else Path(sf)
        store_password = values.get("storePassword")
        key_alias = values.get("keyAlias")
        key_password = values.get("keyPassword") or store_password
    if args.keystore:
        store_file = Path(args.keystore).expanduser().resolve()
    if args.ks_alias:
        key_alias = args.ks_alias
    if args.ks_pass:
        store_password = args.ks_pass
    if args.key_pass:
        key_password = args.key_pass
    if key_password is None:
        key_password = store_password

    if not store_file or not Path(store_file).is_file():
        raise SystemExit(
            "Signing keystore not found. Create signing/keystore.properties "
            "(see signing/keystore.properties.example) or pass --keystore."
        )
    if not store_password or not key_alias:
        raise SystemExit("Incomplete signing configuration (need storePassword and keyAlias)")
    return Path(store_file), store_password, key_alias, key_password


def ensure_decoded(base, apk_out, apktool_jar, java, clean=False):
    marker = apk_out.parent / "base.sha256"
    digest = sha256_file(base)
    if clean and apk_out.exists():
        shutil.rmtree(apk_out)
    decoded_ok = (apk_out / "apktool.yml").is_file() and marker.is_file() and marker.read_text().strip() == digest
    if decoded_ok:
        print("Reusing decoded tree:", apk_out)
        return
    if apk_out.exists():
        shutil.rmtree(apk_out)
    apk_out.parent.mkdir(parents=True, exist_ok=True)
    run([java, "-Xmx2g", "-jar", apktool_jar, "d", "-f", "-o", apk_out, base])
    marker.write_text(digest + "\n", encoding="utf-8")


def copy_assets(apk_out):
    target_dir = apk_out / "assets" / "jakim"
    target_dir.mkdir(parents=True, exist_ok=True)
    for name, expected in EXPECTED_ASSETS.items():
        src = ROOT / "assets" / "jakim" / name
        if not src.is_file():
            raise SystemExit("Missing asset %s; run python scripts/build_assets.py" % src)
        actual = sha256_file(src)
        if actual != expected:
            raise SystemExit(
                "%s hash mismatch: got %s, expected %s. Regenerate with scripts/build_assets.py."
                % (name, actual, expected)
            )
        shutil.copy2(src, target_dir / name)
        print("Asset copied:", name, actual)


def compile_helper(java_home, android, build_dir):
    java = java_home / ("java.exe" if (java_home / "java.exe").is_file() else "java")
    javac = java_home / ("javac.exe" if (java_home / "javac.exe").is_file() else "javac")
    classes_dir = build_dir / "classes"
    dex_dir = build_dir / "dexout"
    for d in (classes_dir, dex_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)

    sources = sorted(str(p) for p in (ROOT / "src").rglob("*.java"))
    if not sources:
        raise SystemExit("No Java sources found under src/")
    run(
        [
            javac,
            "-encoding", "UTF-8",
            "-source", "8",
            "-target", "8",
            "-Xlint:-options",
            "-bootclasspath", android["android_jar"],
            "-d", classes_dir,
        ]
        + sources
    )
    class_files = sorted(classes_dir.rglob("*.class"))
    if not class_files:
        raise SystemExit("javac produced no class files")
    run(
        [
            java,
            "-Xmx1g",
            "-cp", android["d8_jar"],
            "com.android.tools.r8.D8",
            "--release",
            "--min-api", "23",
            "--lib", android["android_jar"],
            "--output", dex_dir,
        ]
        + class_files
    )
    dex = dex_dir / "classes.dex"
    if not dex.is_file():
        raise SystemExit("d8 did not produce classes.dex")
    print("DEX_SHA256", sha256_file(dex), dex.stat().st_size, "bytes")
    return dex


def inject_classes6(unsigned_apk, dex_file, out_apk):
    shutil.copyfile(unsigned_apk, out_apk)
    with zipfile.ZipFile(out_apk, "r") as z:
        names = z.namelist()
        if "classes6.dex" in names:
            raise SystemExit("classes6.dex already present; rebuild the decoded tree")
    with zipfile.ZipFile(out_apk, "a", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(dex_file, "classes6.dex")
    with zipfile.ZipFile(out_apk, "r") as z:
        bad = z.testzip()
        if bad:
            raise SystemExit("corrupt entry after injection: " + bad)
        for need in ("classes.dex", "classes2.dex", "classes3.dex", "classes4.dex", "classes5.dex", "classes6.dex"):
            if need not in z.namelist():
                raise SystemExit("missing " + need + " after injection")
    print("Injected classes6.dex:", out_apk, out_apk.stat().st_size, "bytes")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=str(BASE_APK))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--build-dir", default=str(ROOT / "build"))
    parser.add_argument("--apktool", default=str(APKTOOL_JAR))
    parser.add_argument("--jdk", help="JDK folder (default: JAVA_HOME or PATH)")
    parser.add_argument("--sdk", help="Android SDK folder")
    parser.add_argument("--android-jar", help="explicit android.jar")
    parser.add_argument("--build-tools", help="explicit build-tools folder")
    parser.add_argument("--clean", action="store_true", help="force fresh apktool decode")
    parser.add_argument("--signing-properties", default=str(SIGNING_PROPS))
    parser.add_argument("--keystore", help="override storeFile")
    parser.add_argument("--ks-alias", help="override keyAlias")
    parser.add_argument("--ks-pass", help="override storePassword")
    parser.add_argument("--key-pass", help="override keyPassword")
    parser.add_argument("--skip-verify", action="store_true")
    args = parser.parse_args(argv)

    if not Path(args.apktool).is_file():
        raise SystemExit("apktool.jar not found: %s" % args.apktool)
    base = Path(args.base).resolve()
    if not base.is_file():
        raise SystemExit("Base APK not found: %s (see base/README.md)" % base)
    out_apk = Path(args.out).resolve()
    build_dir = Path(args.build_dir).resolve()
    build_dir.mkdir(parents=True, exist_ok=True)
    apk_out = build_dir / "apk_out"

    jdk = find_jdk(args.jdk)
    java = jdk / ("java.exe" if (jdk / "java.exe").is_file() else "java")
    android = find_android(args.sdk, args.android_jar, args.build_tools)
    ks_file, ks_pass, ks_alias, key_pass = load_signing(args)

    print("JDK:", jdk)
    print("android.jar:", android["android_jar"])
    print("build-tools:", android["build_tools"])
    print("base APK:", base, sha256_file(base))

    ensure_decoded(base, apk_out, Path(args.apktool).resolve(), java, args.clean)
    patch_decoded(apk_out)
    copy_assets(apk_out)
    dex_file = compile_helper(jdk, android, build_dir)

    unsigned_apk = build_dir / "patched_unsigned.apk"
    run([java, "-Xmx2g", "-jar", Path(args.apktool).resolve(), "b", apk_out, "-o", unsigned_apk])

    with_dex = build_dir / "patched_with_dex.apk"
    inject_classes6(unsigned_apk, dex_file, with_dex)

    aligned_apk = build_dir / "patched_aligned.apk"
    run([android["zipalign"], "-f", "-p", "4", with_dex, aligned_apk])

    out_apk.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["FITPRAY_KS_PASS"] = ks_pass
    env["FITPRAY_KEY_PASS"] = key_pass or ks_pass
    run(
        [
            java,
            "-jar", android["apksigner_jar"],
            "sign",
            "--ks", ks_file,
            "--ks-key-alias", ks_alias,
            "--ks-pass", "env:FITPRAY_KS_PASS",
            "--key-pass", "env:FITPRAY_KEY_PASS",
            "--v4-signing-enabled", "false",
            "--out", out_apk,
            aligned_apk,
        ],
        env=env,
    )

    if not args.skip_verify:
        run([java, "-jar", android["apksigner_jar"], "verify", "--verbose", "--print-certs", out_apk])
        verify(out_apk, base=base, expected_dex=dex_file, aapt2=android.get("aapt2"))

    digest = sha256_file(out_apk)
    (out_apk.parent / (out_apk.name + ".sha256")).write_text(
        "%s  %s\n" % (digest, out_apk.name), encoding="utf-8"
    )
    print("BUILD_OK", out_apk, out_apk.stat().st_size, "bytes")
    print("SHA256", digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
