"""DEMO data (MP §18; P3-T09). Runs db/seed_demo.sql — fictional records
dated relative to CURRENT_DATE — then replaces the non-loginable placeholder
password hashes with Argon2id hashes of DEMO_PASSWORD (each user its own
salt). Used only from the admin CLI and the daily job, never over HTTP."""
from __future__ import annotations

import logging
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import Connection, select, text
from sqlalchemy.orm import Session

from .core.audit import audit
from .core.clock import DHAKA, today, utcnow
from .core.security import hash_password
from .models import BusinessProfile, User
from .services import assessment_service, profile_service

log = logging.getLogger("bonik.demo")

SEED_SQL = Path(__file__).resolve().parents[1] / "db" / "seed_demo.sql"
PLACEHOLDER = "!seed-placeholder-not-loginable!"
DEMO_PHONES = ("+8801900000001", "+8801900000002", "+8801900000004",
               "+8801900000101", "+8801900000102", "+8801900000103")

# FK-safe delete of everything that is DEMO or belongs to DEMO users/profiles/orgs.
# audit_logs are append-only and are kept (they hold ids only, no FKs).
_RESET = """
DROP TABLE IF EXISTS pg_temp._du, pg_temp._dp, pg_temp._do, pg_temp._dc;
CREATE TEMP TABLE _du ON COMMIT DROP AS
  SELECT id FROM users WHERE {users};
CREATE TEMP TABLE _dp ON COMMIT DROP AS
  SELECT id FROM business_profiles WHERE {demo} OR owner_user_id IN (SELECT id FROM _du);
CREATE TEMP TABLE _do ON COMMIT DROP AS
  SELECT id FROM lender_organizations WHERE {demo};
CREATE TEMP TABLE _dc ON COMMIT DROP AS
  SELECT id FROM consents WHERE profile_id IN (SELECT id FROM _dp)
     OR lender_organization_id IN (SELECT id FROM _do) OR requested_by_user_id IN (SELECT id FROM _du);
DELETE FROM lender_review_events WHERE officer_user_id IN (SELECT id FROM _du)
   OR review_id IN (SELECT id FROM lender_reviews WHERE consent_id IN (SELECT id FROM _dc));
DELETE FROM lender_reviews WHERE consent_id IN (SELECT id FROM _dc) OR decided_by IN (SELECT id FROM _du);
DELETE FROM shared_reports WHERE consent_id IN (SELECT id FROM _dc);
DELETE FROM consents WHERE id IN (SELECT id FROM _dc);
DELETE FROM risk_scenarios WHERE profile_id IN (SELECT id FROM _dp)
   OR news_event_id IN (SELECT id FROM news_events WHERE {demo});
DELETE FROM financial_assessments WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM forecast_runs WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM financing_request_items WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM financing_requests WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM extraction_drafts WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM transactions WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM debt_facilities WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM documents WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM season_cost_items WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM farming_seasons WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM suppliers WHERE profile_id IN (SELECT id FROM _dp);
DELETE FROM ai_interactions WHERE user_id IN (SELECT id FROM _du) OR profile_id IN (SELECT id FROM _dp);
DELETE FROM business_profiles WHERE id IN (SELECT id FROM _dp);
DELETE FROM news_events WHERE {demo};
DELETE FROM lender_officers WHERE user_id IN (SELECT id FROM _du);
DELETE FROM users WHERE id IN (SELECT id FROM _du);
DELETE FROM lender_organizations o WHERE o.id IN (SELECT id FROM _do)
   AND NOT EXISTS (SELECT 1 FROM lender_officers lo WHERE lo.organization_id = o.id)
   AND NOT EXISTS (SELECT 1 FROM consents c WHERE c.lender_organization_id = o.id)
   AND NOT EXISTS (SELECT 1 FROM lender_reviews r WHERE r.organization_id = o.id);
"""


def _seed_body() -> str:
    sql = SEED_SQL.read_text(encoding="utf-8")
    sql = re.sub(r"^\s*BEGIN;\s*$", "", sql, count=1, flags=re.MULTILINE)
    return re.sub(r"^\s*COMMIT;\s*$", "", sql, count=1, flags=re.MULTILINE)


def demo_present(conn: Connection) -> bool:
    return conn.execute(text("SELECT 1 FROM users WHERE phone_e164 = ANY(:p) LIMIT 1"),
                        {"p": list(DEMO_PHONES)}).first() is not None


def seed(conn: Connection, password: str) -> int:
    """Insert the DEMO records inside the caller's transaction. Business dates
    are Bangladesh dates, so CURRENT_DATE is evaluated in Asia/Dhaka."""
    conn.execute(text("SET LOCAL TIME ZONE 'Asia/Dhaka'"))
    raw = conn.connection.driver_connection
    with raw.cursor() as cur:
        cur.execute(_seed_body())
    users = conn.execute(select(User.id).where(User.is_demo, User.password_hash == PLACEHOLDER)).scalars().all()
    for uid in users:
        conn.execute(text("UPDATE users SET password_hash = :h WHERE id = :id"),
                     {"h": hash_password(password), "id": uid})
    return len(users)


def _purge(conn: Connection, users: str, demo: str) -> int:
    """FK-safe delete of the users matching `users` (SQL constant, never user input) and their data."""
    sql = _RESET.format(users=users, demo=demo)
    n = 0
    # One statement per execute: bound parameters use the extended protocol.
    for stmt in (s.strip() for s in sql.split(";\n")):
        if stmt:
            r = conn.execute(text(stmt), {"phones": list(DEMO_PHONES)} if ":phones" in stmt else {})
            if stmt.startswith("DELETE FROM users"):
                n = r.rowcount
    return n


def reset(conn: Connection) -> None:
    _purge(conn, "is_demo OR phone_e164 = ANY(:phones)", "is_demo")


# Owners the E2E/live scenario tests register (e2e.*@example.com). example.com is reserved (RFC 2606),
# so no real user can own such an address.
TEST_OWNERS = "role = 'owner' AND NOT is_demo AND email LIKE '%@example.com'"


def count_test_owners(conn: Connection) -> int:
    return conn.execute(text(f"SELECT count(*) FROM users WHERE {TEST_OWNERS}")).scalar_one()


def purge_test_owners(conn: Connection) -> int:
    """Delete test owners and everything under their profiles (lender rows on those profiles too). Audit rows stay."""
    return _purge(conn, TEST_OWNERS, "false")


# The seeded rows of a DEMO owner carry that owner's created_at (one transaction), so whatever a visitor
# added later keeps its own dates. Rahim Rice Farm has fixed Boro dates in seed_demo.sql: not moved.
_SEEDED = """FROM business_profiles p JOIN users u ON u.id = p.owner_user_id
  WHERE p.is_demo AND t.profile_id = p.id AND t.created_at = u.created_at"""
_MOVING = _SEEDED + " AND p.share_code <> 'R3FARM8DMB'"
_FRESHEN = (
    f"UPDATE transactions t SET value_date = value_date + :n, settlement_date = settlement_date + :n {_SEEDED}",
    f"UPDATE financing_request_items t SET price_date = price_date + :n {_SEEDED}",
    "UPDATE debt_facilities t SET next_due_date = next_due_date + :n, "
    f"outstanding_as_of = outstanding_as_of + :n {_MOVING}",
    "UPDATE financing_requests t SET first_due_date = first_due_date + :n, "
    f"desired_start_date = desired_start_date + :n {_MOVING}",
    "UPDATE farming_seasons t SET sowing_date = sowing_date + :n, expected_harvest_date = expected_harvest_date + :n, "
    f"actual_harvest_date = actual_harvest_date + :n {_MOVING}",
    f"UPDATE consents t SET valid_until = valid_until + :n * INTERVAL '1 day' {_SEEDED} AND t.status = 'approved'",
    "UPDATE news_events SET published_date = published_date + :n, event_date = event_date + :n WHERE is_demo",
)


def freshen(db: Session) -> int:
    """Move the DEMO records forward to today and delete nothing, so the demo stories stay as seeded without a
    reset. Returns the days moved. Shared reports are never touched (their hash must hold)."""
    # The blockade event is seeded as "yesterday": it tells which day the records stand on. The row lock makes a
    # second app instance wait and then find nothing to do.
    event = db.scalar(text("SELECT event_date FROM news_events WHERE is_demo AND dedup_key LIKE 'demo-blockade-%' "
                           "ORDER BY dedup_key LIMIT 1 FOR UPDATE"))
    n = (today() - event).days - 1 if event else 0
    if n <= 0:
        return 0
    checked = db.execute(text("""
        SELECT profile_id, financing_request_id FROM (
          SELECT DISTINCT ON (a.financing_request_id) a.profile_id, a.financing_request_id, a.profile_data_version
          FROM financial_assessments a JOIN business_profiles p ON p.id = a.profile_id AND p.is_demo
          ORDER BY a.financing_request_id, a.created_at DESC, a.id) last
        JOIN business_profiles p ON p.id = last.profile_id AND p.data_version = last.profile_data_version""")).all()
    for sql in _FRESHEN:
        db.execute(text(sql.replace(":n", "CAST(:n AS int)")), {"n": n})
    profiles = {p.id: p for p in db.scalars(select(BusinessProfile).where(BusinessProfile.is_demo))}
    for p in profiles.values():
        profile_service.bump_data_version(p)
    db.flush()
    for pid, rid in checked:  # a check that was up to date stays up to date
        try:
            with db.begin_nested():
                assessment_service.run(db, profiles[pid], rid, today())
        except Exception:  # the owner sees "check again" for this one
            log.exception("demo check not repeated")
    audit(db, "admin.freshen_demo", actor_role="admin", entity_type="demo")
    return n


def start_daily() -> None:
    """At app start and after every Dhaka midnight."""
    from .db import get_sessionmaker

    def loop() -> None:
        while True:
            try:
                with get_sessionmaker()() as db, db.begin():
                    n = freshen(db)
                log.info("demo dates moved", extra={"days": n})
                midnight = datetime.combine(today() + timedelta(days=1), datetime.min.time(), DHAKA)
                time.sleep((midnight - utcnow()).total_seconds() + 5)
            except Exception:  # never kill the thread
                log.exception("demo dates not moved")
                time.sleep(600)

    threading.Thread(target=loop, name="demo-daily", daemon=True).start()
