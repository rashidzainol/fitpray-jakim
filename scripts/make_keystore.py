#!/usr/bin/env python3
"""Create the signing keystore and signing/keystore.properties.

Keep both files private: they are listed in .gitignore. Back them up: Android
only allows an in-place update of the mod when every release is signed with the
same key.
"""

import argparse
import getpass
import sys
from pathlib import Path

from project_tools import ROOT, find_jdk, run

DEFAULT_DN = (
    "CN=FITPRAY JAKIM Mod, OU=JAKIM, O=Personal, "
    "L=Kuala Lumpur, ST=Wilayah Persekutuan, C=MY"
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keystore", default=str(ROOT / "signing" / "fitpray-jakim.keystore"))
    parser.add_argument("--alias", default="fitpray")
    parser.add_argument("--password", help="store/key password (default: prompt)")
    parser.add_argument("--dname", default=DEFAULT_DN)
    parser.add_argument("--validity-days", type=int, default=10000)
    parser.add_argument("--jdk")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    ks_path = Path(args.keystore).expanduser().resolve()
    props_path = ks_path.parent / "keystore.properties"
    if ks_path.exists() and not args.force:
        raise SystemExit("Keystore already exists: %s (use --force to replace)" % ks_path)
    if props_path.exists() and not args.force:
        raise SystemExit("Properties already exist: %s (use --force to replace)" % props_path)
    ks_path.parent.mkdir(parents=True, exist_ok=True)

    password = args.password
    if password is None:
        password = getpass.getpass("New keystore password: ")
        confirm = getpass.getpass("Repeat password: ")
        if password != confirm:
            raise SystemExit("Passwords do not match")
    if len(password) < 6:
        raise SystemExit("Password must be at least 6 characters")

    jdk = find_jdk(args.jdk)
    keytool = jdk / ("keytool.exe" if (jdk / "keytool.exe").is_file() else "keytool")
    if ks_path.exists():
        ks_path.unlink()
    run(
        [
            keytool,
            "-genkeypair",
            "-keystore", ks_path,
            "-storetype", "PKCS12",
            "-storepass", password,
            "-keypass", password,
            "-alias", args.alias,
            "-keyalg", "RSA",
            "-keysize", "2048",
            "-validity", str(args.validity_days),
            "-dname", args.dname,
        ]
    )
    props_path.write_text(
        "storeFile=%s\nstorePassword=%s\nkeyAlias=%s\nkeyPassword=%s\n"
        % (ks_path.name, password, args.alias, password),
        encoding="utf-8",
        newline="\n",
    )
    try:
        props_path.chmod(0o600)
    except OSError:
        pass
    print("Wrote", ks_path)
    print("Wrote", props_path)
    print("Back up both files and never commit them.")


if __name__ == "__main__":
    sys.exit(main())
