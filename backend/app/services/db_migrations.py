"""
Non-destructive PostgreSQL/PostGIS migration & rollback manager for JalDrishti.

Tracks ordered `.up.sql` and `.down.sql` migrations in `backend/db/migrations/`,
verifies non-destructive UP semantics (no TRUNCATE or table drops in forward migrations),
and applies/rolls back migrations via `schema_migrations` when PostgreSQL / Supabase
is configured.
"""

from __future__ import annotations

import logging
import os
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from ..core.supabase import get_postgres_connection, supabase

logger = logging.getLogger("jaldrishti.migrations")

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent.parent / "db" / "migrations"
DESTRUCTIVE_UP_PATTERNS = (
    re.compile(r"\bDROP\s+TABLE\b", re.IGNORECASE),
    re.compile(r"\bTRUNCATE\s+TABLE\b", re.IGNORECASE),
    re.compile(r"\bDROP\s+SCHEMA\b", re.IGNORECASE),
)


def list_migration_pairs(migrations_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Discover ordered migration pairs (`XXX_name.up.sql` + `.down.sql`) and validate safety."""
    target = Path(migrations_dir or MIGRATIONS_DIR)
    if not target.exists():
        return []

    up_files = sorted(target.glob("*.up.sql"))
    pairs: List[Dict[str, Any]] = []
    for up_path in up_files:
        version = up_path.name[: -len(".up.sql")]
        down_path = target / f"{version}.down.sql"
        up_sql = up_path.read_text(encoding="utf-8")
        down_sql = down_path.read_text(encoding="utf-8") if down_path.exists() else None
        destructive_hits = [pat.pattern for pat in DESTRUCTIVE_UP_PATTERNS if pat.search(up_sql)]

        pairs.append({
            "version": version,
            "upPath": str(up_path),
            "downPath": str(down_path) if down_path.exists() else None,
            "hasRollback": down_path.exists(),
            "nonDestructiveUp": len(destructive_hits) == 0,
            "destructivePatterns": destructive_hits,
            "upStatementsCount": sum(1 for s in up_sql.split(";") if s.strip()),
            "downStatementsCount": sum(1 for s in (down_sql or "").split(";") if s.strip()),
        })
    return pairs


_last_migration_result: Optional[Dict[str, Any]] = None


def get_migration_status() -> Dict[str, Any]:
    """Inspect available migrations and query applied versions from `schema_migrations` if connected."""
    pairs = list_migration_pairs()
    applied_versions: List[str] = []
    db_connected = False

    if supabase is not None:
        try:
            res = supabase.table("schema_migrations").select("version,description,applied_at").execute()
            if isinstance(res.data, list):
                applied_versions = [str(r["version"]) for r in res.data]
                db_connected = True
        except Exception:
            db_connected = False

    if not db_connected:
        conn = None
        try:
            conn = get_postgres_connection()
            if conn is not None:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT to_regclass('public.schema_migrations') IS NOT NULL;"
                    )
                    row = cur.fetchone()
                    if row and row[0]:
                        cur.execute("SELECT version FROM public.schema_migrations ORDER BY applied_at, version;")
                        applied_versions = [str(r[0]) for r in cur.fetchall()]
                        db_connected = True
        except Exception:
            pass
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    for p in pairs:
        p["applied"] = p["version"] in applied_versions

    out: Dict[str, Any] = {
        "migrationsDir": str(MIGRATIONS_DIR),
        "dbConnected": db_connected,
        "totalMigrations": len(pairs),
        "appliedCount": len(applied_versions),
        "appliedVersions": applied_versions,
        "migrations": pairs,
    }
    if _last_migration_result is not None:
        out["lastApplyResult"] = _last_migration_result
    return out


def load_migration_sql(version: str, direction: str = "up") -> str:
    """Load validated SQL text for a given migration version and direction ('up' or 'down')."""
    if direction not in ("up", "down"):
        raise ValueError("direction must be 'up' or 'down'.")
    target_file = MIGRATIONS_DIR / f"{version}.{direction}.sql"
    if not target_file.exists():
        raise FileNotFoundError(f"Migration SQL file not found: {target_file}")
    sql_text = target_file.read_text(encoding="utf-8")
    if direction == "up":
        for pat in DESTRUCTIVE_UP_PATTERNS:
            if pat.search(sql_text):
                raise ValueError(f"Forward migration '{version}' contains forbidden destructive pattern: {pat.pattern}")
    return sql_text


@contextmanager
def _managed_transaction(conn: Any) -> Iterator[None]:
    """
    Execute a block in a transaction without closing the connection on exit.
    In psycopg3, `with conn:` closes the connection on __exit__, so we use
    `conn.transaction()` (or explicit commit/rollback for DBAPI2 mocks).
    """
    tx_factory = getattr(conn, "transaction", None)
    if callable(tx_factory):
        with tx_factory():
            yield
        return

    try:
        yield
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise


def apply_pending_migrations() -> Dict[str, Any]:
    """
    Execute pending `.up.sql` migrations directly against `DATABASE_URL` PostgreSQL.
    Each migration runs inside its own transaction while keeping the connection open
    until all migrations complete, then notifies PostgREST to reload its schema cache.
    """
    global _last_migration_result
    pairs = list_migration_pairs()
    conn = get_postgres_connection()
    if conn is None:
        res = {
            "success": False,
            "applied": [],
            "skipped": [p["version"] for p in pairs],
            "error": "DATABASE_URL is not configured or psycopg is unavailable.",
        }
        _last_migration_result = res
        return res

    logger.info("Connection opened for database migrations (%d migration files found)", len(pairs))
    applied_now: List[str] = []
    skipped: List[str] = []
    current_version: Optional[str] = None
    try:
        with _managed_transaction(conn):
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS public.schema_migrations (
                        version TEXT PRIMARY KEY,
                        description TEXT,
                        applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute("SELECT version FROM public.schema_migrations;")
                already = {str(r[0]) for r in cur.fetchall()}

        for p in pairs:
            ver = p["version"]
            if ver in already:
                skipped.append(ver)
                continue
            current_version = ver
            sql_text = load_migration_sql(ver, direction="up")
            logger.info("Migration started: %s", ver)
            with _managed_transaction(conn):
                with conn.cursor() as cur:
                    cur.execute(sql_text)
                    logger.info("Statements executed for %s (%d chars)", ver, len(sql_text))
                    cur.execute(
                        "SELECT EXISTS (SELECT 1 FROM public.schema_migrations WHERE version = %s);",
                        (ver,),
                    )
                    recorded_row = cur.fetchone()
                    if not (recorded_row and recorded_row[0]):
                        cur.execute(
                            "INSERT INTO public.schema_migrations (version, description) VALUES (%s, %s) ON CONFLICT (version) DO NOTHING;",
                            (ver, f"Applied by JalDrishti migration runner ({ver})"),
                        )
            logger.info("Transaction committed for %s", ver)
            logger.info("Migration recorded: %s", ver)
            applied_now.append(ver)
            current_version = None

        if applied_now:
            try:
                with _managed_transaction(conn):
                    with conn.cursor() as cur:
                        cur.execute("NOTIFY pgrst, 'reload schema';")
                logger.info("PostgREST schema reload notified after %d migration(s)", len(applied_now))
            except Exception as notify_exc:
                logger.warning("PostgREST schema reload notification skipped: %s", notify_exc)

        res = {"success": True, "applied": applied_now, "skipped": skipped, "error": None}
        _last_migration_result = res
        return res
    except Exception as exc:
        logger.error("Migration failed at %s: %s", current_version or "bootstrap", exc)
        res = {"success": False, "applied": applied_now, "skipped": skipped, "error": str(exc)}
        _last_migration_result = res
        return res
    finally:
        try:
            conn.close()
            logger.info("Migration database connection closed")
        except Exception:
            pass


def apply_or_rollback_local_sqlite_check(version: str, direction: str = "up") -> Dict[str, Any]:
    """Validate and return execution plan for a migration when direct Postgres RPC execution isn't exposed."""
    sql_text = load_migration_sql(version, direction=direction)
    return {
        "version": version,
        "direction": direction,
        "validated": True,
        "statementLength": len(sql_text),
        "requiresDirectSqlExecution": supabase is None or os.getenv("SUPABASE_EXEC_SQL_RPC", "") == "",
        "sqlPreview": sql_text[:400],
    }
