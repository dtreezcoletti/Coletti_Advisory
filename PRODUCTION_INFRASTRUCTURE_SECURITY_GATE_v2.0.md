# Production Infrastructure & Security Gate v2.0

Status date: 2026-12-15
Owner: Coletti & Co. commercial deployment
Gate status: CLOSED — SYNTHETIC/DEMO ONLY
Canonical security authority: ColettiOS docs/CANONICAL_SECURITY_ARCHITECTURE_v2.0.md
Commercial implementation profile: docs/SPLIT_PLANE_SECURITY_IMPLEMENTATION_v2.0.md

## Purpose

This gate is the only path from code-ready software to authorization for real client records. Passing unit tests, having production-capable classes, or preserving historical v4 controls in documentation is not enough. Every mandatory production control must be live, configured, exercised and evidenced on the actual production stack.

## Operational completeness rule

- PASS / VERIFIED OPERATIONAL — successfully exercised in the environment where the control must operate, with acceptance evidence retained.
- IMPLEMENTED / NOT VERIFIED — code/configuration exists, but the real production path has not been proven.
- MISSING / FAILING — absent, incomplete, unsafe, or demonstrably failing.

No aggregate score can override one failed mandatory control.

## Architectural declaration

The September 3 embedded-v4-vault deployment topology is superseded by Split-Plane Security Architecture v2.0.

- Coletti & Co. is the private client-data plane: identity, authorization, intake, original source storage, provider-managed at-rest protection, publication state and client presentation.
- ColettiOS is the private provenance/control plane: hashes, source identity, evidence states, propositions, contradictions, reconciliations, conclusions, escalations, audit events and engagement manifests.
- Original source-file bytes do not enter Core persistence.
- The application does not perform document encryption/decryption or manage document-encryption keys.
- Historical v4 controls are mapped requirements, not a second live architecture.

## Infrastructure and security register

| ID | Control | Current status | Production acceptance evidence |
|---|---|---|---|
| PI-001 | Tested commercial release pinned by deployment shim | PASS / DESIGN | Verified release pin |
| PI-002 | Production startup preflight | PASS / CODE | Automated configuration tests |
| PI-003 | Real Supabase Auth identity provider | REQUIRED / NOT VALIDATED | Production login with valid token lifetime |
| PI-004 | Server-side authorization registry | REQUIRED / NOT VALIDATED | Approved registry + revocation test |
| PI-005 | Session TTL / reauthentication | REQUIRED / CODE READY | Expiry and re-login test |
| PI-006 | Private Supabase Storage buckets | REQUIRED / NOT VERIFIED | Live inspection confirms client-documents and published-reports are private |
| PI-007 | Engagement-scoped Supabase Storage RLS | REQUIRED / NOT VERIFIED | Authorized same-engagement access succeeds; anonymous and cross-engagement access fail |
| PI-008 | HTTPS and authenticated storage requests | PASS / CODE; LIVE PROOF REQUIRED | HTTPS-only configuration and authenticated write/read acceptance |
| PI-009 | Provider-managed encryption at rest | REQUIRED / PROVIDER VERIFICATION OPEN | Current provider configuration/service evidence confirms at-rest protection |
| PI-010 | Source SHA-256 continuity | PASS / CODE; LIVE PROOF REQUIRED | Exact original-byte readback digest matches the Core registered digest |
| PI-011 | Create-only source upload / overwrite protection | PASS / CODE; LIVE PROOF REQUIRED | Duplicate source write is rejected and original bytes remain unchanged |
| PI-012 | Private publication-state JSON storage | PASS / CODE; LIVE PROOF REQUIRED | State survives restart and remains inaccessible outside authorized engagement |
| PI-013 | Private HTTPS ColettiOS service | REQUIRED / NOT DEPLOYED | Health ready; missing/invalid token rejected; valid token accepted |
| PI-014 | Durable PostgreSQL Core persistence | REQUIRED / NOT DEPLOYED | Restart/redeploy persistence roundtrip |
| PI-015 | Same-engagement transactional Core writes | IMPLEMENTED / NOT VERIFIED | Multi-worker concurrent mutation test preserves all state/audit events |
| PI-016 | Different-engagement concurrency | IMPLEMENTED / NOT VERIFIED | Parallel synthetic engagements complete without global lock/cross-state |
| PI-017 | Engagement isolation | REQUIRED / CODE READY | Two-engagement negative authorization test on production path |
| PI-018 | Authenticated actor/session propagation | PASS / CODE; LIVE PROOF REQUIRED | Core audit event contains expected production identity context |
| PI-019 | Intake malware screening | REQUIRED / NOT YET VERIFIED | Known-safe and test-malicious synthetic artifacts route correctly; unsafe content cannot enter active review silently |
| PI-020 | Quarantine workflow | REQUIRED / NOT YET VERIFIED | Quarantined upload remains isolated and Core state reflects controlled quarantine path |
| PI-021 | Sensitive-data/PII handling policy | REQUIRED / POLICY/OPS OPEN | Synthetic sensitive-data test proves routing/handling without changing evidence truth |
| PI-022 | Retention / legal-hold controls | REQUIRED WHEN POLICY APPLIES / NOT VERIFIED | Hold prevents prohibited deletion; release/deletion is explicit and audited |
| PI-023 | Publication-state access and integrity | PASS / CODE; LIVE PROOF REQUIRED | Private engagement-scoped JSON state read/write and report fingerprint checks pass |
| PI-024 | Report review / approval / publish separation | PASS / CODE; LIVE PROOF REQUIRED | Changed approved draft cannot publish; client sees only published snapshot |
| PI-025 | Backup coverage for both planes | REQUIRED / NOT IMPLEMENTED | Provider-managed source-object backup/versioning + Core PostgreSQL included in independent recoverable backup |
| PI-026 | Isolated restore | REQUIRED / NOT RUN | Restore reconstructs exact original source bytes and Core manifest without overwriting production |
| PI-027 | Provider storage-key lifecycle / credential rotation | REQUIRED / NOT VERIFIED | Provider-managed at-rest key lifecycle and application storage-credential rotation are documented and tested; no app document key is used |
| PI-028 | Operational logging without secrets/client content | REQUIRED / NOT IMPLEMENTED | Controlled failure review verifies safe telemetry |
| PI-029 | Deployment rollback | PASS / DESIGN | Last known-good commercial release pin can be restored |
| PI-030 | Git/history exposure disposition | REQUIRED / OPEN-HIGH | LM-006 formally closed or accepted with documented remediation decision |
| PI-031 | Complete live production E2E | REQUIRED / NOT RUN | Unrelated synthetic engagement intake → analysis → review → publication → recovery succeeds without developer intervention |
| PI-032 | Explicit real-client authorization | REQUIRED / NOT AUTHORIZED | Real-client acceptance gate signed only after every applicable REQUIRED row is PASS |

## Required production configuration

The current commercial application expects these values outside source control:

- APP_MODE=production
- STORAGE_BACKEND=supabase
- COLETTIOS_BACKEND=http
- SUPABASE_URL using HTTPS
- SUPABASE_ANON_KEY
- SUPABASE_STORAGE_BUCKET
- COLETTIOS_API_URL using HTTPS
- COLETTIOS_API_TOKEN
- AUTHZ_REGISTRY_JSON
- SESSION_TTL_MINUTES
- Streamlit [auth] provider configuration and credentials

No application document-encryption key, key-derivation version, or ciphertext metadata is required.

No real secret values belong in Git, documentation, screenshots, ordinary logs, Core manifests or client-visible metadata. The Supabase service-role key must not be placed in the browser or client-facing runtime.

## Legacy object migration hold

A prior application-encryption implementation may have written ciphertext into an object-storage bucket. The current source reader expects original bytes and verifies them against the registered SHA-256 digest.

Before deploying this revision against an existing bucket, inventory source and publication-state objects. Any legacy application-encrypted objects must be migrated under a separately controlled procedure while the prior implementation and its key material are still available. Do not remove legacy key material until the inventory and any required migration are complete.

This code change does not inspect or migrate live storage objects.

## Production-path acceptance sequence

The gate cannot open until this exact synthetic sequence succeeds on the real production backends:

1. authenticate through production Supabase Auth;
2. resolve the identity through the production authorization registry;
3. prove an unauthorized engagement cannot be selected/read/written;
4. inspect both private buckets, Storage RLS policies, and provider-managed at-rest encryption configuration;
5. ingest a synthetic source through the normal authenticated intake path;
6. compute SHA-256 over the original source bytes;
7. run required scan/classification and quarantine logic;
8. write the original bytes over HTTPS to the authorized private engagement namespace with create-only behavior;
9. read the stored object back and reproduce the exact SHA-256 digest;
10. register the source hash/context through private HTTPS ColettiOS;
11. prove Core audit attribution and engagement identity;
12. concurrently submit multiple same-engagement Core mutations through more than one deployed worker and prove no lost updates;
13. concurrently operate a separate engagement and prove no cross-state/global lock;
14. restart/redeploy commercial and Core services and verify persistence;
15. create/review/approve/publish a synthetic report and prove unpublished/internal state is inaccessible to the client surface;
16. exercise required retention/hold controls;
17. restore both planes into an isolated recovery target;
18. reconcile restored source digest with restored Core source identity;
19. complete one unrelated synthetic engagement end to end without developer intervention;
20. retain the signed acceptance evidence.

## Release decision

Until all applicable REQUIRED controls are PASS, the application remains synthetic/demo only and must not receive real client, legal, medical, financial, employment, insurance, tax, identity or other confidential records.
