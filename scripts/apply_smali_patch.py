#!/usr/bin/env python3
"""Patch decoded FITPRAY smali so PrayFragment.prayTime() calls JakimPrayer.

The hook is inserted at the :cond_b label of prayTime(), immediately after
shock flags have been restored and before the per-prayer offset loop runs.
At that point v4/v5 are dead loop registers and safe to use as scratch.
"""

import argparse
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

TARGET_SUFFIX = "com/lhzl/fitpray/function/prayer/fragment/PrayFragment.smali"
EXPECTED_VERSION_NAME = "2.1.11"
EXPECTED_VERSION_CODE = "47"
METHOD_SIG = ".method private prayTime()Ljava/util/List;"
HOOK_MARK = "Lcom/lhzl/fitpray/utils/JakimPrayer;->applyFromHost"

HOOK_LINES = """\
    invoke-virtual {v0}, Landroidx/fragment/app/Fragment;->getContext()Landroid/content/Context;

    move-result-object v4

    iget-object v5, v0, Lcom/lhzl/fitpray/function/prayer/fragment/PrayFragment;->prayLists:Ljava/util/List;

    invoke-static {v4, v5, v0}, Lcom/lhzl/fitpray/utils/JakimPrayer;->applyFromHost(Landroid/content/Context;Ljava/util/List;Ljava/lang/Object;)Z

    move-result v4

"""

ANCHOR_RE = re.compile(
    r"(?m)^([ \t]*:cond_b[ \t]*\r?\n)"
    r"([ \t]*iget-object v3, v0, Lcom/lhzl/fitpray/function/prayer/fragment/PrayFragment;->DownTimeLists:Ljava/util/List;)"
)


def read_apktool_info(decoded_dir: Path):
    yml = decoded_dir / "apktool.yml"
    info = {}
    if yml.is_file():
        text = yml.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^\s*versionName:\s*['\"]?([^'\"\s]+)", text, re.M)
        info["versionName"] = m.group(1) if m else None
        m = re.search(r"^\s*versionCode:\s*['\"]?([^'\"\s]+)", text, re.M)
        info["versionCode"] = m.group(1) if m else None
    return info


def find_smali(decoded_dir: Path) -> Path:
    matches = sorted(decoded_dir.glob("smali*/" + TARGET_SUFFIX))
    if not matches:
        raise RuntimeError("PrayFragment.smali not found under smali*/ in " + str(decoded_dir))
    if len(matches) > 1:
        raise RuntimeError("Multiple PrayFragment.smali found: " + ", ".join(str(m) for m in matches))
    return matches[0]


def patch_decoded(decoded_dir, allow_other_version=False):
    decoded_dir = Path(decoded_dir)
    info = read_apktool_info(decoded_dir)
    version_ok = (
        info.get("versionName") == EXPECTED_VERSION_NAME
        and str(info.get("versionCode")) == EXPECTED_VERSION_CODE
    )
    if not version_ok and not allow_other_version:
        raise RuntimeError(
            "Unsupported base APK version: %s (%s). This hook is verified only for "
            "2.1.11 (47). Pass --allow-other-version only after manually checking "
            "PrayFragment.prayTime() register allocation."
            % (info.get("versionName"), info.get("versionCode"))
        )

    path = find_smali(decoded_dir)
    raw = path.read_bytes()
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw[3:].decode("utf-8") if had_bom else raw.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"

    if HOOK_MARK in text:
        print("SMALI_PATCH: already present in", path)
        return False

    start = text.find(METHOD_SIG)
    if start < 0:
        raise RuntimeError("prayTime() method not found in " + str(path))
    end = text.find(".end method", start)
    if end < 0:
        raise RuntimeError("end of prayTime() not found")
    block = text[start:end]

    if not version_ok:
        print("SMALI_PATCH WARNING: unverified base version; verify v4/v5 are free scratch registers")
    elif ".locals 24" not in block:
        raise RuntimeError("Unexpected prayTime() register frame (expected .locals 24); refusing to patch")

    hook = HOOK_LINES.replace("\n", newline)
    new_block, count = ANCHOR_RE.subn(lambda m: m.group(1) + hook + m.group(2), block, count=1)
    if count != 1:
        raise RuntimeError(
            "Injection anchor not found uniquely inside prayTime(). "
            "The smali layout changed; inspect PrayFragment.smali manually."
        )
    new_text = text[:start] + new_block + text[end:]
    out = (b"\xef\xbb\xbf" if had_bom else b"") + new_text.encode("utf-8")
    path.write_bytes(out)
    print("SMALI_PATCH: inserted JakimPrayer hook into", path)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("decoded_dir", nargs="?", default="build/apk_out",
                        help="apktool-decoded APK directory (default: build/apk_out)")
    parser.add_argument("--allow-other-version", action="store_true",
                        help="permit patching versions other than 2.1.11 (47)")
    args = parser.parse_args(argv)
    patch_decoded(args.decoded_dir, args.allow_other_version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
