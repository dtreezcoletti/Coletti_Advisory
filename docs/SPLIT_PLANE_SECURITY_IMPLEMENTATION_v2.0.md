# Coletti & Co. Split-Plane Security Implementation v2.0

Status: CONTROLLED IMPLEMENTATION PROFILE
Effective date: 2026-12-15
Canonical architecture authority: private ColettiOS docs/CANONICAL_SECURITY_ARCHITECTURE_v2.0.md
Production verification: CLOSED / SYNTHETIC-DEMO ONLY until all required gates pass

## Purpose

This document defines how the Coletti & Co. commercial application implements its side of the canonical ColettiOS Split-Plane Security Architecture v2.0.

The September 3 embedded-v4-vault deployment topology is superseded. Historical v4 controls remain security provenance and are mapped into the v2 control model; they are not an alternate production path.

## Canonical split

### Coletti & Co. — private client-data plane

Coletti & Co. owns:

- Supabase Auth identity and session lifecycle;
- server-side RBAC and engagement authorization;
- intake and client uploads;
- SHA-256 generation over original source bytes;
- intake scanning/quarantine policy;
- private Supabase Storage access and engagement-scoped object paths;
- provider-managed encryption-at-rest verification, retention/hold behavior and recovery;
- report/publication state stored as JSON in private object storage;
- client/employee/owner presentation and role-specific visibility;
- data-plane operational logging that excludes client content and secret values.

The application stores original source bytes as received. It does not encrypt or decrypt document bytes, derive per-object keys, or require an application-managed storage master key.

### ColettiOS — private provenance/control plane

ColettiOS owns:

- immutable source identity and source hash registration;
- evidence states and state history;
- source-linked propositions;
- contradiction preservation;
- reconciliation without silent promotion;
- reviewer conclusions;
- escalations;
- authenticated audit events;
- engagement manifests;
- domain-neutral invariants and adapter rules;
- transactional engagement persistence.

Original source-file bytes never enter Core persistence.

## Active storage path

The current Streamlit runtime selects Supabase Storage:

- source documents: private client-documents bucket;
- report/publication state: private published-reports bucket;
- storage requests: HTTPS with the authenticated user's Supabase access token and the project's publishable/anon key;
- source object path: organization / engagement / source ID;
- source upload: create-only behavior with upsert disabled;
- source integrity: SHA-256 calculated before upload and verified again after authorized readback.

The application also contains a GCS storage adapter, but the current runtime configuration and production preflight select Supabase Storage. The GCS provisioning scripts are not evidence that GCS is the active production backend.

## Storage protection model

The adopted model has four separate controls:

1. Transport protection: all storage requests use HTTPS/TLS.
2. Access protection: buckets remain private and provider-side Storage RLS policies enforce authenticated organization/engagement membership.
3. At-rest protection: encryption at rest is provided and managed by the storage provider. The provider's configuration and service guarantees must be verified independently.
4. Integrity protection: the application computes SHA-256 over the original bytes, records the digest in ColettiOS, and verifies the digest after an authorized read.

A private object path is not authorization by itself. Provider-side access policies and application authorization must both reject cross-engagement access.

The application does not use AES-GCM, HKDF, document-encryption nonces, application-managed source keys, ciphertext metadata, or a document decryption workflow. This is an intentional architecture decision. It does not remove HTTPS, private-bucket requirements, RLS, access auditing, source hashing, backups, or provider-managed encryption at rest.

## Publication state

Report review/approval/publication state is serialized as JSON and stored in the private publication-state object path within the configured publication bucket. The application does not encrypt this state separately.

The publication workflow remains protected by authenticated access, private bucket policy, organization/engagement scoping, report fingerprints, review/approval separation, and client visibility rules. A draft change does not silently replace an already published client snapshot.

## Cross-plane transaction law

A successful source intake is not complete merely because object storage accepted the bytes or Core accepted a hash.

The normal workflow must preserve a recoverable relationship among:

- original source object;
- exact SHA-256 digest;
- organization ID;
- engagement ID;
- source ID;
- Core registration/audit event;
- actor/session attribution.

The application must read the stored object through the authorized storage path and verify the exact SHA-256 before treating it as a valid working copy. If storage, readback verification, or Core registration fails, the workflow must surface an exception and route it to reconciliation/cleanup rather than silently claiming complete intake.

## Legacy-object migration warning

Objects written by a prior application-encryption implementation are not readable by this version as original documents. The new reader verifies the returned bytes against the registered SHA-256 and will reject legacy ciphertext when the digest does not match.

Before deploying this change against any existing bucket:

- inventory the relevant source and publication-state objects;
- confirm that no application-encrypted objects remain, or complete a separately controlled one-time migration while the previous implementation and its key material are still available;
- verify that the migrated original bytes reproduce the registered SHA-256;
- do not delete legacy key material until the inventory and any required migration are complete.

This repository change does not inspect or migrate live storage objects.

## Production certification requirements

Real-client authorization remains closed until production evidence proves at minimum:

- real Supabase Auth login, expiry and revocation;
- private buckets and engagement-scoped Storage RLS;
- provider-managed encryption at rest for the selected storage provider;
- cross-engagement authorization rejection;
- original-byte Supabase Storage write/read/hash verification;
- source hash continuity into Core;
- private Core authentication;
- concurrent Core writes without lost state;
- quarantine/malware handling for untrusted uploads;
- retention/hold behavior required by policy;
- backup and isolated restore of both planes;
- security-safe operational logging;
- report publication gates;
- one unrelated synthetic engagement through the entire live production path.

## Canonical rule

Coletti & Co. protects original client bytes through authenticated access, private storage, transport security, integrity verification, and provider-managed at-rest protection. ColettiOS protects provenance, analytical state and auditability. Neither layer may claim the other layer's control without verification.
