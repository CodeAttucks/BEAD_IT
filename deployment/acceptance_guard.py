"""Prevent the destructive acceptance suite from targeting the pilot database."""
import os
import sys
from urllib.parse import urlsplit

def main():
    for key in ("DATABASE_URL", "TEST_ADMIN_DATABASE_URL"):
        target = urlsplit(os.environ.get(key, ""))
        if target.hostname != "acceptance-db" or target.path != "/beadit_acceptance":
            raise SystemExit(f"Unsafe acceptance database configuration: {key}")
    if len(sys.argv) < 2:
        raise SystemExit("Missing acceptance command")
    os.execvp(sys.argv[1], sys.argv[1:])

if __name__ == "__main__":
    main()
