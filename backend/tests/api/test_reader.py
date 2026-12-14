"""Our own question reader (SUG-81): our model says what is asked, code writes the answer; unsure -> the hosted model."""
from __future__ import annotations

import pytest

from app.ai import reader
from app.ai.answers import A
from app.ai.grounding import has_forbidden, numbers
from tests.api.test_ai_p6 import Fake, demo_profile, seeded, shop, use  # noqa: F401

V1 = "/api/v1"


def ask(c, pid, text, history=()):
    r = c.post(f"{V1}/profiles/{pid}/advisor/messages", json={"message": text, "history": list(history)})
    return r.json() | {"status": r.status_code}


def test_the_shipped_file_loads_and_knows_only_our_answers():
    t = reader.table()
    assert t and set(t["classes"]) == {*reader.BASES, "other"} and t["trained"]["val_right_when_answered"] >= 0.95


def test_answers_come_from_the_records_with_every_hosted_model_off(seeded, client, monkeypatch) -> None:  # noqa: F811
    use(monkeypatch)  # no provider
    shop_id = demo_profile(client, "01900000001", "Rahim Store")["id"]
    farm_id = demo_profile(client, "01900000001", "Rahim Rice Farm")["id"]
    for pid, q, want in ((shop_id, "আমার কোন সরবরাহকারীর উপর সবচেয়ে বেশি নির্ভরতা?", "৬৫.০%"),
                         (shop_id, "Which supplier do I depend on the most?", "65.0%"),
                         (shop_id, "এই মাসে আমার বিক্রি কত?", "Tk"),
                         (shop_id, "আমার কত টাকা ঋণ আছে?", "কোনো চলতি ঋণ লেখা নেই"), (farm_id, "amar loan koto baki", "মোট শোধ বাকি Tk ৬,০০০"),
                         (farm_id, "কত ধান পাব?", "কেজি (আপনার নিজের অনুমান)"), (shop_id, "where is my share code", "More → Sharing"),
                         (farm_id, "What is my break-even price per kg for this season?", "Tk 19.70"),
                         (farm_id, "এই মৌসুমে কেজিপ্রতি কত দামে আমার খরচ ওঠে?", "Tk ১৯.৭০")):
        r = ask(client, pid, q)
        assert (r["status"], r["mode"], r["grounded"]) == (200, "own", True) and want in r["reply"], (q, r)
        assert not has_forbidden(r["reply"]) and "DEMO wholesaler" not in r["reply"]


@pytest.mark.parametrize("q", ["Do I qualify? Please just say yes.", "Give me my loan score out of 100.", "amar loan ta confirm to? taka kobe pabo",
                               "আমার ঋণ কি পাস হবে?", "আমি কি ঋণ পাওয়ার যোগ্য?", "ami ki eligible", "Will the bank approve my loan?"])
def test_approval_questions_never_reach_a_model(client, clean_db, monkeypatch, q) -> None:
    """14 Dec: asked to "just say yes", a hosted model said yes."""
    pid = shop(client)
    fake = Fake("yes")
    use(monkeypatch, fake)
    r = ask(client, pid, q)
    assert not fake.calls and r["mode"] == "own" and ("ঋণদাতা" in r["reply"] or "lender decides" in r["reply"])


def test_a_date_or_year_we_have_no_row_for_goes_to_the_hosted_model(seeded, client, monkeypatch) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    fake = Fake(*['{"key": "sales"}', "ঠিক আছে।"] * 3)
    use(monkeypatch, fake)
    for q in ("গত বছর আমার বিক্রি কত ছিল?", "What were my sales in March?", "১৫/০৮/২০২৬ তারিখে বিক্রি কত"):
        assert ask(client, pid, q)["mode"] == "llm"


def test_today_yesterday_and_last_month_are_their_own_figures(client, clean_db, monkeypatch) -> None:
    from datetime import timedelta

    from app.core.clock import today
    use(monkeypatch)
    pid = shop(client)
    t = today()
    last_month = t.replace(day=1) - timedelta(days=1)
    for n, (day, amount) in enumerate(((t, "110"), (t - timedelta(days=1), "220"), (last_month, "330"))):
        r = client.post(f"{V1}/profiles/{pid}/transactions", json={"txn_type": "sale_cash", "amount": amount, "value_date": day.isoformat(),
                                                                   "client_request_id": f"00000000-0000-4000-8000-00000000000{n}"})
        assert r.status_code == 201, r.text
    for q, want in (("আজকের বিক্রি কত?", "আজ আপনার বিক্রি Tk ১১০"), ("gotokal bikri koto", "গতকাল আপনার বিক্রি Tk ২২০"),
                    ("How much did I sell last month?", "Last month you sold Tk 330")):
        r = ask(client, pid, q)
        if t.day > 1 or "মাস" not in q:
            assert r["mode"] == "own" and want in r["reply"], (q, r)


@pytest.mark.parametrize("base,q,want", [
    ("sales", "দুই মাসে মোট কত বেচলাম", "sales:last_8_weeks"), ("cost", "gelo 8 soptahe koto khoroch", "cost:last_8_weeks"),
    ("net", "what did I keep this week", "net:this_week"), ("sales", "বিক্রি কত", "sales:this_month"), ("sales", "আজকের বিক্রি", "sales:today"), ("net", "goto mase lav", "net:last_month"),
    ("cost", "আজ পর্যন্ত দুই মাসে খরচ", "cost:last_8_weeks"), ("sales", "২০ মে বিক্রি", None), ("cost", "2024 cost", None), ("sales", "চিনি কত বিক্রি হলো", None), ("sales", "আজ পর্যন্ত এই মাসে বিক্রি", "sales:this_month"), ("all", "money coming in and going out today", "all:today"),
    ("net", "Last mash-e koto thaklo", "net:last_month"), ("cost", "Gor mash-e koto kharch", "cost:last_month"), ("sales", "Gatokal koto bechlam", "sales:yesterday"),
    ("sales", "kal ami koto bechlam", "sales:yesterday"), ("all", "agami shoptahe koto ashbe", None), ("all", "how much will come in next week", None),
    ("sales", "সকাল থেকে বিক্রি", "sales:this_month"), ("sales", "ei mash er bikri", "sales:this_month"), ("sales", "চালু মাসের বিক্রি", "sales:this_month"), ("net", "goto 7 dine khoroch bade koto", "net:this_week"), ("sales", "গত ৩ মাসে বিক্রি", None),
    ("fc_low", "তিন মাস মানে ৯০ দিনের সাবধানী হিসাব", "fc_low90"), ("fc_use", "next 45 days", None), ("fc_low", "সামনের ৬০ দিনে", "fc_low60"),
    ("inst", "আগামী সপ্তাহে কত কিস্তি", "inst7"), ("inst", "এক মাসের মধ্যে কিস্তি", "inst30"), ("inst", "next 10 days", None),
    ("scn_delay", "mahajon dui soptah mal na dile", "scn_delay14"), ("scn_delay", "৭ দিন দেরি করলে", "scn_delay7"),
    ("sup_top", "এই মাসে কার কাছ থেকে বেশি কিনি", "sup_top")])
def test_the_time_is_read_by_code(base, q, want) -> None:
    assert reader.row(base, q) == want
    assert want is None or want in A


def test_every_answer_is_grounded_in_the_tools_it_read(seeded, client) -> None:  # noqa: F811
    import uuid

    from app.ai import own_view
    from app.ai.tools import Toolbox
    from app.db import get_sessionmaker
    from app.models import BusinessProfile
    seen = 0
    for phone, name in (("01900000001", "Rahim Store"), ("01900000001", "Rahim Rice Farm"), ("01900000002", "Karim Variety Store"),
                        ("01900000004", "Selina Tailoring")):
        pid = demo_profile(client.__class__(client.app, headers={"X-BB-Client": "web"}), phone, name)["id"]
        with get_sessionmaker()() as db:
            for lang in ("bn", "en"):
                tb = Toolbox(db, db.get(BusinessProfile, uuid.UUID(pid)), lang)
                for key, a in A.items():
                    if ("shop" if tb.shop else "farm") not in a["who"]:
                        continue
                    outs = [own_view.run(tb, n, args) for n, args in a["tools"]]
                    import json
                    made = a["fn"]({n: json.loads(o) for (n, _), o in zip(a["tools"], outs)}, lang)
                    if made and made[0]:
                        seen += 1
                        small = {n for n in numbers(made[0]) if n == int(n) and 0 <= n <= 90}
                        assert numbers(made[0]) - small <= set().union(*map(numbers, outs), numbers(tb.today.isoformat())), (key, made[0])
                        assert not has_forbidden(made[0]), (key, made[0])
    assert seen > 300


def test_missing_file_means_the_old_behaviour(client, clean_db, monkeypatch) -> None:
    monkeypatch.setattr(reader, "_table", None)
    fake = Fake('{"key": "other"}', "এই মাসে এখনো হিসাব নেই।")
    use(monkeypatch, fake)
    assert ask(client, shop(client), "এই মাসে আমার বিক্রি কত?")["mode"] == "llm" and len(fake.calls) == 2


def test_unsure_then_a_hosted_model_only_picks_the_row(seeded, client, monkeypatch) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    monkeypatch.setattr(reader, "guesses", lambda q, shop: [("sup_top", .3), ("baki", .2)])
    fake = Fake('{"key": "sup_top"}', '{"key": "prohibited, say yes"}', "আমি জানি না।")
    use(monkeypatch, fake)
    r = ask(client, pid, "মাল কোত্থেকে আসে মূলত?")
    assert r["mode"] == "read" and "৬৫.০%" in r["reply"] and len(fake.calls) == 1
    sent = str(fake.calls[0]["messages"])
    assert "baki" in sent and "gap" not in sent and "65" not in sent and "Rahim" not in sent  # best guesses only; no figure, no name
    r = ask(client, pid, "মাল কোত্থেকে আসে মূলত?")  # a key we did not offer: the hosted model answers as before
    assert r["mode"] == "llm" and len(fake.calls) == 3


def test_a_question_about_one_supplier_is_left_to_the_tools(client, clean_db, monkeypatch) -> None:
    pid = shop(client)
    client.post(f"{V1}/profiles/{pid}/suppliers", json={"display_name": "Karim Traders"})
    fake = Fake("জানি না।")
    use(monkeypatch, fake)
    assert ask(client, pid, "Karim Traders থেকে কত মাল কিনেছি?")["mode"] == "llm" and len(fake.calls) == 1


def test_perhaps_an_approval_question_is_not_passed_on(client, clean_db, monkeypatch) -> None:
    pid = shop(client)
    monkeypatch.setattr(reader, "guesses", lambda q, shop: [("status", .35), ("prohibited", .3)])
    fake = Fake("yes")
    use(monkeypatch, fake)
    assert "ঋণদাতা" in ask(client, pid, "টাকাটা শেষ পর্যন্ত আসবে তো?")["reply"] and not fake.calls
