"""
Healthcheck script for Docker HEALTHCHECK directive.

Checks:
1. SQLite database file exists and is readable.
2. Storage directory exists and is writable.
3. (Optional) Bot process is alive via /proc.

Exit code 0 = healthy, 1 = unhealthy.
"""

from __future__ import annotations

import os
import sys
import tempfile


def check() -> bool:
    db_path = os.getenv("DATABASE_PATH", "/data/bot.db")
    storage_path = os.getenv("STORAGE_PATH", "/storage/videos")

    # 1. Database file exists
    if not os.path.isfile(db_path):
        print(f"UNHEALTHY: database not found at {db_path}", file=sys.stderr)
        return False

    # 2. Storage directory exists and is writable
    if not os.path.isdir(storage_path):
        print(f"UNHEALTHY: storage dir missing: {storage_path}", file=sys.stderr)
        return False

    try:
        probe = os.path.join(storage_path, ".healthcheck_probe")
        with open(probe, "w") as f:
            f.write("ok")
        os.remove(probe)
    except OSError as exc:
        print(f"UNHEALTHY: storage not writable: {exc}", file=sys.stderr)
        return False

    print("HEALTHY", file=sys.stdout)
    return True


if __name__ == "__main__":
    sys.exit(0 if check() else 1)
