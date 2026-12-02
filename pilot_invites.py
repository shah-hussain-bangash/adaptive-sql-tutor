"""Generate one-use pilot codes and a separate allowlist of their digests."""

import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
from secrets import token_urlsafe


CODE = re.compile(r"[A-Za-z0-9_-]{24}")


def digest(code):
    return sha256(code.encode("ascii")).hexdigest()


def load_allowlist(path):
    entries = Path(path).read_text(encoding="ascii").splitlines()
    if not entries or any(not re.fullmatch(r"[0-9a-f]{64}", entry) for entry in entries):
        raise ValueError("Invalid invite allowlist.")
    return frozenset(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--allowlist", type=Path, required=True)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("The number of codes must be positive.")
    codes = [token_urlsafe(18) for _ in range(args.count)]
    try:
        descriptor = os.open(args.allowlist, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="ascii") as file:
            file.writelines(f"{digest(code)}\n" for code in codes)
    except OSError as error:
        parser.exit(1, f"Could not create the allowlist: {error}\n")
    print("\n".join(codes))


if __name__ == "__main__":
    main()
