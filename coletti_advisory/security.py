from __future__ import annotations

from collections.abc import Mapping


def validate_runtime(*, app_mode: str, storage_backend: str, core_backend: str, authenticated: bool) -> list[str]:
    errors: list[str] = []
    if app_mode == "production":
        if not authenticated:
            errors.append("Production mode requires authenticated identity")
        if storage_backend != "supabase":
            errors.append("Production mode requires private, durable Supabase Storage")
        if core_backend != "http":
            errors.append("Production mode requires the private ColettiOS service adapter")
    return errors


def validate_production_configuration(*, app_mode: str, config: Mapping[str, str]) -> list[str]:
    """Validate production secrets/config before constructing external backends.

    This is intentionally fail-closed. It validates presence and safe structure,
    but never logs or returns secret values. Document encryption is delegated to
    the storage provider; the application does not require a document key.
    """
    if app_mode != "production":
        return []

    errors: list[str] = []

    supabase_url = str(config.get("SUPABASE_URL", "")).strip()
    if not supabase_url.startswith("https://"):
        errors.append("SUPABASE_URL must use HTTPS")

    supabase_key = str(config.get("SUPABASE_ANON_KEY", "")).strip()
    if not supabase_key:
        errors.append("SUPABASE_ANON_KEY is required")

    storage_bucket = str(config.get("SUPABASE_STORAGE_BUCKET", "")).strip()
    if not storage_bucket:
        errors.append("SUPABASE_STORAGE_BUCKET is required")

    core_url = str(config.get("COLETTIOS_API_URL", "")).strip()
    if not core_url:
        errors.append("COLETTIOS_API_URL is required")
    elif not core_url.startswith("https://"):
        errors.append("COLETTIOS_API_URL must use HTTPS")

    core_token = str(config.get("COLETTIOS_API_TOKEN", "")).strip()
    if not core_token:
        errors.append("COLETTIOS_API_TOKEN is required")

    ttl_raw = str(config.get("SESSION_TTL_MINUTES", "480")).strip()
    try:
        ttl = int(ttl_raw)
        if not 5 <= ttl <= 1440:
            errors.append("SESSION_TTL_MINUTES must be between 5 and 1440")
    except ValueError:
        errors.append("SESSION_TTL_MINUTES must be an integer")

    return errors


SECURITY_CONTROLS = [
    ("Canonical split-plane security architecture v2", True),
    ("Secrets excluded from Git", True),
    ("Audit actors exist in ColettiOS", True),
    ("Commercial repo owns authentication and the private client-data plane", True),
    ("ColettiOS owns provenance/audit control plane", True),
    ("Streamlit browser session separation", True),
    ("Real login via Supabase Auth", True),
    ("Password verification delegated to Supabase Auth", True),
    ("Signed Supabase Auth session processing", True),
    ("Supabase Auth token lifetime enforcement", True),
    ("Application session expiration", True),
    ("Re-authentication lifecycle", True),
    ("Logout and application authorization revocation", True),
    ("RBAC enforcement", True),
    ("Engagement-level authorization", True),
    ("Authenticated source upload and retrieval path", True),
    ("HTTPS required for Supabase Storage and ColettiOS endpoints", True),
    ("Application-managed document encryption and key handling removed", True),
    ("SHA-256 source integrity hashing and readback verification", True),
    ("Private bucket and engagement-scoped Storage RLS live verification", False),
    ("Provider-managed at-rest encryption independently verified", False),
    ("Authenticated audit actor propagation", True),
    ("Production configuration preflight", True),
]
