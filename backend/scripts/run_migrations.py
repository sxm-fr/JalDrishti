"""CLI helper to apply pending PostgreSQL/PostGIS migrations via DATABASE_URL."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.db_migrations import apply_pending_migrations, get_migration_status  # noqa: E402


def main() -> int:
    result = apply_pending_migrations()
    status = get_migration_status()
    print(json.dumps({"migrationRun": result, "status": status}, indent=2))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
