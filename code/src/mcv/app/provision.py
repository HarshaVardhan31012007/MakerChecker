"""Provision individual passwords for existing workspace accounts from a local terminal."""

import argparse
from getpass import getpass
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from mcv.app.accounts import hash_password, load_users


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New private JSON file")
    parser.add_argument("usernames", nargs="+", help="Account names from users.yaml")
    args = parser.parse_args(argv)
    names = args.usernames
    if len(set(names)) != len(names) or set(names) - {account["username"] for account in load_users()}:
        parser.error("Choose distinct, existing account names.")
    if args.output.exists():
        parser.error("The output file already exists.")
    credentials = {}
    for name in names:
        password = getpass(f"Password for {name}: ")
        if not password.strip() or len(password) > 1024 or password != getpass(f"Confirm password for {name}: "):
            parser.error("Passwords must match and contain 1 to 1024 characters.")
        credentials[name] = hash_password(password)
    # Publish a complete, owner-private file without replacing another administrator's work.
    tmp = NamedTemporaryFile(dir=args.output.parent, delete=False, mode="w", encoding="utf-8")
    try:
        with tmp:
            json.dump(credentials, tmp, indent=2)
            tmp.write("\n")
        os.link(tmp.name, args.output)
    finally:
        Path(tmp.name).unlink()
    print(f"Created credentials for {len(names)} accounts in {args.output}.")


if __name__ == "__main__":
    main()
