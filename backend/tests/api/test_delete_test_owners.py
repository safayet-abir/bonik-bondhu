"""CLI delete-test-owners: removes only non-demo owners with @example.com emails (E2E/live test accounts) and
everything under their profiles, incl. a lender's consent request on them. DEMO data, lenders and other owners stay."""
from __future__ import annotations

from sqlalchemy import create_engine, text

from app import demo
from app.cli import main as cli
from tests.helpers import PASSWORD, create_lender, create_profile, login, owner, register

DEMO_PW = "test-only-demo-2026"  # isolated test DB only


def users(url: str) -> int:
    engine = create_engine(url)
    with engine.connect() as conn:
        n = conn.execute(text("SELECT count(*) FROM users")).scalar_one()
    engine.dispose()
    return n


def test_deletes_only_test_owners(clean_db: str, make_client) -> None:
    engine = create_engine(clean_db)
    with engine.begin() as conn:
        demo.seed(conn, DEMO_PW)
    engine.dispose()

    t = make_client()
    owner(t, 1)  # owner1@example.com
    p = create_profile(t, "Scenario Shop")
    r = t.post(f"/api/v1/profiles/{p['id']}/transactions",
               json={"txn_type": "sale_cash", "amount": "500", "value_date": "2026-12-01"})
    assert r.status_code == 201, r.text
    lender = make_client()
    login(lender, "01900000101", DEMO_PW)  # DEMO lender asks for the test owner's case
    assert lender.post("/api/v1/lender/access-requests", json={
        "share_code": p["share_code"], "requested_sections": ["profile_summary", "financing_request"]}).status_code == 202
    assert t.get(f"/api/v1/profiles/{p['id']}/consents").json()["total"] == 1

    real = make_client()
    register(real, 2, email="owner2@bazar.test")
    officer = create_lender(50)  # officer50@example.com, but a lender, not an owner

    before = users(clean_db)
    assert cli(["delete-test-owners"]) == 0  # count only
    assert users(clean_db) == before
    assert cli(["delete-test-owners", "--yes"]) == 0
    assert users(clean_db) == before - 1

    assert make_client().post("/api/v1/auth/login", json={"phone": "01712340001", "password": PASSWORD}).status_code == 401
    login(make_client(), "01712340002")
    login(make_client(), officer)
    login(make_client(), "01900000001", DEMO_PW)
    engine = create_engine(clean_db)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM business_profiles WHERE display_name = 'Scenario Shop'")).scalar_one() == 0
        assert conn.execute(text("SELECT count(*) FROM business_profiles WHERE is_demo")).scalar_one() > 0
        assert conn.execute(text("SELECT metadata FROM audit_logs WHERE action = 'admin.delete_test_owners'")).scalar_one() == {"count": 1}
    engine.dispose()
