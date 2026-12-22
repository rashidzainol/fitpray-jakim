#!/usr/bin/env python3
"""Compile and run the JVM tests for JakimPrayer.

Uses small Android stubs (tests/stubs) and json-20240303.jar so the helper can
run on a desktop JVM. TestOnline also calls the live e-Solat endpoint; a
network failure there is reported but does not fail the suite.
"""

import argparse
import os
import shutil
import sys
from pathlib import Path

from project_tools import ROOT, find_android, find_jdk, run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jdk", help="JDK folder")
    parser.add_argument("--sdk", help="Android SDK folder")
    parser.add_argument("--android-jar", help="explicit android.jar")
    parser.add_argument("--out", default=str(ROOT / "build" / "test_classes"))
    parser.add_argument("--skip-online", action="store_true")
    args = parser.parse_args(argv)

    jdk = find_jdk(args.jdk)
    android = find_android(args.sdk, args.android_jar)
    java = jdk / ("java.exe" if (jdk / "java.exe").is_file() else "java")
    javac = jdk / ("javac.exe" if (jdk / "javac.exe").is_file() else "javac")
    json_jar = ROOT / "tests" / "lib" / "json-20240303.jar"
    if not json_jar.is_file():
        raise SystemExit("Missing test dependency: %s" % json_jar)

    out = Path(args.out).resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    sources = sorted(str(p) for p in (ROOT / "tests" / "stubs").rglob("*.java"))
    sources += [str(ROOT / "src" / "com" / "lhzl" / "fitpray" / "utils" / "JakimPrayer.java")]
    sources += [str(ROOT / "tests" / "src" / "com" / "lhzl" / "fitpray" / "utils" / "TestJakim.java")]
    sources += [str(ROOT / "tests" / "src" / "com" / "lhzl" / "fitpray" / "utils" / "TestOnline.java")]

    sep = os.pathsep
    compile_cp = sep.join([str(json_jar), str(android["android_jar"])])
    run(
        [
            javac,
            "-encoding", "UTF-8",
            "-source", "8",
            "-target", "8",
            "-Xlint:-options",
            "-cp", compile_cp,
            "-d", out,
        ]
        + sources
    )

    runtime_cp = sep.join([str(out), str(json_jar), str(android["android_jar"])])
    run(
        [java, "-Dfitpray.root=" + str(ROOT), "-cp", runtime_cp, "com.lhzl.fitpray.utils.TestJakim"]
    )
    if not args.skip_online:
        run(
            [java, "-Dfitpray.root=" + str(ROOT), "-cp", runtime_cp, "com.lhzl.fitpray.utils.TestOnline"]
        )
    print("TEST_SUITE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
