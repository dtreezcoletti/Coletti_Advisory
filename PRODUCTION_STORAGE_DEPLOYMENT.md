# Coletti & Co. Production Storage Activation

Status: controlled deployment runbook
Current production backend: Supabase Storage
Production authorization: CLOSED until the storage and infrastructure gates pass

The Coletti & Co. Live workspace must not accept real records until this gate passes.

## Adopted storage model

The application stores original source bytes in private object storage over HTTPS.

- The application does not encrypt or decrypt document bytes.
- The application does not maintain document-encryption keys or derive per-object keys.
- The selected storage provider manages encryption at rest.
- The application calculates SHA-256 over original bytes and verifies the digest after authorized readback.
- Private buckets, authenticated access, engagement-scoped Storage RLS, and auditability remain mandatory.

This is an intentional removal of the application-level encryption layer. It does not mean public storage, anonymous access, or unprotected transport is acceptable.

## Supabase Storage configuration

The current Streamlit production runtime uses:

- STORAGE_BACKEND=supabase
- SUPABASE_URL using HTTPS
- SUPABASE_ANON_KEY
- SUPABASE_STORAGE_BUCKET=client-documents
- an authenticated Supabase user access token

The application uses a separate private published-reports bucket for report/publication state and final client-facing output paths.

Never place a Supabase service-role key in browser code or the client-facing application runtime. Storage operations must use the authenticated user's token and the project's publishable/anon key.

## Required bucket and policy controls

Before production activation, verify both buckets:

- client-documents is private;
- published-reports is private;
- anonymous reads and writes are denied;
- authenticated access is restricted by Storage RLS to the user's authorized organization and engagement;
- a user cannot read, write, list, overwrite, or delete objects belonging to an unauthorized engagement;
- the publication-state path is not exposed to client roles that should only receive approved published outputs;
- provider-managed encryption at rest is enabled and documented by the selected provider;
- HTTPS is used for every storage request.

Object paths include organization, engagement, and source identity. Path naming is not an authorization control by itself; Storage RLS and server-side authorization must enforce access.

## Source object behavior

Source records are organized by organization, engagement, and generated source ID.

Before upload, the application:

1. computes the SHA-256 digest of the original source bytes;
2. performs the configured intake/security checks;
3. uploads the original bytes over HTTPS to the private storage bucket;
4. disables upsert so an existing source object cannot be silently replaced;
5. records the storage URI and SHA-256 digest in the ColettiOS source registration;
6. reads the object through the authorized storage path when a working copy is requested;
7. verifies that the returned bytes reproduce the registered SHA-256 digest.

The application does not wrap source bytes in ciphertext and does not run a document decryption step.

## Publication state

Report/publication workflow state is stored as JSON in the private publication storage bucket under an engagement-scoped state path. The application does not encrypt this state separately.

The state remains protected by authenticated access, private bucket policy, engagement scoping, report fingerprints, review/approval separation, and client visibility rules.

## Optional GCS adapter

The repository contains a GCS storage adapter and provisioning scripts. The current Streamlit runtime selects Supabase Storage; the GCS scripts are not proof that GCS is the active production backend. Do not switch providers without a separate code/configuration change and provider-specific acceptance test.

The GCS adapter also stores original bytes and relies on GCS-managed encryption at rest, private bucket IAM, uniform bucket-level access, public-access prevention, versioning, and create-only writes.

## Legacy object migration warning

Objects written by the prior application-encryption implementation are not readable by the new source reader as original documents. The new reader verifies the returned bytes against the registered SHA-256 digest and rejects a legacy ciphertext object when the digest does not match.

Before deploying this revision against any existing bucket:

- inventory source and publication-state objects;
- confirm no application-encrypted objects remain, or complete a separately controlled one-time migration while the previous implementation and its key material are still available;
- verify migrated original bytes against the registered SHA-256;
- do not delete legacy key material until the inventory and any required migration are complete.

This repository change does not inspect or migrate live storage objects.

## Acceptance check

Production storage is considered ready only when all of the following are evidenced:

- both required buckets exist and are private;
- anonymous access is denied;
- Storage RLS permits only authenticated users with the correct organization/engagement authorization;
- cross-engagement read/write/list/delete attempts are denied;
- provider-managed encryption at rest is verified;
- HTTPS storage requests succeed;
- an authorized synthetic source upload stores the original bytes;
- duplicate source upload is rejected;
- authorized readback reproduces the exact SHA-256 digest registered in Core;
- publication-state JSON survives restart and remains inaccessible outside its authorized scope;
- backups and isolated restore reconstruct original source bytes and Core manifests;
- legacy application-encrypted objects have been inventoried and migrated or confirmed absent.

Do not switch APP_MODE to production solely because code-level storage tests pass. External bucket configuration, RLS policies, provider controls, and deployment credentials must also pass this acceptance check.
