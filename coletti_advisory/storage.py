from __future__ import annotations

import hashlib
import json
import re
import requests
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol
from uuid import uuid4


@dataclass(frozen=True)
class StoredObject:
    storage_uri: str
    content_hash: str


@dataclass(frozen=True)
class StorageVerificationResult:
    status: str
    checks: dict[str, bool]
    evidence: dict[str, str]

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "checks": dict(self.checks),
            "evidence": dict(self.evidence),
        }


class SecureStorage(Protocol):
    def put(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        source_id: str,
        filename: str,
        data: bytes,
    ) -> StoredObject: ...

    def get(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        source_id: str,
        filename: str,
        content_hash: str,
    ) -> bytes: ...


def _safe(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("._")
    if not cleaned:
        raise ValueError("Unsafe storage path component")
    return cleaned


def _source_object_name(organization_id: str, engagement_id: str, source_id: str) -> str:
    return "/".join(
        (
            _safe(organization_id),
            _safe(engagement_id),
            f"{_safe(source_id)}.blob",
        )
    )


def _verify_sha256(data: bytes, expected_digest: str) -> None:
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected_digest:
        raise ValueError("Stored source SHA-256 does not match the registered source hash")


def gcs_bucket_security_errors(bucket, *, client=None) -> list[str]:
    """Return fail-closed production bucket errors without exposing credentials."""
    try:
        bucket.reload(client=client)
    except Exception:
        return ["GCS bucket could not be inspected with the configured service account"]

    errors: list[str] = []
    iam = getattr(bucket, "iam_configuration", None)
    if not bool(getattr(iam, "uniform_bucket_level_access_enabled", False)):
        errors.append("GCS bucket must enforce uniform bucket-level access")

    public_access_prevention = str(getattr(iam, "public_access_prevention", "") or "").lower()
    if public_access_prevention != "enforced":
        errors.append("GCS bucket must enforce public access prevention")

    if not bool(getattr(bucket, "versioning_enabled", False)):
        errors.append("GCS bucket versioning must be enabled for recovery and overwrite protection")

    return errors


def verify_gcs_storage_roundtrip(
    *,
    bucket,
    client,
    organization_id: str,
    engagement_id: str,
) -> StorageVerificationResult:
    """Exercise the configured GCS bucket with synthetic bytes only.

    A PASS proves that the runtime can inspect the required bucket controls,
    write and read the original synthetic bytes, verify their SHA-256 and
    storage-scope metadata, and remove the exact probe generation. It does not
    prove authentication, Core persistence, backups, or complete production
    end-to-end acceptance.
    """
    source_id = f"SYS-STORAGE-PROBE-{uuid4().hex}"
    payload = (
        b"COLETTI & CO. SYNTHETIC PRODUCTION STORAGE PROBE\n"
        b"No real client, legal, medical, financial, or identifying data.\n"
        + source_id.encode()
    )
    digest = hashlib.sha256(payload).hexdigest()
    object_name = "/".join(
        (
            _safe(organization_id),
            _safe(engagement_id),
            "__system_lab__",
            f"{_safe(source_id)}.blob",
        )
    )
    blob = bucket.blob(object_name)

    checks: dict[str, bool] = {
        "bucket_security_controls": False,
        "source_write": False,
        "source_read": False,
        "content_integrity": False,
        "integrity_metadata": False,
        "probe_cleanup": False,
    }
    evidence: dict[str, str] = {
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "bucket": str(getattr(bucket, "name", "")),
        "probe_object": object_name,
        "sha256": digest,
    }

    uploaded_generation = None
    try:
        security_errors = gcs_bucket_security_errors(bucket, client=client)
        checks["bucket_security_controls"] = not security_errors
        if security_errors:
            evidence["bucket_gate"] = " | ".join(security_errors)
            return StorageVerificationResult("FAIL", checks, evidence)

        blob.cache_control = "no-store"
        blob.metadata = {
            "sha256": digest,
            "organization_id": organization_id,
            "engagement_id": engagement_id,
            "source_id": source_id,
            "probe": "system-lab-production-storage",
        }
        blob.upload_from_string(
            payload,
            content_type="application/octet-stream",
            if_generation_match=0,
        )
        checks["source_write"] = True

        blob.reload(client=client)
        uploaded_generation = getattr(blob, "generation", None)
        stored_metadata = dict(getattr(blob, "metadata", {}) or {})
        checks["integrity_metadata"] = (
            stored_metadata.get("sha256") == digest
            and stored_metadata.get("organization_id") == organization_id
            and stored_metadata.get("engagement_id") == engagement_id
            and stored_metadata.get("source_id") == source_id
        )

        downloaded = blob.download_as_bytes()
        checks["source_read"] = True
        checks["content_integrity"] = (
            downloaded == payload and hashlib.sha256(downloaded).hexdigest() == digest
        )
    except Exception as exc:
        evidence["error_type"] = exc.__class__.__name__
    finally:
        if uploaded_generation is not None:
            try:
                generation_blob = bucket.blob(object_name, generation=uploaded_generation)
                generation_blob.delete(if_generation_match=int(uploaded_generation))
                checks["probe_cleanup"] = True
            except Exception as exc:
                evidence["cleanup_error_type"] = exc.__class__.__name__

    status = "PASS" if all(checks.values()) else "FAIL"
    return StorageVerificationResult(status, checks, evidence)


class LocalDemoStorage:
    """Ephemeral local storage for synthetic/demo use only."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _path(self, organization_id: str, engagement_id: str, source_id: str) -> Path:
        return self.root / _safe(organization_id) / _safe(engagement_id) / f"{_safe(source_id)}.blob"

    def put(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        source_id: str,
        filename: str,
        data: bytes,
    ) -> StoredObject:
        digest = hashlib.sha256(data).hexdigest()
        target = self._path(organization_id, engagement_id, source_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            handle.write(data)
        return StoredObject(
            storage_uri=f"local-demo://{target.relative_to(self.root).as_posix()}",
            content_hash=digest,
        )

    def get(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        source_id: str,
        filename: str,
        content_hash: str,
    ) -> bytes:
        target = self._path(organization_id, engagement_id, source_id)
        try:
            data = target.read_bytes()
        except OSError as exc:
            raise RuntimeError("The source object is unavailable in local demo storage") from exc
        _verify_sha256(data, content_hash)
        return data


class GoogleCloudStorage:
    """Private GCS source storage using provider-managed encryption at rest."""

    def __init__(
        self,
        *,
        bucket_name: str,
        service_account_json: str,
    ) -> None:
        from google.cloud import storage
        from google.oauth2 import service_account

        info = json.loads(service_account_json)
        credentials = service_account.Credentials.from_service_account_info(info)
        self.client = storage.Client(project=info.get("project_id"), credentials=credentials)
        self.bucket = self.client.bucket(bucket_name)

        errors = gcs_bucket_security_errors(self.bucket, client=self.client)
        if errors:
            raise RuntimeError("Production GCS security gate closed: " + " | ".join(errors))

    def put(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        source_id: str,
        filename: str,
        data: bytes,
    ) -> StoredObject:
        digest = hashlib.sha256(data).hexdigest()
        object_name = _source_object_name(organization_id, engagement_id, source_id)
        blob = self.bucket.blob(object_name)
        blob.cache_control = "no-store"
        blob.metadata = {
            "sha256": digest,
            "organization_id": organization_id,
            "engagement_id": engagement_id,
            "source_id": source_id,
        }
        blob.upload_from_string(
            data,
            content_type="application/octet-stream",
            if_generation_match=0,
        )
        return StoredObject(
            storage_uri=f"gs://{self.bucket.name}/{object_name}",
            content_hash=digest,
        )

    def get(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        source_id: str,
        filename: str,
        content_hash: str,
    ) -> bytes:
        object_name = _source_object_name(organization_id, engagement_id, source_id)
        blob = self.bucket.blob(object_name)
        try:
            blob.reload(client=self.client)
            metadata = dict(getattr(blob, "metadata", {}) or {})
            data = blob.download_as_bytes()
        except Exception as exc:
            raise RuntimeError("The source object could not be read from private GCS storage") from exc

        expected = {
            "sha256": content_hash,
            "organization_id": organization_id,
            "engagement_id": engagement_id,
            "source_id": source_id,
        }
        if any(str(metadata.get(key) or "") != str(value) for key, value in expected.items()):
            raise ValueError("GCS source metadata does not match the requested source scope")
        _verify_sha256(data, content_hash)
        return data

    def verify_operational(
        self,
        *,
        organization_id: str,
        engagement_id: str,
    ) -> StorageVerificationResult:
        return verify_gcs_storage_roundtrip(
            bucket=self.bucket,
            client=self.client,
            organization_id=organization_id,
            engagement_id=engagement_id,
        )


class SupabaseStorage:
    """Authenticated private Supabase Storage using provider-managed encryption at rest."""

    def __init__(
        self,
        *,
        supabase_url: str,
        anon_key: str,
        access_token: str,
        bucket_name: str,
    ) -> None:
        self.supabase_url = supabase_url.rstrip("/")
        self.anon_key = anon_key
        self.access_token = access_token
        self.bucket_name = bucket_name
        if not self.anon_key:
            raise RuntimeError("Supabase publishable/anon key is required for storage")
        if not self.access_token:
            raise RuntimeError("Supabase Auth access token is required for storage")

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "apikey": self.anon_key,
        }

    def _object_name(self, organization_id: str, engagement_id: str, source_id: str) -> str:
        return _source_object_name(organization_id, engagement_id, source_id)

    def _object_url(self, object_name: str) -> str:
        return f"{self.supabase_url}/storage/v1/object/{self.bucket_name}/{object_name}"

    def put(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        source_id: str,
        filename: str,
        data: bytes,
    ) -> StoredObject:
        digest = hashlib.sha256(data).hexdigest()
        object_name = self._object_name(organization_id, engagement_id, source_id)
        headers = {
            **self._headers(),
            "Content-Type": "application/octet-stream",
            "x-upsert": "false",
            "cache-control": "no-store",
            "x-client-info": "coletti-co-production",
        }
        response = requests.post(
            self._object_url(object_name),
            headers=headers,
            data=data,
            timeout=60,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Supabase Storage upload failed (HTTP {response.status_code})")
        return StoredObject(
            storage_uri=f"supabase://{self.bucket_name}/{object_name}",
            content_hash=digest,
        )

    def get(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        source_id: str,
        filename: str,
        content_hash: str,
    ) -> bytes:
        object_name = self._object_name(organization_id, engagement_id, source_id)
        response = requests.get(
            self._object_url(object_name),
            headers=self._headers(),
            timeout=60,
        )
        if response.status_code == 404:
            raise FileNotFoundError("Supabase source object was not found")
        if response.status_code >= 400:
            raise RuntimeError(f"Supabase Storage read failed (HTTP {response.status_code})")
        data = response.content
        _verify_sha256(data, content_hash)
        return data
