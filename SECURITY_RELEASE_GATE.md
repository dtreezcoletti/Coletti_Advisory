# Authentication & Security Release Gate

Canonical model: ColettiOS Split-Plane Security Architecture v2.0
Commercial implementation: docs/SPLIT_PLANE_SECURITY_IMPLEMENTATION_v2.0.md
Production infrastructure/security gate: PRODUCTION_INFRASTRUCTURE_SECURITY_GATE_v2.0.md

## Architectural declaration

The September 3 embedded-v4-vault deployment topology is superseded. Coletti & Co. is the private client-data plane and ColettiOS is the private provenance/audit control plane. Original source bytes are stored in private object storage over HTTPS. Encryption at rest is delegated to the selected storage provider.

The application does not encrypt or decrypt source documents, maintain document-encryption keys, or derive per-object data keys. This is an intentional architecture decision, not an incomplete cryptographic implementation.

## Implemented controls

- secrets excluded from Git
- real login through Supabase Auth
- password verification delegated to the identity provider
- signed Supabase Auth session processing
- Supabase Auth token lifetime enforcement
- application session expiration and re-authentication lifecycle
- logout and server-side application authorization revocation
- RBAC enforcement
- engagement-level authorization
- authenticated upload pipeline
- SHA-256 source hashing over original bytes
- authenticated source-read path with SHA-256 verification
- private Supabase Storage requests use the authenticated user's access token
- HTTPS required for Supabase Storage and ColettiOS service endpoints
- application-managed document encryption and decryption removed
- report/publication state stored as JSON in the configured private storage bucket
- authenticated audit actor propagation into ColettiOS
- source mutation protection in ColettiOS
- production configuration preflight

## Production-verification controls still required

The following may have code/design support but are not PASS until exercised on the live production stack:

- production Supabase Auth provider and account registry;
- private Supabase Storage buckets for client documents and publication state;
- Storage RLS policies that enforce authenticated organization/engagement membership and reject cross-engagement access;
- provider-managed encryption-at-rest configuration for the selected storage provider;
- original-byte upload/readback with exact SHA-256 continuity into ColettiOS;
- create-only source upload and overwrite rejection;
- private HTTPS ColettiOS service;
- durable PostgreSQL persistence;
- multi-worker same-engagement transactional write proof;
- malware screening and quarantine path for untrusted uploads;
- applicable sensitive-data/PII handling policy;
- applicable retention/legal-hold/deletion controls;
- backup coverage for private storage objects and Core control-plane data;
- isolated restore;
- operational logging review;
- complete unrelated synthetic production E2E.

## Portal identity rule

The workspace selector is authorization, not identity. Users may only see engagements granted to their authenticated account.

## Production gate

Production mode fails closed unless required configuration and runtime controls are present. Real-client data remains prohibited until the full production infrastructure/security gate is PASS.

Synthetic mode remains intentionally available without OIDC so the public demonstration can be viewed without exposing approved client data. Demo uploads use ephemeral local storage and are synthetic-only.
