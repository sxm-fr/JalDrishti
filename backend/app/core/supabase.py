"""
Supabase Database, Auth, and Storage Client Factory for JalDrishti.

Security model:
- Service role credentials (`SUPABASE_SERVICE_ROLE_KEY`, fallback `SUPABASE_KEY`)
  live ONLY in backend environment variables and must never be sent to frontend code.
- User-scoped operations use `get_supabase_user_client(access_token)` so Postgres RLS
  enforces `auth.uid()` ownership policies.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv

try:
    from supabase import Client, ClientOptions, create_client
except ImportError:  # pragma: no cover
    create_client = None
    Client = Any  # type: ignore[misc, assignment]
    ClientOptions = None

# Load environment variables from CWD, backend/.env, or project root .env
load_dotenv()
_backend_env = Path(__file__).resolve().parent.parent.parent / ".env"
if _backend_env.exists():
    load_dotenv(_backend_env)

SUPABASE_URL: Optional[str] = os.getenv("SUPABASE_URL") or None
# Backend service role key (preferred) or generic backend key
SUPABASE_SERVICE_ROLE_KEY: Optional[str] = (
    os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or None
)
SUPABASE_KEY: Optional[str] = SUPABASE_SERVICE_ROLE_KEY
SUPABASE_ANON_KEY: Optional[str] = os.getenv("SUPABASE_ANON_KEY") or None
DATABASE_URL: Optional[str] = os.getenv("DATABASE_URL") or None

supabase: Optional[Client] = None

if SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY and create_client is not None:
    try:
        if ClientOptions is not None:
            try:
                _opts = ClientOptions(postgrest_client_timeout=5, storage_client_timeout=5)
                supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, options=_opts)
            except TypeError:
                supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
        else:
            supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
    except Exception as err:
        print(f"Warning: Failed to initialize Supabase client: {err}")
else:
    print("Warning: Supabase credentials not found in environment. Supabase client is disabled.")


def is_supabase_configured() -> bool:
    """Return True when Supabase URL, backend key, and initialized client exist."""
    return bool(SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY and supabase is not None)


def get_supabase_admin_client() -> Optional[Client]:
    """Return the backend service-role Supabase client (never expose to frontend)."""
    return supabase


def get_supabase_user_client(access_token: str) -> Optional[Client]:
    """
    Create a short-lived Supabase client scoped to an authenticated user's JWT so
    Postgres Row Level Security (`auth.uid()`) governs access.
    """
    if not SUPABASE_URL or create_client is None:
        return None
    public_key = SUPABASE_ANON_KEY or SUPABASE_SERVICE_ROLE_KEY
    if not public_key or not access_token:
        return None
    try:
        if ClientOptions is not None:
            opts = ClientOptions(headers={"Authorization": f"Bearer {access_token}"})
            return create_client(SUPABASE_URL, public_key, options=opts)
        client = create_client(SUPABASE_URL, public_key)
        return client
    except Exception:
        return None


def verify_bearer_token(authorization_header: Optional[str]) -> Dict[str, Any]:
    """
    Verify an incoming `Authorization: Bearer <jwt>` header via Supabase Auth.

    Returns `{authenticated, userId, email, role, reason}` without raising on missing header,
    allowing callers to decide whether authentication is optional or mandatory.
    """
    if not authorization_header:
        return {"authenticated": False, "userId": None, "email": None, "role": "anonymous", "reason": "missing_header"}

    parts = authorization_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return {"authenticated": False, "userId": None, "email": None, "role": "anonymous", "reason": "malformed_bearer"}

    token = parts[1].strip()
    if supabase is None:
        return {"authenticated": False, "userId": None, "email": None, "role": "anonymous", "reason": "supabase_unconfigured"}

    try:
        user_resp = supabase.auth.get_user(token)
        user = getattr(user_resp, "user", None)
        if user is None and isinstance(user_resp, dict):
            user = user_resp.get("user")
        if user is None:
            return {"authenticated": False, "userId": None, "email": None, "role": "anonymous", "reason": "invalid_token"}

        uid = getattr(user, "id", None) if not isinstance(user, dict) else user.get("id")
        email = getattr(user, "email", None) if not isinstance(user, dict) else user.get("email")
        role = getattr(user, "role", "authenticated") if not isinstance(user, dict) else user.get("role", "authenticated")
        return {
            "authenticated": bool(uid),
            "userId": uid,
            "email": email,
            "role": role or "authenticated",
            "reason": None,
        }
    except Exception as exc:
        return {"authenticated": False, "userId": None, "email": None, "role": "anonymous", "reason": f"auth_error: {exc}"}


def get_postgres_connection():
    """
    Open a short-lived direct PostgreSQL connection using `DATABASE_URL` (backend-only).
    Enforces a 5s connect timeout and SSL (`sslmode=require`) for Supabase Postgres.
    Returns `None` if `DATABASE_URL` is unset or `psycopg` is unavailable.
    """
    db_url = os.getenv("DATABASE_URL") or DATABASE_URL
    if not db_url:
        return None
    try:
        import psycopg  # type: ignore
    except ImportError:
        return None
    kwargs: Dict[str, Any] = {"connect_timeout": 5}
    if "sslmode=" not in db_url and "localhost" not in db_url and "127.0.0.1" not in db_url:
        kwargs["sslmode"] = "require"
    return psycopg.connect(db_url, **kwargs)


def check_postgres_connectivity() -> Dict[str, Any]:
    """Probe direct PostgreSQL (`DATABASE_URL`) and PostGIS extension availability."""
    db_url = os.getenv("DATABASE_URL") or DATABASE_URL
    result: Dict[str, Any] = {
        "postgresConfigured": bool(db_url),
        "postgresDirectConnected": False,
        "postgisEnabled": False,
        "postgresError": None,
    }
    if not db_url:
        result["postgresError"] = "DATABASE_URL is not set in backend environment."
        return result
    conn = None
    try:
        conn = get_postgres_connection()
        if conn is None:
            result["postgresError"] = "psycopg driver is not installed."
            return result
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
            cur.fetchone()
            result["postgresDirectConnected"] = True
            cur.execute("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis');")
            row = cur.fetchone()
            result["postgisEnabled"] = bool(row and row[0])
    except Exception as exc:
        result["postgresError"] = str(exc)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return result


def check_supabase_connectivity() -> Dict[str, Any]:
    """
    Probe actual Supabase Postgres & Storage connectivity using the backend service-role client.
    Never exposes credentials or raw keys in output.
    """
    configured = is_supabase_configured()
    pg_status = check_postgres_connectivity()
    key_mode = (
        "service_role"
        if os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        else ("legacy_key" if os.getenv("SUPABASE_KEY") else "none")
    )
    status: Dict[str, Any] = {
        "configured": configured,
        "urlConfigured": bool(SUPABASE_URL),
        "keyMode": key_mode,
        "serviceRoleIsolated": True,
        "databaseConnected": False,
        "storageConnected": False,
        "databaseError": None,
        "storageError": None,
        **pg_status,
    }
    if not configured or supabase is None:
        status["databaseError"] = "SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY is not set in backend environment."
        status["storageError"] = status["databaseError"]
        return status

    try:
        supabase.table("watersheds").select("code").limit(1).execute()
        status["databaseConnected"] = True
    except Exception as exc:
        status["databaseError"] = str(exc)

    try:
        supabase.storage.list_buckets()
        status["storageConnected"] = True
    except Exception as exc:
        status["storageError"] = str(exc)

    return status
