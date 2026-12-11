# Coletti & Co. Operational Website

This directory is the canonical production application surface for Coletti & Co. It contains the public website, the single secure authentication/recovery entry, and one authenticated workspace shell for client, employee, and owner/admin experiences backed by Supabase. The prior Python/Streamlit generation is not part of the production request path.

## Surfaces

### Public
- Home
- Open a Case (direct case request; consultation optional)
- Services
- How It Works
- About
- Professional Referral Partners
- Pricing & Engagement
- Security & Privacy
- FAQ
- Contact / Request Consultation
- Privacy Notice
- Terms
- Professional Services Disclaimer

### Client portal
- Passwordless secure sign-in
- Intake
- Identity/contact profile
- Engagement acknowledgment / e-sign placeholder
- Private document upload
- Document requests
- Client-visible case timeline
- Client messaging
- Meeting requests
- Invoices/payment links
- Published reports with short-lived signed download URLs
- Support requests

### Employee workspace
- Assigned cases
- Intake review
- Document completeness
- Evidence/provenance work items
- Contradiction and reconciliation queues
- Review narratives
- Client document requests/deadlines
- Private case notes
- QA checklist
- Publication handoff

### Owner/admin command center
- Users and roles
- Case assignment
- Application audit trail
- Access model
- Services/pricing
- Template catalog
- Publication controls
- Analytics/KPIs
- Billing overview
- Referral pipeline
- Capacity/workload
- System health
- Security alerts
- Backup/recovery status
- Settings

## Canonical routing contract

The production frontend is a single-host application. The canonical public host is `https://colettico.com`, the canonical secure sign-in/recovery route is `https://colettico.com/login/`, and the authenticated application shell is `https://colettico.com/workspace/`.

Direct case requests start at `https://colettico.com/open-case.html` and continue through the authenticated `#/portal/case-request` route.

Convenience paths under the canonical host are supported:
- `https://colettico.com/portal/` → compatibility redirect to `/workspace/`
- `https://colettico.com/owner/` → compatibility redirect to `/workspace/`
- `https://colettico.com/recovery/` and `/reset-password/` → compatibility redirects to `/login/` preserving recovery parameters

A separate `portal.colettico.com` hostname is **not** an application requirement. It must not be published or treated as operational unless DNS and the hosting provider are explicitly configured for that hostname. The application uses hash routes so authenticated users remain on the canonical host.

After authentication, UI routing is role-aware:
- `owner` / `admin` → `#/admin/home`
- `analyst` / `reviewer` → `#/workspace/home`
- `client` → client portal routes

The routing layer does not grant access. Supabase Auth, authoritative roles, RLS, case membership, and staff assignment remain the authorization controls.

## Backend

Supabase project: `Colettico` (`lepdppbygnevzcquvmtt`)

Applied migrations:
- `20260907024453 operational_frontend_v1`
- `20260907024722 operational_frontend_hardening_v1`
- `20260907024940 operational_frontend_admin_role_rpc_v1`
- `20260907025545 role_rpc_security_invoker_v1`

The operational website does **not** replace the authoritative ColettiOS institutional registry. The existing registry remains the source of truth for CLIENT → CASE → SOURCE → PROPOSITION → REVIEW → FINDING → REPORT. The website adds workflow and delivery state around that ladder.

The direct case request path uses the existing authenticated `intake_submissions` workflow. It records a submitted intake marked `contact.entry_path = DIRECT_CASE`; it does not create a Client or live Case on submission. Owner/Admin may accept the request through the existing `admin_accept_intake_v1` path without a consultation assessment. Acceptance queues pricing and contract preparation. Live case opening still requires controlled engagement acceptance and the existing Owner/Admin case-opening action.

## Security model

- Browser code uses only the Supabase publishable key.
- Never put a service-role or `sb_secret_` key in `web/`.
- Client data is protected by row-level security, case membership, and authenticated identity.
- Staff case work is protected by case assignment.
- Internal case notes, internal evidence work items, review narratives, QA, and publication handoff are not available through client policies.
- Final client downloads come only from the private `published-reports` bucket and use short-lived signed URLs.
- Client documents use the private `client-documents` bucket.
- Operational mutations create audit events with sensitive free-text fields removed from the safe audit snapshot.
- The mirrored `profiles.role` value is for UI display. Authorization truth remains in `private.user_roles`.
- Admin role changes use the `admin_set_user_role` RPC as `SECURITY INVOKER`; admin-only RLS on the private role table remains the enforcement boundary and the last active owner cannot be demoted.

## Current activation note

Supabase Auth users and owner-role records now exist, and a real owner account has completed a successful sign-in. An additional unconfirmed owner record remains present and must be reviewed through the human identity/security gate before any demotion or deletion. Do not implement a public “first user becomes owner” bootstrap flow and do not automatically remove owner identities.

The internal `registry`, `dispatcher`, and `chapter2_private` schemas intentionally remain closed to the browser `anon` and `authenticated` roles. RLS-without-policy notices on those sealed schemas are not evidence of browser exposure by themselves; schema usage remains denied. Public browser-facing tables must continue to have explicit RLS policies.

## Sites/static deployment

The site is intentionally build-free: serve `web/` as the static document root. `index.html` is the public site, `login/index.html` is the sole auth/recovery UI, and `workspace/index.html` is the sole authenticated application shell. Hash routing selects client, employee, or admin views inside that same shell.

Before external commercial launch, complete these gates:
1. Resolve the unconfirmed/secondary owner identity through the human security gate.
2. Verify Supabase Auth email/magic-link configuration and allowed redirect URLs for the production domain.
3. Replace the engagement acknowledgment placeholder with the approved controlled engagement/e-sign workflow.
4. Configure the actual payment provider URLs/webhooks.
5. Connect Google Calendar/Gmail/Drive only after authorization and audit boundaries are approved.
6. Finalize controlled privacy, retention, incident-response, terms, and jurisdiction-specific legal language.
7. Perform browser/role acceptance tests with separate client, analyst, reviewer, and owner accounts.
8. If `portal.colettico.com` is desired, configure DNS/hosting explicitly and test it before publishing the hostname.

## Service boundary

Coletti & Co. is not a law firm, accounting firm, or investigative agency. The website must not imply otherwise. No certification, regulatory designation, security certification, or compliance status should be claimed unless it has actually been established and documented.
