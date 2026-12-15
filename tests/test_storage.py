import hashlib

import pytest

from coletti_advisory.storage import (
    LocalDemoStorage,
    SupabaseStorage,
    gcs_bucket_security_errors,
    verify_gcs_storage_roundtrip,
)


class _FakeIAM:
    def __init__(self, *, uniform: bool, public_access_prevention: str):
        self.uniform_bucket_level_access_enabled = uniform
        self.public_access_prevention = public_access_prevention


class _FakeBlob:
    def __init__(self, bucket, name: str, generation=None):
        self.bucket = bucket
        self.name = name
        self.generation = generation
        self.metadata = {}
        self.cache_control = None

    def upload_from_string(self, data, *, content_type, if_generation_match):
        assert content_type == "application/octet-stream"
        assert if_generation_match == 0
        if self.name in self.bucket.objects:
            raise RuntimeError("object already exists")
        self.generation = self.bucket.next_generation
        self.bucket.next_generation += 1
        self.bucket.objects[self.name] = {
            "data": bytes(data),
            "metadata": dict(self.metadata),
            "generation": self.generation,
        }
        self.bucket.uploaded_history.append(bytes(data))

    def reload(self, client=None):
        record = self.bucket.objects[self.name]
        self.metadata = dict(record["metadata"])
        self.generation = record["generation"]

    def download_as_bytes(self):
        return self.bucket.objects[self.name]["data"]

    def delete(self, *, if_generation_match):
        record = self.bucket.objects[self.name]
        assert int(record["generation"]) == int(if_generation_match)
        del self.bucket.objects[self.name]


class _FakeBucket:
    def __init__(
        self,
        *,
        uniform: bool = True,
        public_access_prevention: str = "enforced",
        versioning_enabled: bool = True,
        reload_error: Exception | None = None,
    ):
        self.name = "synthetic-production-bucket"
        self.iam_configuration = _FakeIAM(
            uniform=uniform,
            public_access_prevention=public_access_prevention,
        )
        self.versioning_enabled = versioning_enabled
        self.reload_error = reload_error
        self.reload_calls = 0
        self.objects = {}
        self.uploaded_history = []
        self.next_generation = 1

    def reload(self, client=None):
        self.reload_calls += 1
        if self.reload_error:
            raise self.reload_error

    def blob(self, name: str, generation=None):
        return _FakeBlob(self, name, generation=generation)


def test_local_demo_storage_preserves_original_bytes_and_sha256(tmp_path):
    storage = LocalDemoStorage(tmp_path)
    data = b"synthetic confidential payload"
    result = storage.put(
        organization_id="org-1",
        engagement_id="eng-1",
        source_id="SRC-1",
        filename="record.txt",
        data=data,
    )
    stored = (tmp_path / "org-1" / "eng-1" / "SRC-1.blob").read_bytes()

    assert stored == data
    assert result.content_hash == hashlib.sha256(data).hexdigest()
    assert not hasattr(storage, "master_key")
    assert not hasattr(result, "encrypted")


def test_local_demo_storage_rejects_overwrite(tmp_path):
    storage = LocalDemoStorage(tmp_path)
    kwargs = {
        "organization_id": "org-1",
        "engagement_id": "eng-1",
        "source_id": "SRC-1",
        "filename": "record.txt",
        "data": b"original",
    }
    storage.put(**kwargs)
    with pytest.raises(FileExistsError):
        storage.put(**{**kwargs, "data": b"replacement"})


def test_local_demo_storage_reads_and_verifies_source_hash(tmp_path):
    storage = LocalDemoStorage(tmp_path)
    payload = b"synthetic source bytes"
    stored = storage.put(
        organization_id="org-1",
        engagement_id="eng-1",
        source_id="SRC-1",
        filename="record.txt",
        data=payload,
    )

    recovered = storage.get(
        organization_id="org-1",
        engagement_id="eng-1",
        source_id="SRC-1",
        filename="record.txt",
        content_hash=stored.content_hash,
    )
    assert recovered == payload

    with pytest.raises(ValueError, match="SHA-256"):
        storage.get(
            organization_id="org-1",
            engagement_id="eng-1",
            source_id="SRC-1",
            filename="record.txt",
            content_hash="0" * 64,
        )


def test_production_gcs_gate_accepts_required_bucket_controls():
    bucket = _FakeBucket()
    assert gcs_bucket_security_errors(bucket, client=object()) == []
    assert bucket.reload_calls == 1


def test_production_gcs_gate_rejects_public_or_nonversioned_bucket():
    bucket = _FakeBucket(
        uniform=False,
        public_access_prevention="inherited",
        versioning_enabled=False,
    )
    errors = gcs_bucket_security_errors(bucket)
    assert "GCS bucket must enforce uniform bucket-level access" in errors
    assert "GCS bucket must enforce public access prevention" in errors
    assert "GCS bucket versioning must be enabled for recovery and overwrite protection" in errors


def test_production_gcs_gate_fails_closed_when_bucket_cannot_be_inspected():
    bucket = _FakeBucket(reload_error=RuntimeError("permission denied"))
    assert gcs_bucket_security_errors(bucket) == [
        "GCS bucket could not be inspected with the configured service account"
    ]


def test_live_storage_roundtrip_verifies_original_bytes_hash_metadata_and_cleanup():
    bucket = _FakeBucket()
    result = verify_gcs_storage_roundtrip(
        bucket=bucket,
        client=object(),
        organization_id="org-production-test",
        engagement_id="eng-production-test",
    )

    assert result.status == "PASS"
    assert all(result.checks.values())
    assert result.evidence["bucket"] == bucket.name
    assert result.evidence["probe_object"].startswith(
        "org-production-test/eng-production-test/__system_lab__/"
    )
    assert len(result.evidence["sha256"]) == 64
    assert bucket.objects == {}
    assert len(bucket.uploaded_history) == 1
    assert bucket.uploaded_history[0].startswith(
        b"COLETTI & CO. SYNTHETIC PRODUCTION STORAGE PROBE"
    )


def test_live_storage_roundtrip_fails_closed_before_write_when_bucket_controls_fail():
    bucket = _FakeBucket(public_access_prevention="inherited")
    result = verify_gcs_storage_roundtrip(
        bucket=bucket,
        client=object(),
        organization_id="org-production-test",
        engagement_id="eng-production-test",
    )

    assert result.status == "FAIL"
    assert result.checks["bucket_security_controls"] is False
    assert result.checks["source_write"] is False
    assert bucket.uploaded_history == []


def test_supabase_storage_uploads_original_bytes_and_verifies_readback(monkeypatch):
    payload = b"original synthetic Supabase source bytes"
    calls = {}

    def fake_post(url, *, headers, data, timeout):
        calls["post"] = {"url": url, "headers": headers, "data": bytes(data), "timeout": timeout}
        return type("Response", (), {"status_code": 200})()

    def fake_get(url, *, headers, timeout):
        calls["get"] = {"url": url, "headers": headers, "timeout": timeout}
        return type("Response", (), {"status_code": 200, "content": payload})()

    monkeypatch.setattr("coletti_advisory.storage.requests.post", fake_post)
    monkeypatch.setattr("coletti_advisory.storage.requests.get", fake_get)

    storage = SupabaseStorage(
        supabase_url="https://project-ref.supabase.co",
        anon_key="synthetic-publishable-key",
        access_token="synthetic-user-access-token",
        bucket_name="client-documents",
    )
    stored = storage.put(
        organization_id="org-1",
        engagement_id="eng-1",
        source_id="SRC-1",
        filename="record.txt",
        data=payload,
    )

    assert calls["post"]["data"] == payload
    assert calls["post"]["headers"]["x-upsert"] == "false"
    assert calls["post"]["headers"]["Authorization"] == "Bearer synthetic-user-access-token"
    assert stored.content_hash == hashlib.sha256(payload).hexdigest()

    recovered = storage.get(
        organization_id="org-1",
        engagement_id="eng-1",
        source_id="SRC-1",
        filename="record.txt",
        content_hash=stored.content_hash,
    )
    assert recovered == payload
    assert calls["get"]["headers"]["apikey"] == "synthetic-publishable-key"


def test_supabase_storage_rejects_readback_hash_mismatch(monkeypatch):
    monkeypatch.setattr(
        "coletti_advisory.storage.requests.get",
        lambda *args, **kwargs: type("Response", (), {"status_code": 200, "content": b"altered bytes"})(),
    )
    storage = SupabaseStorage(
        supabase_url="https://project-ref.supabase.co",
        anon_key="synthetic-publishable-key",
        access_token="synthetic-user-access-token",
        bucket_name="client-documents",
    )
    with pytest.raises(ValueError, match="SHA-256"):
        storage.get(
            organization_id="org-1",
            engagement_id="eng-1",
            source_id="SRC-1",
            filename="record.txt",
            content_hash=hashlib.sha256(b"original bytes").hexdigest(),
        )
