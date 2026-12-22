#!/usr/bin/env python3
"""Shared helpers for locating the JDK and Android SDK tools."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PACKAGE_NAME = "com.lhzl.fitpray"
VERSION_CODE = "47"
VERSION_NAME = "2.1.11"
MIN_SDK = "23"
TARGET_SDK = "36"
ANDROID_PLATFORM = "android-36"
BUILD_TOOLS_VERSION = "36.1.0"


def run(cmd, env=None, cwd=None):
    """Run a command, echo it, and raise on a non-zero exit code."""
    cmd = [str(c) for c in cmd]
    print("+ " + subprocess.list2cmdline(cmd))
    sys.stdout.flush()
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env)
    if result.returncode != 0:
        raise SystemExit("Command failed with exit code %d" % result.returncode)
    return result


def _exe(directory, name):
    directory = Path(directory)
    for candidate in (directory / (name + ".exe"), directory / name):
        if candidate.is_file():
            return candidate
    return None


def find_jdk(jdk_arg=None):
    """Return the bin directory that contains java/javac/keytool."""
    candidates = []
    if jdk_arg:
        p = Path(jdk_arg).expanduser()
        candidates += [p / "bin", p]
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]).expanduser() / "bin")
    javac = shutil.which("javac")
    if javac:
        candidates.append(Path(javac).resolve().parent)
    if shutil.which("java"):
        candidates.append(Path(shutil.which("java")).resolve().parent)
    for directory in candidates:
        if _exe(directory, "java") and _exe(directory, "javac"):
            return directory.resolve()
    raise SystemExit(
        "JDK 17+ not found. Set JAVA_HOME or pass --jdk <jdk-folder>."
    )


def _version_key(name):
    parts = []
    for token in name.replace("-", ".").split("."):
        parts.append((0, int(token)) if token.isdigit() else (1, token))
    return parts


def _sdk_candidates(sdk_arg=None):
    candidates = []
    if sdk_arg:
        candidates.append(Path(sdk_arg).expanduser())
    for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(key):
            candidates.append(Path(os.environ[key]).expanduser())
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Android" / "Sdk")
    home = Path.home()
    candidates += [
        home / "Android" / "Sdk",
        home / "Library" / "Android" / "sdk",
        home / "AppData" / "Local" / "Android" / "Sdk",
    ]
    seen = set()
    unique = []
    for c in candidates:
        try:
            resolved = c.resolve()
        except OSError:
            continue
        if resolved not in seen and resolved.is_dir():
            seen.add(resolved)
            unique.append(resolved)
    return unique


def find_android(sdk_arg=None, android_jar_arg=None, build_tools_arg=None):
    """Locate android.jar and the newest build-tools (d8, apksigner, zipalign, aapt2)."""
    sdk_dirs = _sdk_candidates(sdk_arg)

    android_jar = Path(android_jar_arg).expanduser() if android_jar_arg else None
    if android_jar is not None:
        if not android_jar.is_file():
            raise SystemExit("android.jar not found: %s" % android_jar)
        android_jar = android_jar.resolve()
    else:
        platforms = []
        for sdk in sdk_dirs:
            platform_root = sdk / "platforms"
            if platform_root.is_dir():
                for platform in platform_root.iterdir():
                    jar = platform / "android.jar"
                    if jar.is_file():
                        platforms.append((_version_key(platform.name), jar.resolve()))
        if not platforms:
            raise SystemExit(
                "android.jar not found. Set ANDROID_HOME/ANDROID_SDK_ROOT or pass --sdk."
            )
        exact = [jar for key, jar in platforms if jar.parent.name == ANDROID_PLATFORM]
        if exact:
            android_jar = exact[0]
        else:
            android_jar = sorted(platforms, key=lambda item: item[0])[-1][1]

    build_tools = None
    if build_tools_arg:
        build_tools = Path(build_tools_arg).expanduser()
        if not build_tools.is_dir():
            raise SystemExit("build-tools folder not found: %s" % build_tools)
        build_tools = build_tools.resolve()
    else:
        found = []
        for sdk in sdk_dirs:
            bt_root = sdk / "build-tools"
            if not bt_root.is_dir():
                continue
            for folder in bt_root.iterdir():
                if (folder / "lib" / "d8.jar").is_file() and (
                    folder / "lib" / "apksigner.jar"
                ).is_file() and _exe(folder, "zipalign"):
                    found.append((_version_key(folder.name), folder.resolve()))
        if not found:
            raise SystemExit(
                "Android build-tools (d8.jar, lib/apksigner.jar, zipalign) not found. "
                "Install build-tools %s or pass --build-tools <folder>."
                % BUILD_TOOLS_VERSION
            )
        exact = [folder for key, folder in found if folder.name == BUILD_TOOLS_VERSION]
        build_tools = exact[0] if exact else sorted(found, key=lambda item: item[0])[-1][1]

    d8_jar = build_tools / "lib" / "d8.jar"
    apksigner_jar = build_tools / "lib" / "apksigner.jar"
    zipalign = _exe(build_tools, "zipalign")
    aapt2 = _exe(build_tools, "aapt2")
    for required, label in ((d8_jar, "d8.jar"), (apksigner_jar, "apksigner.jar"), (zipalign, "zipalign")):
        if not required or not Path(required).is_file():
            raise SystemExit("Missing %s in build-tools %s" % (label, build_tools))
    return {
        "sdk_dirs": sdk_dirs,
        "android_jar": android_jar,
        "build_tools": build_tools,
        "d8_jar": d8_jar,
        "apksigner_jar": apksigner_jar,
        "zipalign": zipalign,
        "aapt2": aapt2,
    }
