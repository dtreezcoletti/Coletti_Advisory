import hashlib

from coletti_advisory.storage import LocalDemoStorage


def test_storage_contract_uses_provider_boundary_and_source_hash(tmp_path):
    storage = LocalDemoStorage(tmp_path)
    payload = b"synthetic source payload"
    stored = storage.put(
        organization_id="org-1",
        engagement_id="eng-1",
        source_id="SRC-1",
        filename="synthetic.txt",
        data=payload,
    )

    object_path = tmp_path / "org-1" / "eng-1" / "SRC-1.blob"
    assert object_path.read_bytes() == payload
    assert stored.content_hash == hashlib.sha256(payload).hexdigest()
    assert set(stored.__dict__) == {"storage_uri", "content_hash"}
    assert not hasattr(storage, "master_key")
