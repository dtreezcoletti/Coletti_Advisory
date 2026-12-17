from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "web" / "assets" / "app.js"
OWNER_MODULE = ROOT / "web" / "assets" / "owner_executive_v1.js"
GOVERNANCE_MODULE = ROOT / "web" / "assets" / "owner_governance_v1.js"
WORKSPACE = ROOT / "web" / "workspace" / "index.html"
MIGRATION = ROOT / "supabase" / "migrations" / "20261002210000_production_truth_and_function_hardening_v1.sql"


def test_owner_landing_and_navigation_are_separated_from_admin():
    app = APP.read_text(encoding="utf-8")
    assert "OWNER_NAV_GROUPS" in app
    assert "ADMIN_NAV_GROUPS" in app
    assert "EXECUTIVE COCKPIT" in app
    assert "BUSINESS OPERATIONS" in app
    assert "BACK OFFICE" in app
    assert "COMPANY GOVERNANCE" in app
    assert "TECHNOLOGY & INFRASTRUCTURE" in app
    assert "state.profile?.role==='owner'" in app
    assert "go('/admin/today')" in app


def test_new_owner_pages_require_owner_and_use_server_authorized_snapshot():
    app = APP.read_text(encoding="utf-8")
    owner = OWNER_MODULE.read_text(encoding="utf-8")
    migration = MIGRATION.read_text(encoding="utf-8")
    assert "function requireOwner()" in app
    assert "if(!requireOwner()) return ''" in app
    assert "owner_implementation_snapshot" in owner
    assert "if not private.has_role(array['owner']::text[]) then" in migration


def test_owner_executive_pages_are_read_only_and_do_not_create_parallel_state():
    owner = OWNER_MODULE.read_text(encoding="utf-8")
    for forbidden in (".insert(", ".update(", ".delete(", ".upsert(", ".storage.", "functions.invoke"):
        assert forbidden not in owner
    assert "owner_attention" in owner
    assert "matter_review_pipeline" in owner
    assert "implementation" in owner
    assert "dispatcher" in owner


def test_owner_status_distinguishes_evidence_states_and_never_infers_zero_on_error():
    owner = OWNER_MODULE.read_text(encoding="utf-8")
    for state in ("VERIFIED", "REGISTERED", "UNVERIFIED", "BLOCKED", "NOT_READY"):
        assert state in owner
    assert "No metrics are inferred when the authoritative source cannot be read." in owner
    assert "Counts and operational status are unavailable" in owner


def test_deferred_interactions_are_not_added_to_the_owner_executive_pages():
    owner = OWNER_MODULE.read_text(encoding="utf-8")
    assert "no approve, reject, send, assign, or release controls" in owner.lower()
    assert "<button" not in owner.lower()
    assert "global search" not in owner.lower()
    assert "notifications" not in owner.lower()
    assert "command bar" not in owner.lower()


def test_owner_governance_pages_are_wired_into_the_unified_workspace_without_duplicate_navigation():
    workspace = WORKSPACE.read_text(encoding="utf-8")
    governance = GOVERNANCE_MODULE.read_text(encoding="utf-8")
    assert '/assets/owner_governance_v1.js' in workspace
    assert "if ($('.workspace-sidebar')) return '';" in governance
    assert "if ($('.workspace-sidebar')) return;" in governance
    assert "owner-governance-shell" in governance
    assert "if (!$('#main')?.querySelector('.owner-governance-shell')) schedule();" in governance
