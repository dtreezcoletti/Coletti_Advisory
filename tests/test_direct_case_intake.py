from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_direct_case_request_is_public_and_consultation_is_optional():
    home = read("web/index.html")
    site = read("web/assets/site.js")
    contact = read("web/contact.html")
    consultation = read("web/consultation.html")
    direct = read("web/open-case.html")

    assert 'href="/open-case.html">Open a Case' in home
    assert '["Open a Case","/open-case.html"' in site
    assert 'href="/open-case.html">Open a Case' in site
    assert 'id="case-request"' in contact
    assert 'href="/open-case.html">open a case request directly' in consultation
    assert "A consultation is optional" in direct
    assert "No consultation appointment or consultation fee is required" in direct


def test_direct_case_entry_uses_secure_auth_and_preserves_return_route():
    direct = read("web/open-case.html")
    login = read("web/login/index.html")

    assert "signInWithOtp" in direct
    assert "shouldCreateUser:true" in direct
    assert "entry_source:'public_direct_case'" in direct
    assert "next=direct-case" in direct
    assert "next==='direct-case'" in login
    assert "/workspace/#/portal/case-request" in login
    assert "public_direct_case" in login


def test_direct_case_request_bypasses_consultation_but_keeps_owner_gates():
    app = read("web/assets/app.js")
    migration = read("supabase/migrations/20261008234632_enforce_active_signed_in_staff_for_golden_path_20261008.sql")

    assert "view==='case-request'" in app
    assert "id==='direct-case-form'" in app
    assert "entry_path:'DIRECT_CASE'" in app
    assert "admin_accept_intake_v1" in app
    assert "admin_accept_qualified_intake_v1" in app
    assert "admin_open_case_from_intake_v1" in app
    assert "controlled engagement agreement acceptance required before case opening" in migration
