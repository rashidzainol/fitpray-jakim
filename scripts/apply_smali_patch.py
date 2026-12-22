#!/usr/bin/env python3
"""Patch decoded FITPRAY resources/smali for the JAKIM mod.

Changes made to the decoded APK tree (all idempotent):
  * Add resources for the JAKIM, Indonesia (Kemenag) and Singapore (MUIS)
    calculation methods.
  * Add those three methods to PrayerAlgorithmActivity.listData() just before
    the Custom entry (Custom must stay last for the app's onChooseCheck logic).
  * Teach PrayFragment.paramsChoose() about the new names.
  * Apply method-specific offsets (Kemenag ihtiyat, MUIS Dhuhr +1) to the
    tune() offset array in PrayFragment.prayTime().
  * Call JakimPrayer.applyFromHost(...) at the :cond_b hook in prayTime().
  * Remove the base APK's Compass smali classes, which are replaced by the
    Java source compiled into classes6.dex.
"""

import argparse
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PRAY_FRAGMENT_SUFFIX = "com/lhzl/fitpray/function/prayer/fragment/PrayFragment.smali"
ALGORITHM_ACTIVITY_SUFFIX = "com/lhzl/fitpray/function/prayer/PrayerAlgorithmActivity.smali"
TOWARDS_SUFFIX = "com/lhzl/fitpray/function/prayer/fragment/TowardsFragment.smali"
REPLACED_COMPASS_GLOB = "smali*/com/lhzl/fitpray/function/prayer/utiles/Compass*.smali"
EXPECTED_VERSION_NAME = "2.1.11"
EXPECTED_VERSION_CODE = "47"

JAKIM_HOOK_MARK = "Lcom/lhzl/fitpray/utils/JakimPrayer;->applyFromHost"
OFFSET_HOOK_MARK = "Lcom/lhzl/fitpray/function/prayer/PrayerAlgorithmExtras;->applyMethodOffsets"

# (resource name, value, public ID)
NEW_STRINGS = (
    ("algorithm_jakim", "JAKIM e-Solat", "0x7f130651"),
    ("algorithm_indonesia", "Indonesia (Kemenag)", "0x7f130652"),
    ("algorithm_singapore", "Singapore (MUIS)", "0x7f130653"),
    ("algorithm_abridge_jakim", "JAKIM", "0x7f130654"),
    ("algorithm_abridge_indonesia", "Kemenag", "0x7f130655"),
    ("algorithm_abridge_singapore", "MUIS", "0x7f130656"),
)

# New AlgorithmBean entries placed before Custom (name ID, abridge ID).
NEW_ALGORITHM_BEANS = (
    ("0x7f130651", "0x7f130654"),  # JAKIM e-Solat
    ("0x7f130652", "0x7f130655"),  # Indonesia (Kemenag)
    ("0x7f130653", "0x7f130656"),  # Singapore (MUIS)
)

METHOD_SIG = ".method private prayTime()Ljava/util/List;"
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


def read_text_file(path: Path):
    raw = path.read_bytes()
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw[3:].decode("utf-8") if had_bom else raw.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    return text, had_bom, newline


def write_text_file(path: Path, text: str, had_bom: bool):
    data = (b"\xef\xbb\xbf" if had_bom else b"") + text.encode("utf-8")
    path.write_bytes(data)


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


def find_smali(decoded_dir: Path, suffix: str) -> Path:
    matches = sorted(decoded_dir.glob("smali*/" + suffix))
    if not matches:
        raise RuntimeError(suffix + " not found under smali*/ in " + str(decoded_dir))
    if len(matches) > 1:
        raise RuntimeError("Multiple " + suffix + " found: " + ", ".join(str(m) for m in matches))
    return matches[0]


def remove_replaced_compass(decoded_dir):
    removed = []
    for path in sorted(decoded_dir.glob(REPLACED_COMPASS_GLOB)):
        if path.is_file():
            path.unlink()
            removed.append(path.name)
    if removed:
        print("SMALI_PATCH: removed original Compass classes:", ", ".join(removed))
    else:
        print("SMALI_PATCH: original Compass classes already removed")


def patch_resources(decoded_dir: Path):
    strings_path = decoded_dir / "res" / "values" / "strings.xml"
    public_path = decoded_dir / "res" / "values" / "public.xml"

    # Strings
    text, had_bom, newline = read_text_file(strings_path)
    if 'name="algorithm_jakim"' in text:
        print("SMALI_PATCH: algorithm strings already present")
    else:
        anchor = re.search(
            r'(?m)^([ \t]*<string name="algorithm_umm_al_qura">[^<]*</string>[ \t]*\r?\n)',
            text,
        )
        if not anchor:
            raise RuntimeError("Cannot find algorithm_umm_al_qura anchor in res/values/strings.xml")
        block = ""
        for name, value, _ in NEW_STRINGS:
            block += '    <string name="%s">%s</string>%s' % (name, value, newline)
        text = text[: anchor.end(1)] + block + text[anchor.end(1) :]
        write_text_file(strings_path, text, had_bom)
        print("SMALI_PATCH: added algorithm strings")

    # Public IDs (new IDs follow the last existing string ID 0x7f130650)
    text, had_bom, newline = read_text_file(public_path)
    if 'name="algorithm_jakim"' in text:
        print("SMALI_PATCH: algorithm string IDs already present")
    else:
        anchor = re.search(
            r'(?m)^([ \t]*<public type="string" name="zxing_msg_default_status" id="0x7f130650" />[ \t]*\r?\n)',
            text,
        )
        if not anchor:
            raise RuntimeError("Cannot find last string ID anchor in res/values/public.xml")
        block = ""
        for name, _, res_id in NEW_STRINGS:
            block += '    <public type="string" name="%s" id="%s" />%s' % (name, res_id, newline)
        text = text[: anchor.end(1)] + block + text[anchor.end(1) :]
        write_text_file(public_path, text, had_bom)
        print("SMALI_PATCH: added algorithm string public IDs 0x7f130651..0x7f130656")


def _algorithm_bean_block(newline: str, name_id: str, abridge_id: str) -> str:
    lines = [
        "    .line 112",
        "    new-instance v2, Lcom/lhzl/fitpray/function/prayer/bean/AlgorithmBean;",
        "",
        "    const v3, %s" % name_id,
        "",
        "    invoke-virtual {v0, v3}, Lcom/lhzl/fitpray/function/prayer/PrayerAlgorithmActivity;->getString(I)Ljava/lang/String;",
        "",
        "    move-result-object v4",
        "",
        "    const v3, %s" % abridge_id,
        "",
        "    invoke-virtual {v0, v3}, Lcom/lhzl/fitpray/function/prayer/PrayerAlgorithmActivity;->getString(I)Ljava/lang/String;",
        "",
        "    move-result-object v5",
        "",
        "    const/4 v14, 0x1",
        "",
        "    const/4 v13, 0x1",
        "",
        "    const-wide/high16 v6, 0x4034000000000000L    # 20.0",
        "",
        "    const-wide/16 v8, 0x0",
        "",
        "    const-wide/high16 v10, 0x4032000000000000L    # 18.0",
        "",
        "    const/4 v12, 0x0",
        "",
        "    move-object v3, v2",
        "",
        "    invoke-direct/range {v3 .. v14}, Lcom/lhzl/fitpray/function/prayer/bean/AlgorithmBean;-><init>(Ljava/lang/String;Ljava/lang/String;DDDZZI)V",
        "",
        "    invoke-interface {v1, v2}, Ljava/util/List;->add(Ljava/lang/Object;)Z",
        "",
        "",
    ]
    return newline.join(lines)


def patch_algorithm_list(decoded_dir: Path):
    path = find_smali(decoded_dir, ALGORITHM_ACTIVITY_SUFFIX)
    text, had_bom, newline = read_text_file(path)
    start = text.find(".method public listData()Ljava/util/List;")
    if start < 0:
        raise RuntimeError("listData() not found in " + str(path))
    end = text.find(".end method", start)
    if end < 0:
        raise RuntimeError("end of listData() not found")
    block = text[start:end]
    if "0x7f130651" in block:
        print("SMALI_PATCH: listData() already contains the new algorithms")
        return
    if ".locals 27" not in block:
        raise RuntimeError("Unexpected listData() register frame (expected .locals 27); refusing to patch")

    custom_index = block.find("    .line 113")
    if custom_index < 0 or "0x7f1300b0" not in block[custom_index : custom_index + 400]:
        raise RuntimeError("Cannot find the Custom entry anchor in PrayerAlgorithmActivity.listData()")
    inserted = "".join(_algorithm_bean_block(newline, n, a) for n, a in NEW_ALGORITHM_BEANS)
    block = block[:custom_index] + inserted + block[custom_index:]
    text = text[:start] + block + text[end:]
    write_text_file(path, text, had_bom)
    print("SMALI_PATCH: added JAKIM/Indonesia/Singapore entries to listData()")


def _params_extra_block(newline: str, label: str, next_label: str, res_id: str) -> str:
    lines = [
        "    :%s" % label,
        "    const v0, %s" % res_id,
        "",
        "    invoke-virtual {p0, v0}, Lcom/lhzl/fitpray/function/prayer/fragment/PrayFragment;->getString(I)Ljava/lang/String;",
        "",
        "    move-result-object v0",
        "",
        "    invoke-virtual {p1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z",
        "",
        "    move-result v0",
        "",
        "    if-eqz v0, :%s" % next_label,
        "",
        "    const/4 p1, 0x7",
        "",
        "    iput p1, p0, Lcom/lhzl/fitpray/function/prayer/fragment/PrayFragment;->AlgorithmId:I",
        "",
        "    iget-object p1, p0, Lcom/lhzl/fitpray/function/prayer/fragment/PrayFragment;->prayers:Lcom/lhzl/fitpray/utils/PrayTime;",
        "",
        "    invoke-virtual {p1}, Lcom/lhzl/fitpray/utils/PrayTime;->getCustom()I",
        "",
        "    move-result p1",
        "",
        "    return p1",
        "",
        "",
    ]
    return newline.join(lines)


def _validate_params_choose(text: str):
    if len(re.findall(r"(?m)^\.method private paramsChoose\(Ljava/lang/String;\)I[ \t]*\r?$", text)) != 1:
        raise RuntimeError("paramsChoose() is missing or duplicated")
    if re.search(r"move-result p1\s*if-eqz p1, (?:cond_extras_|cond_6)", text):
        raise RuntimeError("paramsChoose() has a String/boolean register type conflict")


def patch_params_choose(decoded_dir: Path):
    path = find_smali(decoded_dir, PRAY_FRAGMENT_SUFFIX)
    text, had_bom, newline = read_text_file(path)
    m = re.search(r"(?m)^\.method private paramsChoose\(Ljava/lang/String;\)I\r?\n.*?^\.end method", text, re.S)
    if not m:
        raise RuntimeError("paramsChoose(String) not found in " + str(path))
    block = m.group(0)
    if "0x7f130651" in block:
        # Earlier builds overwrote the String parameter register p1 with the
        # boolean result of equals(), then reused p1 as a String in the next
        # comparison. The verifier rejects that (VerifyError / force close).
        # Rewrite those results to scratch register v0 so p1 stays a String.
        fixed, fix_count = re.subn(
            r"move-result p1(\s*)if-eqz p1, (:(?:cond_extras_\d+|cond_6))",
            r"move-result v0\1if-eqz v0, \2",
            block,
        )
        if re.search(r"move-result p1\s*if-eqz p1, (?:cond_extras_|cond_6)", fixed):
            raise RuntimeError("paramsChoose() still has a String/boolean register conflict")
        if fix_count:
            text = text[: m.start()] + fixed + text[m.end() :]
            _validate_params_choose(text)
            write_text_file(path, text, had_bom)
            print("SMALI_PATCH: repaired paramsChoose() register type conflict (%d branches)" % fix_count)
        else:
            print("SMALI_PATCH: paramsChoose() already knows the new algorithms")
        return
    c5 = re.search(r"(?m)^[ \t]*:cond_5[ \t]*\r?\n", block)
    c6 = re.search(r"(?m)^[ \t]*:cond_6[ \t]*\r?\n", block)
    if not c5 or not c6 or c6.start() <= c5.start():
        raise RuntimeError("paramsChoose() labels :cond_5/:cond_6 not found")
    jafari = block[c5.start() : c6.start()]
    if ":cond_6" not in jafari or "0x7f1301d6" not in jafari:
        raise RuntimeError("Unexpected paramsChoose() Jafari block layout")
    jafari = jafari.replace(":cond_6", ":cond_extras_1", 1)
    jafari, jafari_fixed = re.subn(
        r"move-result p1(\s*)if-eqz p1, (:cond_extras_1)",
        r"move-result v0\1if-eqz v0, \2",
        jafari,
    )
    if jafari_fixed != 1:
        raise RuntimeError("Unexpected paramsChoose() Jafari comparison layout")
    extras = ""
    ids = [entry[2] for entry in NEW_STRINGS[:3]]
    for idx, res_id in enumerate(ids, start=1):
        next_label = "cond_extras_%d" % (idx + 1) if idx < len(ids) else "cond_6"
        extras += _params_extra_block(newline, "cond_extras_%d" % idx, next_label, res_id)
    new_block = block[: c5.start()] + jafari + extras + block[c6.start() :]
    text = text[: m.start()] + new_block + text[m.end() :]
    _validate_params_choose(text)
    write_text_file(path, text, had_bom)
    print("SMALI_PATCH: paramsChoose() now maps JAKIM/Indonesia/Singapore to custom angles")


def patch_pray_fragment(decoded_dir: Path, version_ok: bool):
    path = find_smali(decoded_dir, PRAY_FRAGMENT_SUFFIX)
    text, had_bom, newline = read_text_file(path)
    changed = False

    # 1) Method offsets hook (Kemenag ihtiyat / MUIS Dhuhr +1)
    if OFFSET_HOOK_MARK in text:
        print("SMALI_PATCH: method offset hook already present")
    else:
        start = text.find(METHOD_SIG)
        if start < 0:
            raise RuntimeError("prayTime() method not found in " + str(path))
        end = text.find(".end method", start)
        if end < 0:
            raise RuntimeError("end of prayTime() not found")
        block = text[start:end]
        if not version_ok:
            print("SMALI_PATCH WARNING: unverified base version; verify prayTime() tune array layout")
        elif ".locals 24" not in block:
            raise RuntimeError("Unexpected prayTime() register frame (expected .locals 24); refusing to patch")
        tune_re = re.compile(
            r"(?m)^([ \t]*filled-new-array/range \{v14 \.\. v20\}, \[I[ \t]*\r?\n"
            r"[ \t]*\r?\n"
            r"[ \t]*move-result-object v4[ \t]*\r?\n)"
        )
        offset_hook = (
            "    invoke-static {v0, v4}, Lcom/lhzl/fitpray/function/prayer/PrayerAlgorithmExtras;->"
            "applyMethodOffsets(Ljava/lang/Object;[I)V"
            + newline
            + newline
        ).replace("\n", newline) if newline != "\n" else (
            "    invoke-static {v0, v4}, Lcom/lhzl/fitpray/function/prayer/PrayerAlgorithmExtras;->"
            "applyMethodOffsets(Ljava/lang/Object;[I)V\n\n"
        )
        new_block, count = tune_re.subn(lambda mm: mm.group(1) + offset_hook, block, count=1)
        if count != 1:
            raise RuntimeError(
                "tune() offset array anchor not found uniquely inside prayTime(). "
                "Inspect PrayFragment.smali manually."
            )
        text = text[:start] + new_block + text[end:]
        changed = True
        print("SMALI_PATCH: inserted method offset hook into", path)

    # 2) JAKIM override hook at :cond_b
    if JAKIM_HOOK_MARK in text:
        print("SMALI_PATCH: already present in", path)
    else:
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
        new_block, count = ANCHOR_RE.subn(lambda mm: mm.group(1) + hook + mm.group(2), block, count=1)
        if count != 1:
            raise RuntimeError(
                "Injection anchor not found uniquely inside prayTime(). "
                "The smali layout changed; inspect PrayFragment.smali manually."
            )
        text = text[:start] + new_block + text[end:]
        changed = True
        print("SMALI_PATCH: inserted JakimPrayer hook into", path)

    if changed:
        write_text_file(path, text, had_bom)
    return changed


def patch_towards_compass(decoded_dir):
    """Start the replacement Compass once setupCompass() has created it.

    TowardsFragment only calls Compass.start() from onStart()/onResume(). If
    setupCompass() runs after those callbacks (when the async location/GPS
    result arrives), the compass was constructed but never registered, so the
    needle stayed static. Start it right after creation as well; Compass.start()
    is idempotent via its `started` flag.
    """
    path = find_smali(decoded_dir, TOWARDS_SUFFIX)
    text, had_bom, newline = read_text_file(path)
    m = re.search(r"(?m)^\.method private setupCompass\(\)V\r?\n.*?^\.end method", text, re.S)
    if not m:
        raise RuntimeError("setupCompass() not found in " + str(path))
    block = m.group(0)
    changed = False
    if "Compass;->start(Landroid/content/Context;)V" not in block:
        anchor = re.search(
            r"([ \t]*invoke-virtual \{p0\}, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->fetch_GPS\(\)V[ \t]*\r?\n)",
            block,
        )
        if not anchor:
            raise RuntimeError("setupCompass() fetch_GPS() anchor not found")
        if ".locals 3" not in block:
            raise RuntimeError("Unexpected setupCompass() register frame (expected .locals 3)")
        lines = [
            "    iget-object v0, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->compass:Lcom/lhzl/fitpray/function/prayer/utiles/Compass;",
            "",
            "    invoke-virtual {p0}, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->getActivity()Landroidx/fragment/app/FragmentActivity;",
            "",
            "    move-result-object v1",
            "",
            "    invoke-virtual {v0, v1}, Lcom/lhzl/fitpray/function/prayer/utiles/Compass;->start(Landroid/content/Context;)V",
            "",
            "",
        ]
        inserted = newline.join(lines)
        new_block = block[: anchor.end(1)] + inserted + block[anchor.end(1) :]
        text = text[: m.start()] + new_block + text[m.end() :]
        changed = True

    # Avoid creating a second Compass (and leaking its sensor registration)
    # when setupCompass() is called again by the async location callback after
    # onStart() has already created the first one.
    mm = re.search(r"(?m)^\.method private setupCompass\(\)V\r?\n.*?^\.end method", text, re.S)
    if not mm:
        raise RuntimeError("setupCompass() not found after start hook")
    sblock = mm.group(0)
    if ":cond_compass_need_create" not in sblock:
        g = re.search(r"(?m)^([ \t]*:goto_0[ \t]*\r?\n)", sblock)
        if not g:
            raise RuntimeError("setupCompass() :goto_0 anchor not found")
        fpos = sblock.find(
            "    invoke-virtual {p0}, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->fetch_GPS()V",
            g.end(),
        )
        if fpos < 0:
            raise RuntimeError("setupCompass() fetch_GPS() anchor not found for guard")
        guard = newline.join([
            "    iget-object v0, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->compass:Lcom/lhzl/fitpray/function/prayer/utiles/Compass;",
            "",
            "    if-eqz v0, :cond_compass_need_create",
            "",
            "    goto :cond_compass_ready",
            "",
            "    :cond_compass_need_create",
            "",
        ]) + newline
        ready = newline.join([
            "    :cond_compass_ready",
            "",
        ]) + newline
        sblock = sblock[: g.end()] + guard + sblock[g.end() : fpos] + ready + sblock[fpos:]
        text = text[: mm.start()] + sblock + text[mm.end() :]
        changed = True

    # setupCompass() is normally only reached from a GPS/geocoder callback or
    # an EventBus location update. When that callback does not fire (offline
    # geocoder, no fresh GPS fix) the Compass object was never created at all,
    # so onStart()/onResume() saw compass == null and did nothing. Create it
    # lazily in onStart() if it is still null; views are already initialised by
    # BaseFragment.onCreateView() -> init() before onStart().
    om = re.search(r"(?m)^\.method public onStart\(\)V\r?\n.*?^\.end method", text, re.S)
    if not om:
        raise RuntimeError("onStart() not found in " + str(path))
    oblock = om.group(0)
    if "->setupCompass()V" not in oblock:
        if ".locals 2" not in oblock:
            raise RuntimeError("Unexpected onStart() register frame (expected .locals 2)")
        compass_get = "    iget-object v0, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->compass:Lcom/lhzl/fitpray/function/prayer/utiles/Compass;"
        cpos = oblock.find(compass_get)
        if cpos < 0:
            raise RuntimeError("compass field access not found in onStart()")
        ensure = newline.join([
            "    iget-object v0, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->compass:Lcom/lhzl/fitpray/function/prayer/utiles/Compass;",
            "",
            "    if-nez v0, :cond_compass_ready",
            "",
            "    invoke-direct {p0}, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->setupCompass()V",
            "",
            "    :cond_compass_ready",
            "",
        ]) + newline
        oblock = oblock[:cpos] + ensure + oblock[cpos:]
        text = text[: om.start()] + oblock + text[om.end() :]
        changed = True

    if changed:
        write_text_file(path, text, had_bom)
        print("SMALI_PATCH: ensure/start Compass in TowardsFragment onStart()/setupCompass()")
    else:
        print("SMALI_PATCH: TowardsFragment compass hooks already present")
    return changed


def patch_towards_qibla(decoded_dir):
    """Fix the Qibla bearing and arrow rotation in TowardsFragment.

    1. fetch_GPS() only used the stored coordinates when one of lat/lon was
       non-zero, then fell to the GPS Location field. When no GPS fix existed it
       computed the bearing from (0, 0), which is ~58.5 degrees for the Kaaba
       and pointed the Qibla arrow to the wrong direction. Prefer
       locationLat/locationLng, then customCityBean, then the GPS Location.
       Skip saving anything when no valid coordinates exist yet.
    2. setLocationUpdate() sets locationLat/locationLng but did not always
       reach setupCompass() (the geocoder callback can return early), so the
       old wrong bearing stayed cached in SharedPreferences. Recompute there.
    3. adjustArrowQiblat() animated the qibla arrow to -azimuth (magnetic
       north) instead of kiblat - azimuth. Add the missing kiblat term so the
       arrow points at the Kaaba.
    """
    path = find_smali(decoded_dir, TOWARDS_SUFFIX)
    text, had_bom, newline = read_text_file(path)
    changed = False

    fm = re.search(r"(?m)^\.method public fetch_GPS\(\)V\r?\n.*?^\.end method", text, re.S)
    if not fm:
        raise RuntimeError("fetch_GPS() not found in " + str(path))
    fblock = fm.group(0)
    if ":cond_fetch_try_city" not in fblock:
        start = fblock.find("    .line 443")
        end = fblock.find("    :goto_0", start)
        if start < 0 or end < 0 or end <= start:
            raise RuntimeError("fetch_GPS() coordinate block anchor not found")
        old = fblock[start:end]
        for marker in ["locationLat", "locationLng"]:
            if marker not in old:
                raise RuntimeError("Unexpected fetch_GPS() coordinate block layout")
        new_lines = [
            "    .line 443",
            "    iget-wide v0, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->locationLat:D",
            "",
            "    iget-wide v2, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->locationLng:D",
            "",
            "    const-wide/16 v4, 0x0",
            "",
            "    cmpl-double v6, v0, v4",
            "",
            "    if-eqz v6, :cond_fetch_try_city",
            "",
            "    cmpl-double v6, v2, v4",
            "",
            "    if-eqz v6, :cond_fetch_try_city",
            "",
            "    goto :cond_fetch_coords_ok",
            "",
            "    :cond_fetch_try_city",
            "    iget-object v6, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->customCityBean:Lcom/lhzl/fitpray/function/prayer/bean/CustomCityBean;",
            "",
            "    if-eqz v6, :cond_fetch_try_location",
            "",
            "    invoke-virtual {v6}, Lcom/lhzl/fitpray/function/prayer/bean/CustomCityBean;->getLat()D",
            "",
            "    move-result-wide v0",
            "",
            "    invoke-virtual {v6}, Lcom/lhzl/fitpray/function/prayer/bean/CustomCityBean;->getLon()D",
            "",
            "    move-result-wide v2",
            "",
            "    cmpl-double v8, v0, v4",
            "",
            "    if-eqz v8, :cond_fetch_try_location",
            "",
            "    cmpl-double v8, v2, v4",
            "",
            "    if-eqz v8, :cond_fetch_try_location",
            "",
            "    goto :cond_fetch_coords_ok",
            "",
            "    :cond_fetch_try_location",
            "    iget-object v6, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->location:Landroid/location/Location;",
            "",
            "    if-eqz v6, :cond_fetch_no_coords",
            "",
            "    invoke-virtual {v6}, Landroid/location/Location;->getLatitude()D",
            "",
            "    move-result-wide v0",
            "",
            "    iget-object v6, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->location:Landroid/location/Location;",
            "",
            "    invoke-virtual {v6}, Landroid/location/Location;->getLongitude()D",
            "",
            "    move-result-wide v2",
            "",
            "    cmpl-double v8, v0, v4",
            "",
            "    if-eqz v8, :cond_fetch_no_coords",
            "",
            "    cmpl-double v8, v2, v4",
            "",
            "    if-eqz v8, :cond_fetch_no_coords",
            "",
            "    goto :cond_fetch_coords_ok",
            "",
            "    :cond_fetch_no_coords",
            "    return-void",
            "",
            "    :cond_fetch_coords_ok",
            "",
            "",
        ]
        fblock = fblock[:start] + newline.join(new_lines) + fblock[end:]
        text = text[: fm.start()] + fblock + text[fm.end() :]
        changed = True

    lm = re.search(r"(?m)^\.method public setLocationUpdate\(Lcom/lhzl/fitpray/event/LocationEvent;\)V\r?\n.*?^\.end method", text, re.S)
    if not lm:
        raise RuntimeError("setLocationUpdate() not found in " + str(path))
    lblock = lm.group(0)
    if ":cond_loc_compass_ready" not in lblock:
        anchor = re.search(
            r"([ \t]*iput-wide v4, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->locationLng:D[ \t]*\r?\n)",
            lblock,
        )
        if not anchor:
            raise RuntimeError("setLocationUpdate() locationLng anchor not found")
        if ".locals 10" not in lblock:
            raise RuntimeError("Unexpected setLocationUpdate() register frame (expected .locals 10)")
        recalc = newline.join([
            "",
            "    invoke-virtual {p0}, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->fetch_GPS()V",
            "",
            "    iget-object v0, p0, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->compass:Lcom/lhzl/fitpray/function/prayer/utiles/Compass;",
            "",
            "    if-nez v0, :cond_loc_compass_ready",
            "",
            "    invoke-direct {p0}, Lcom/lhzl/fitpray/function/prayer/fragment/TowardsFragment;->setupCompass()V",
            "",
            "    :cond_loc_compass_ready",
            "",
        ]) + newline
        lblock = lblock[: anchor.end(1)] + recalc + lblock[anchor.end(1) :]
        text = text[: lm.start()] + lblock + text[lm.end() :]
        changed = True

    am = re.search(r"(?m)^\.method public adjustArrowQiblat\(F\)V\r?\n.*?^\.end method", text, re.S)
    if not am:
        raise RuntimeError("adjustArrowQiblat() not found in " + str(path))
    ablock = am.group(0)
    if "add-float v3, v3, v0" not in ablock:
        old_line = "    neg-float v3, p1"
        if ablock.count(old_line) != 1:
            raise RuntimeError("adjustArrowQiblat() target rotation anchor not found uniquely")
        ablock = ablock.replace(
            old_line,
            old_line + newline + newline + "    add-float v3, v3, v0",
            1,
        )
        text = text[: am.start()] + ablock + text[am.end() :]
        changed = True

    if changed:
        write_text_file(path, text, had_bom)
        print("SMALI_PATCH: fixed Qibla bearing coordinates and arrow rotation")
    else:
        print("SMALI_PATCH: Qibla bearing/arrow already fixed")
    return changed


def patch_decoded(decoded_dir, allow_other_version=False):
    decoded_dir = Path(decoded_dir)
    remove_replaced_compass(decoded_dir)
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

    patch_resources(decoded_dir)
    patch_algorithm_list(decoded_dir)
    patch_params_choose(decoded_dir)
    patch_towards_compass(decoded_dir)
    patch_towards_qibla(decoded_dir)
    return patch_pray_fragment(decoded_dir, version_ok)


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
