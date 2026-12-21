"""
Automated tests for JalDrishti PostgreSQL/PostGIS migration runner lifecycle.
Simulates psycopg3 connection semantics (`with conn:` closing on exit),
transaction rollbacks, unexpected connection drops, and direct Postgres status fallback.
"""

import logging
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, List, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services import db_migrations  # noqa: E402


class FakePsycopg3Cursor:
    def __init__(self, conn: "FakePsycopg3Connection"):
        self.conn = conn
        self._last_results: List[Tuple[Any, ...]] = []

    def __enter__(self):
        if self.conn.closed:
            raise RuntimeError("the connection is closed")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False

    def execute(self, sql: str, params: Optional[Tuple[Any, ...]] = None):
        if self.conn.closed:
            raise RuntimeError("the connection is closed")
        if self.conn.fail_on_sql_substring and self.conn.fail_on_sql_substring in sql:
            raise RuntimeError(f"simulated SQL failure on {self.conn.fail_on_sql_substring}")
        if self.conn.close_on_sql_substring and self.conn.close_on_sql_substring in sql:
            self.conn.closed = True
            raise RuntimeError("the connection is closed")

        self.conn.executed_sql.append(sql)
        normalized = " ".join(sql.split())
        if normalized.startswith("SELECT version FROM public.schema_migrations"):
            self._last_results = [(v,) for v in sorted(self.conn.applied_versions)]
        elif normalized.startswith("SELECT EXISTS (SELECT 1 FROM public.schema_migrations"):
            ver = params[0] if params else None
            self._last_results = [(ver in self.conn.applied_versions,)]
        elif normalized.startswith("SELECT to_regclass('public.schema_migrations')"):
            self._last_results = [(True,)]
        else:
            self._last_results = []
            for ver in (
                "001_initial_postgis",
                "002_ai_detections_and_spatial_queries",
                "003_supabase_storage_and_analytics",
                "004_service_role_grants_and_core_rpcs",
            ):
                if f"'{ver}'" in sql and "INSERT INTO public.schema_migrations" in sql:
                    self.conn.staged_versions.add(ver)

    def fetchall(self):
        return list(self._last_results)

    def fetchone(self):
        return self._last_results[0] if self._last_results else None


class FakePsycopg3Connection:
    """
    Mimics psycopg3 `Connection`:
    - `__exit__` closes the connection (which was the root cause when `with conn:` was used)
    - `transaction()` commits staged writes on clean exit or rolls back on exception without closing.
    """

    def __init__(
        self,
        initially_applied: Optional[List[str]] = None,
        fail_on_sql_substring: Optional[str] = None,
        close_on_sql_substring: Optional[str] = None,
    ):
        self.closed = False
        self.close_count = 0
        self.commit_count = 0
        self.rollback_count = 0
        self.applied_versions = set(initially_applied or [])
        self.staged_versions = set()
        self.executed_sql: List[str] = []
        self.fail_on_sql_substring = fail_on_sql_substring
        self.close_on_sql_substring = close_on_sql_substring

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        # psycopg3 Connection.__exit__ closes the connection!
        self.close()
        return False

    @contextmanager
    def transaction(self):
        if self.closed:
            raise RuntimeError("the connection is closed")
        self.staged_versions = set()
        try:
            yield
            if self.closed:
                raise RuntimeError("the connection is closed")
            self.applied_versions.update(self.staged_versions)
            self.staged_versions = set()
            self.commit_count += 1
        except Exception:
            self.staged_versions = set()
            self.rollback_count += 1
            raise

    def cursor(self):
        if self.closed:
            raise RuntimeError("the connection is closed")
        return FakePsycopg3Cursor(self)

    def commit(self):
        self.commit_count += 1

    def rollback(self):
        self.rollback_count += 1

    def close(self):
        if not self.closed:
            self.closed = True
            self.close_count += 1


def test_apply_pending_migrations_keeps_psycopg3_connection_open_across_all_migrations(monkeypatch, caplog):
    fake_conn = FakePsycopg3Connection()
    monkeypatch.setattr(db_migrations, "get_postgres_connection", lambda: fake_conn)
    monkeypatch.setattr(db_migrations, "_last_migration_result", None)

    with caplog.at_level(logging.INFO, logger="jaldrishti.migrations"):
        result = db_migrations.apply_pending_migrations()

    assert result["success"] is True
    assert result["error"] is None
    assert result["applied"] == [
        "001_initial_postgis",
        "002_ai_detections_and_spatial_queries",
        "003_supabase_storage_and_analytics",
        "004_service_role_grants_and_core_rpcs",
    ]
    assert result["skipped"] == []
    assert fake_conn.closed is True
    assert fake_conn.close_count == 1
    assert fake_conn.rollback_count == 0
    assert any("NOTIFY pgrst, 'reload schema'" in s for s in fake_conn.executed_sql)
    assert "Connection opened for database migrations" in caplog.text
    assert "Migration started: 001_initial_postgis" in caplog.text
    assert "Transaction committed for 003_supabase_storage_and_analytics" in caplog.text
    assert "Migration database connection closed" in caplog.text


def test_apply_pending_migrations_rolls_back_failed_migration_without_corrupting_prior(monkeypatch):
    fake_conn = FakePsycopg3Connection(fail_on_sql_substring="CREATE TABLE IF NOT EXISTS public.ai_detections")
    monkeypatch.setattr(db_migrations, "get_postgres_connection", lambda: fake_conn)
    monkeypatch.setattr(db_migrations, "_last_migration_result", None)

    result = db_migrations.apply_pending_migrations()

    assert result["success"] is False
    assert result["applied"] == ["001_initial_postgis"]
    assert "simulated SQL failure" in result["error"]
    assert "001_initial_postgis" in fake_conn.applied_versions
    assert "002_ai_detections_and_spatial_queries" not in fake_conn.applied_versions
    assert fake_conn.rollback_count == 1
    assert fake_conn.closed is True
    assert fake_conn.close_count == 1


def test_apply_pending_migrations_handles_unexpected_connection_closure(monkeypatch):
    fake_conn = FakePsycopg3Connection(close_on_sql_substring="CREATE TABLE IF NOT EXISTS public.storage_objects")
    monkeypatch.setattr(db_migrations, "get_postgres_connection", lambda: fake_conn)
    monkeypatch.setattr(db_migrations, "_last_migration_result", None)

    result = db_migrations.apply_pending_migrations()

    assert result["success"] is False
    assert result["applied"] == [
        "001_initial_postgis",
        "002_ai_detections_and_spatial_queries",
    ]
    assert "the connection is closed" in result["error"]
    assert fake_conn.rollback_count == 1
    assert fake_conn.closed is True


def test_get_migration_status_falls_back_to_direct_postgres_when_postgrest_fails(monkeypatch):
    class FailingPostgrest:
        def table(self, _name: str):
            raise RuntimeError("PGRST205 schema cache stale")

    fake_conn = FakePsycopg3Connection(
        initially_applied=[
            "001_initial_postgis",
            "002_ai_detections_and_spatial_queries",
            "003_supabase_storage_and_analytics",
            "004_service_role_grants_and_core_rpcs",
        ]
    )
    monkeypatch.setattr(db_migrations, "supabase", FailingPostgrest())
    monkeypatch.setattr(db_migrations, "get_postgres_connection", lambda: fake_conn)

    status = db_migrations.get_migration_status()

    assert status["dbConnected"] is True
    assert status["appliedCount"] == 4
    assert len(status["appliedVersions"]) == 4
    assert all(m["applied"] for m in status["migrations"])
    assert fake_conn.closed is True


def test_migration_004_grants_least_privilege_only_to_service_role():
    up_sql = db_migrations.load_migration_sql("004_service_role_grants_and_core_rpcs", "up")
    assert "GRANT USAGE ON SCHEMA public TO service_role" in up_sql
    for tbl in (
        "public.schema_migrations",
        "public.watersheds",
        "public.evidence_points",
        "public.ai_detections",
        "public.storage_objects",
        "public.satellite_scenes",
        "public.spectral_index_results",
        "public.change_detection_results",
    ):
        assert tbl in up_sql
    for fn in (
        "public.jaldrishti_find_nearby_assets(DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION, INTEGER)",
        "public.jaldrishti_locate_watershed(DOUBLE PRECISION, DOUBLE PRECISION)",
        "public.jaldrishti_watersheds_geojson()",
        "public.jaldrishti_evidence_geojson()",
        "public.jaldrishti_bbox_query(DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION)",
        "public.jaldrishti_intersect_polygon(JSONB)",
        "public.jaldrishti_ai_detections_geojson()",
    ):
        assert fn in up_sql
    assert "jaldrishti_intersect_polygon(TEXT)" not in up_sql
    assert "pg_get_function_identity_arguments" in up_sql
    assert "TO anon" not in up_sql
    assert "TO authenticated" not in up_sql


def test_migration_004_fails_loudly_when_required_rpc_missing(monkeypatch):
    fake_conn = FakePsycopg3Connection(
        initially_applied=[
            "001_initial_postgis",
            "002_ai_detections_and_spatial_queries",
            "003_supabase_storage_and_analytics",
        ],
        fail_on_sql_substring="jaldrishti_intersect_polygon(JSONB)",
    )
    monkeypatch.setattr(db_migrations, "get_postgres_connection", lambda: fake_conn)
    monkeypatch.setattr(db_migrations, "_last_migration_result", None)

    result = db_migrations.apply_pending_migrations()
    assert result["success"] is False
    assert "004_service_role_grants_and_core_rpcs" not in fake_conn.applied_versions
    assert fake_conn.rollback_count == 1
    assert fake_conn.closed is True


def test_postgis_live_status_reflects_rpc_permission_and_success(monkeypatch):
    from app.services import gis_postgis

    class PermissionDeniedRpc:
        def rpc(self, _name: str, _params: dict):
            raise RuntimeError("permission denied for table watersheds (42501)")

    monkeypatch.setattr(gis_postgis, "supabase", PermissionDeniedRpc())
    denied_status = gis_postgis.get_gis_status()
    assert denied_status["postgisLive"] is False
    assert denied_status["engine"] == "spatial_geojson_engine"

    class WorkingRpcResp:
        data = {"type": "FeatureCollection", "features": []}

    class WorkingRpcExec:
        def execute(self):
            return WorkingRpcResp()

    class WorkingRpcClient:
        def rpc(self, name: str, _params: dict):
            assert name == "jaldrishti_watersheds_geojson"
            return WorkingRpcExec()

    monkeypatch.setattr(gis_postgis, "supabase", WorkingRpcClient())
    live_status = gis_postgis.get_gis_status()
    assert live_status["postgisLive"] is True
    assert live_status["engine"] == "postgis_supabase"
