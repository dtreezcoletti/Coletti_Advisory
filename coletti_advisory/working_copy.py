from __future__ import annotations

import hashlib
from typing import Any


class WorkingCopyUnavailable(RuntimeError):
    """Raised when an authorized workspace copy cannot be reconstructed safely."""


def _verify_digest(data: bytes, expected_digest: str) -> None:
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected_digest:
        raise WorkingCopyUnavailable("Source integrity verification failed; working copy was not opened.")


def read_source_for_working_copy(
    storage: Any,
    *,
    organization_id: str,
    engagement_id: str,
    source_id: str,
    filename: str,
    content_hash: str,
) -> bytes:
    """Read original source bytes into a transient, integrity-checked workspace copy.

    This function never modifies the authoritative object and never persists a
    duplicate. The caller must enforce the user's engagement permission before
    invoking it. Storage authorization is enforced by the configured backend.
    """
    if not content_hash:
        raise WorkingCopyUnavailable(
            "The source record has no content hash, so a verified working copy cannot be created."
        )

    reader = getattr(storage, "get", None)
    if not callable(reader):
        raise WorkingCopyUnavailable(
            "This storage backend does not expose a controlled source-read capability yet."
        )

    try:
        data = reader(
            organization_id=organization_id,
            engagement_id=engagement_id,
            source_id=source_id,
            filename=filename,
            content_hash=content_hash,
        )
    except Exception as exc:
        raise WorkingCopyUnavailable(
            "The configured storage reader could not open and verify this source."
        ) from exc

    if not isinstance(data, (bytes, bytearray)):
        raise WorkingCopyUnavailable("The configured storage reader returned an invalid source payload.")

    payload = bytes(data)
    _verify_digest(payload, content_hash)
    return payload
