from __future__ import annotations

import hashlib
import json
import requests
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Protocol


class PublicationStatus(str, Enum):
    DRAFT = "DRAFT"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    PUBLISHED = "PUBLISHED"
    REVOKED = "REVOKED"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def report_fingerprint(report: dict[str, Any]) -> str:
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(canonical).hexdigest()


@dataclass
class ReportPublicationRecord:
    report_type: str
    status: PublicationStatus = PublicationStatus.DRAFT
    revision: int = 1
    draft_hash: str = ""
    reviewed_by: str | None = None
    reviewed_at: str | None = None
    approved_by: str | None = None
    approved_at: str | None = None
    published_by: str | None = None
    published_at: str | None = None
    revoked_by: str | None = None
    revoked_at: str | None = None
    review_note: str | None = None
    published_snapshot: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "report_type": self.report_type,
            "status": self.status.value,
            "revision": self.revision,
            "draft_hash": self.draft_hash,
            "reviewed_by": self.reviewed_by,
            "reviewed_at": self.reviewed_at,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "published_by": self.published_by,
            "published_at": self.published_at,
            "revoked_by": self.revoked_by,
            "revoked_at": self.revoked_at,
            "review_note": self.review_note,
            "published_snapshot": self.published_snapshot,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ReportPublicationRecord":
        return cls(
            report_type=str(value["report_type"]),
            status=PublicationStatus(str(value.get("status", "DRAFT"))),
            revision=int(value.get("revision", 1)),
            draft_hash=str(value.get("draft_hash", "")),
            reviewed_by=value.get("reviewed_by"),
            reviewed_at=value.get("reviewed_at"),
            approved_by=value.get("approved_by"),
            approved_at=value.get("approved_at"),
            published_by=value.get("published_by"),
            published_at=value.get("published_at"),
            revoked_by=value.get("revoked_by"),
            revoked_at=value.get("revoked_at"),
            review_note=value.get("review_note"),
            published_snapshot=value.get("published_snapshot"),
        )


class PublicationStore(Protocol):
    def load(
        self,
        *,
        organization_id: str,
        engagement_id: str,
    ) -> dict[str, ReportPublicationRecord]: ...

    def save(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        records: dict[str, ReportPublicationRecord],
    ) -> None: ...


def _safe(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in str(value)).strip("._")
    if not cleaned:
        raise ValueError("Unsafe publication-state path component")
    return cleaned


def _serialize(records: dict[str, ReportPublicationRecord]) -> dict[str, Any]:
    return {key: value.as_dict() for key, value in records.items()}


def _deserialize(value: dict[str, Any]) -> dict[str, ReportPublicationRecord]:
    return {
        str(key): ReportPublicationRecord.from_dict(record)
        for key, record in value.items()
        if isinstance(record, dict)
    }


def _decode_records(payload: bytes) -> dict[str, ReportPublicationRecord]:
    try:
        decoded = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise RuntimeError("Stored publication state is not valid JSON") from exc
    if not isinstance(decoded, dict):
        raise RuntimeError("Stored publication state has an invalid structure")
    return _deserialize(decoded)


class LocalPublicationStore:
    """Ephemeral local publication state for synthetic/demo use only."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _path(self, organization_id: str, engagement_id: str) -> Path:
        return (
            self.root
            / _safe(organization_id)
            / _safe(engagement_id)
            / "publication-state.json"
        )

    def load(self, *, organization_id: str, engagement_id: str) -> dict[str, ReportPublicationRecord]:
        path = self._path(organization_id, engagement_id)
        if not path.exists():
            return {}
        return _decode_records(path.read_bytes())

    def save(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        records: dict[str, ReportPublicationRecord],
    ) -> None:
        path = self._path(organization_id, engagement_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(_serialize(records), sort_keys=True, default=str).encode("utf-8")
        temporary_path = path.with_suffix(".json.tmp")
        temporary_path.write_bytes(payload)
        temporary_path.replace(path)


class GoogleCloudPublicationStore:
    """Publication state in a private GCS bucket using provider-managed encryption at rest."""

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

    def _blob(self, organization_id: str, engagement_id: str):
        return self.bucket.blob(
            f"{_safe(organization_id)}/{_safe(engagement_id)}/_state/publication-state.json"
        )

    def load(self, *, organization_id: str, engagement_id: str) -> dict[str, ReportPublicationRecord]:
        blob = self._blob(organization_id, engagement_id)
        if not blob.exists(client=self.client):
            return {}
        blob.reload(client=self.client)
        metadata = dict(getattr(blob, "metadata", {}) or {})
        if (
            metadata.get("organization_id") != organization_id
            or metadata.get("engagement_id") != engagement_id
            or metadata.get("state_type") != "report-publication"
        ):
            raise RuntimeError("Stored publication state does not match the requested engagement")
        payload = blob.download_as_bytes()
        expected_digest = str(metadata.get("sha256") or "")
        if expected_digest and hashlib.sha256(payload).hexdigest() != expected_digest:
            raise RuntimeError("Stored publication state failed SHA-256 integrity verification")
        return _decode_records(payload)

    def save(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        records: dict[str, ReportPublicationRecord],
    ) -> None:
        blob = self._blob(organization_id, engagement_id)
        payload = json.dumps(_serialize(records), sort_keys=True, default=str).encode("utf-8")
        blob.cache_control = "no-store"
        blob.metadata = {
            "organization_id": organization_id,
            "engagement_id": engagement_id,
            "state_type": "report-publication",
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        blob.upload_from_string(payload, content_type="application/json")


def sync_drafts(
    records: dict[str, ReportPublicationRecord],
    report_bundle: dict[str, dict[str, Any]],
) -> dict[str, ReportPublicationRecord]:
    updated = dict(records)
    for report_type, report in report_bundle.items():
        fingerprint = report_fingerprint(report)
        record = updated.get(report_type)
        if record is None:
            updated[report_type] = ReportPublicationRecord(report_type=report_type, draft_hash=fingerprint)
            continue
        if record.draft_hash != fingerprint:
            record.revision += 1
            record.draft_hash = fingerprint
            record.status = PublicationStatus.DRAFT
            record.reviewed_by = None
            record.reviewed_at = None
            record.approved_by = None
            record.approved_at = None
            record.review_note = None
            # Preserve the last published snapshot, publication metadata, and any
            # revocation marker. A changed draft never changes client visibility.
    return updated


def send_to_review(record: ReportPublicationRecord, *, actor: str, note: str | None = None) -> None:
    if record.status not in {PublicationStatus.DRAFT, PublicationStatus.REVOKED}:
        raise ValueError("Only draft or revoked reports can enter review")
    record.status = PublicationStatus.IN_REVIEW
    record.reviewed_by = actor
    record.reviewed_at = utc_now_iso()
    record.review_note = note or None


def approve_report(record: ReportPublicationRecord, *, actor: str) -> None:
    if record.status != PublicationStatus.IN_REVIEW:
        raise ValueError("Report must be in review before approval")
    record.status = PublicationStatus.APPROVED
    record.approved_by = actor
    record.approved_at = utc_now_iso()


def publish_report(record: ReportPublicationRecord, *, actor: str, report: dict[str, Any]) -> None:
    if record.status != PublicationStatus.APPROVED:
        raise ValueError("Report must be approved before publication")
    if record.draft_hash != report_fingerprint(report):
        raise ValueError("Approved draft changed; return report to review")

    published_at = utc_now_iso()
    snapshot = json.loads(json.dumps(report, default=str))
    snapshot["document_status"] = "PUBLISHED"
    snapshot["publication"] = {
        "revision": record.revision,
        "published_by": actor,
        "published_at": published_at,
        "draft_hash": record.draft_hash,
    }
    record.published_snapshot = snapshot
    record.status = PublicationStatus.PUBLISHED
    record.published_by = actor
    record.published_at = published_at
    record.revoked_by = None
    record.revoked_at = None


def revoke_report(record: ReportPublicationRecord, *, actor: str) -> None:
    if record.published_snapshot is None:
        raise ValueError("No published report exists to revoke")
    record.status = PublicationStatus.REVOKED
    record.revoked_by = actor
    record.revoked_at = utc_now_iso()


def published_reports(records: dict[str, ReportPublicationRecord]) -> dict[str, dict[str, Any]]:
    return {
        report_type: record.published_snapshot
        for report_type, record in records.items()
        if record.revoked_at is None and record.published_snapshot is not None
    }


class SupabasePublicationStore:
    """Publication state in a private Supabase Storage bucket using JSON objects."""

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

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "apikey": self.anon_key,
        }

    def _path(self, organization_id: str, engagement_id: str) -> str:
        return (
            f"{_safe(organization_id)}/{_safe(engagement_id)}"
            "/_state/publication-state.json"
        )

    def load(self, *, organization_id: str, engagement_id: str) -> dict[str, ReportPublicationRecord]:
        path = self._path(organization_id, engagement_id)
        response = requests.get(
            f"{self.supabase_url}/storage/v1/object/{self.bucket_name}/{path}",
            headers=self._headers(),
            timeout=30,
        )
        if response.status_code == 404:
            return {}
        if response.status_code >= 400:
            raise RuntimeError(f"Supabase publication-state read failed (HTTP {response.status_code})")
        return _decode_records(response.content)

    def save(
        self,
        *,
        organization_id: str,
        engagement_id: str,
        records: dict[str, ReportPublicationRecord],
    ) -> None:
        path = self._path(organization_id, engagement_id)
        payload = json.dumps(_serialize(records), sort_keys=True, default=str).encode("utf-8")
        response = requests.post(
            f"{self.supabase_url}/storage/v1/object/{self.bucket_name}/{path}",
            headers={
                **self._headers(),
                "Content-Type": "application/json",
                "x-upsert": "true",
                "cache-control": "no-store",
            },
            data=payload,
            timeout=30,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Supabase publication-state write failed (HTTP {response.status_code})")
