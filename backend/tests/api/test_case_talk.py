"""SUG-75: the owner answers the lender, and a meeting is agreed, on one shared case."""
from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, text

from app.core import clock
from app.core.clock import DHAKA, utcnow
from tests.api.test_consent_p5 import DEMO_PW, OTHER_ORG, TANVIR, seeded, shared  # noqa: F401  (fixtures)
from tests.helpers import login, owner


def at(days: int, hour: int = 11) -> str:
    """As a date-time field sends it: Bangladesh time without a zone."""
    return (datetime.now(DHAKA) + timedelta(days=days)).replace(
        hour=hour, minute=0, second=0, microsecond=0, tzinfo=None).isoformat()


@pytest.fixture()
def case(shared):  # noqa: F811
    s = shared
    s["o"], s["l"] = f"/api/v1/profiles/{s['pid']}/consents/{s['cid']}", f"/api/v1/lender/cases/{s['cid']}"
    s["ask"] = lambda body="Please show the rent receipt.": s["lender"].post(
        s["l"] + "/events", json={"event_type": "info_request", "body": body})
    s["decide"] = lambda d="proceed": s["lender"].post(
        s["l"] + "/events", json={"event_type": "decision", "decision": d, "body": "Branch is ready to talk"})
    s["offer"] = lambda **kw: s["lender"].post(
        s["l"] + "/meetings", json={"mode": "branch", "place": "Savar branch, 2nd floor", "slots": [at(2), at(3)], **kw})
    s["row"] = lambda: next(c for c in s["lender"].get("/api/v1/lender/cases").json()["items"] if c["consent_id"] == s["cid"])
    return s


def test_owner_answers_and_the_case_comes_back(case) -> None:
    assert case["ask"]().status_code == 201
    assert case["row"]()["review_status"] == "info_requested" and case["row"]()["owner_replied"] is False
    r = case["owner"].post(case["o"] + "/replies", json={"body": "  ভাড়ার রসিদ কাল দেব  "})
    assert r.status_code == 201, r.text
    assert [(m["from"], m["body"]) for m in r.json()["thread"]] == [
        ("lender", "Please show the rent receipt."), ("owner", "ভাড়ার রসিদ কাল দেব")]
    row = case["row"]()
    assert row["review_status"] == "under_review" and row["owner_replied"] is True
    file = case["lender"].get(case["l"]).json()
    assert file["thread"][1]["body"] == "ভাড়ার রসিদ কাল দেব" and case["row"]()["owner_replied"] is False  # opened now
    # the talk is not part of the shared copy or its fingerprint
    assert file["consent"]["hash_verified"] and "ভাড়ার রসিদ" not in json.dumps(file["snapshot"], ensure_ascii=False)
    assert case["owner"].post(case["o"] + "/replies", json={"body": "   "}).status_code == 422


def test_private_note_never_in_the_talk(case) -> None:
    case["lender"].post(case["l"] + "/events", json={"event_type": "note", "body": "internal only"})
    assert "internal only" not in case["owner"].get(case["o"] + "/activity").text


def test_meeting_needs_the_lenders_own_proceed(case) -> None:
    r = case["offer"]()
    assert r.status_code == 409 and r.json()["error"]["message_key"] == "meeting.err.after_proceed"
    case["decide"]("refer")
    assert case["offer"]().status_code == 409


def test_offer_choose_cancel(case) -> None:
    case["decide"]()
    r = case["offer"](note="Bring the trade licence")
    assert r.status_code == 201, r.text
    m = r.json()
    assert len(m["slots"]) == 2 and m["slots"][0].endswith("11:00:00+06:00") and m["status"] == "proposed"
    assert case["offer"]().json()["error"]["message_key"] == "meeting.err.open"  # one offer at a time
    seen = case["owner"].get(case["o"] + "/activity").json()["meeting"]
    assert seen["place"] == "Savar branch, 2nd floor" and seen["note"] == "Bring the trade licence"
    url = f"{case['o']}/meetings/{m['id']}/answer"
    bad = case["owner"].post(url, json={"slot": at(5) + "+06:00"})
    assert bad.status_code == 422 and bad.json()["error"]["fields"] == {"slot": "meeting.err.slot"}
    done = case["owner"].post(url, json={"slot": m["slots"][1], "note": "সাথে ভাই আসবে"})
    assert done.status_code == 200, done.text
    assert done.json()["meeting"]["status"] == "confirmed" and done.json()["meeting"]["chosen_slot"] == m["slots"][1]
    assert case["row"]()["meeting"]["status"] == "confirmed"
    mine = case["owner"].get(f"/api/v1/profiles/{case['pid']}/consents").json()["items"][0]["meeting"]
    assert mine["status"] == "confirmed" and mine["is_past"] is False  # what the owner's home page reads
    assert case["lender"].get(case["l"]).json()["meeting"]["owner_note"] == "সাথে ভাই আসবে"
    assert case["offer"]().status_code == 409  # a coming meeting blocks a second one
    assert case["owner"].post(url, json={"slot": m["slots"][0]}).status_code == 409
    assert case["lender"].post(f"{case['l']}/meetings/{m['id']}/cancel").json()["status"] == "cancelled"
    assert case["offer"]().status_code == 201  # free to offer again


def test_none_of_the_times_suits(case) -> None:
    case["decide"]()
    m = case["offer"]().json()
    url = f"{case['o']}/meetings/{m['id']}/answer"
    assert case["owner"].post(url, json={}).json()["error"]["fields"] == {"note": "meeting.err.say_when"}
    r = case["owner"].post(url, json={"note": "শুক্রবার বিকেলে পারব"})
    assert r.json()["meeting"]["status"] == "declined" and r.json()["meeting"]["owner_note"] == "শুক্রবার বিকেলে পারব"
    assert case["offer"](slots=[at(4, 16)]).status_code == 201


@pytest.mark.parametrize("change,field,key", [
    ({"mode": "online", "place": "http://meet.example/x"}, "place", "meeting.err.link"),
    ({"mode": "online", "place": "javascript:alert(1)"}, "place", "meeting.err.link"),
    ({"mode": "branch", "place": " "}, "place", "meeting.err.place"),
    ({"slots": [at(-1)]}, "slots", "meeting.err.past"),
    ({"slots": [at(20)]}, "slots", "meeting.err.after_access"),  # shared for 14 days
])
def test_offer_rules(case, change, field, key) -> None:
    case["decide"]()
    r = case["offer"](**change)
    assert r.status_code == 422 and r.json()["error"]["fields"] == {field: key}


def test_business_visit_keeps_no_place_and_four_times_is_too_many(case) -> None:
    case["decide"]()
    assert case["offer"](slots=[at(1), at(2), at(3), at(4)]).status_code == 422
    assert case["offer"](mode="business", place="somewhere").json()["place"] is None


def test_online_link(case) -> None:
    case["decide"]()
    assert case["offer"](mode="online", place="https://meet.google.com/abc-defg-hij").json()["place"].startswith("https://")


def test_other_people_cannot_touch_it(case) -> None:
    case["decide"]()
    m = case["offer"]().json()
    other, stranger, mate = (case["make_client"]() for _ in range(3))
    login(other, OTHER_ORG, DEMO_PW)
    assert other.post(case["l"] + "/meetings", json={"mode": "business", "slots": [at(2)]}).status_code == 404
    assert other.post(f"{case['l']}/meetings/{m['id']}/cancel").status_code == 404
    owner(stranger, 77)
    assert stranger.post(case["o"] + "/replies", json={"body": "hi"}).status_code == 404
    assert stranger.post(f"{case['o']}/meetings/{m['id']}/answer", json={"note": "x"}).status_code == 404
    assert case["lender"].post(case["o"] + "/replies", json={"body": "hi"}).status_code == 403  # a lender is not an owner
    login(mate, TANVIR, DEMO_PW)  # same bank, another officer: the case belongs to the organisation
    assert mate.get(case["l"]).json()["meeting"]["id"] == m["id"]


def test_stop_sharing_ends_talk_and_meeting(case) -> None:
    case["decide"]()
    m = case["offer"]().json()
    case["owner"].post(f"{case['o']}/meetings/{m['id']}/answer", json={"slot": m["slots"][0]})
    assert case["owner"].post(case["o"] + "/revoke").status_code == 200
    assert case["owner"].get(case["o"] + "/activity").json()["meeting"]["status"] == "cancelled"
    assert case["owner"].post(case["o"] + "/replies", json={"body": "late"}).status_code == 409
    assert case["lender"].post(case["l"] + "/meetings", json={"mode": "business", "slots": [at(2)]}).status_code == 403


def test_expired_share_closes_the_talk(case) -> None:
    engine = create_engine(case["db"])
    with engine.begin() as conn:
        conn.execute(text("UPDATE consents SET approved_at = now() - interval '9 days', "
                          "valid_until = now() - interval '1 minute' WHERE id = :c"), {"c": case["cid"]})
    engine.dispose()
    assert case["owner"].post(case["o"] + "/replies", json={"body": "late"}).status_code == 409


def test_a_slot_that_has_passed_cannot_be_chosen(case) -> None:
    case["decide"]()
    m = case["offer"](slots=[at(1), at(6)]).json()
    try:
        clock.set_now(utcnow() + timedelta(days=3))
        r = case["owner"].post(f"{case['o']}/meetings/{m['id']}/answer", json={"slot": m["slots"][0]})
        assert r.status_code == 422 and r.json()["error"]["fields"] == {"slot": "meeting.err.past"}
    finally:
        clock.set_now(None)


def test_audit_has_no_text(case) -> None:
    case["ask"]()
    case["owner"].post(case["o"] + "/replies", json={"body": "secret words"})
    case["decide"]()
    case["offer"]()
    engine = create_engine(case["db"])
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT action, metadata::text AS meta FROM audit_logs "
                                 "WHERE action IN ('case.reply','meeting.propose')")).all()
    engine.dispose()
    assert {r.action for r in rows} == {"case.reply", "meeting.propose"}
    assert not any("secret" in r.meta or "Savar" in r.meta for r in rows)
