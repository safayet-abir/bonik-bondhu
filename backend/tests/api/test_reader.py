"""Our own question reader (SUG-81): our model says what is asked, code writes the answer; unsure -> the hosted model."""
from __future__ import annotations

import pytest

from app.ai import reader
from app.ai.answers import A
from app.ai.grounding import has_forbidden, numbers
from tests.api.test_ai_p6 import Fake, demo_profile, seeded, shop, tool_call, use  # noqa: F401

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


def test_a_date_or_year_we_have_no_row_for_is_said_plainly(seeded, client, monkeypatch) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    fake = Fake(*['{"key": "sales"}', "ঠিক আছে।"] * 3)
    use(monkeypatch, fake)
    for q in ("গত বছর আমার বিক্রি কত ছিল?", "What were my sales in March?", "১৫/০৮/২০২৬ তারিখে বিক্রি কত"):
        r = ask(client, pid, q)
        assert r["mode"] == "own" and ("আলাদা মোট আমার কাছে নেই" in r["reply"] or "no total for that period" in r["reply"]), r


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
    ("sup_top", "এই মাসে কার কাছ থেকে বেশি কিনি", "sup_top"),
    ("all", "Gat mashe koto dhuklo ar ber holo", "all:last_month"), ("all", "gat at soptahe hisab", "all:last_8_weeks")])  # "gat" is not "at" (8)
def test_the_time_is_read_by_code(base, q, want) -> None:
    assert reader.row(base, q) == want
    assert want is None or want in A


@pytest.mark.parametrize("q,want", [
    ("Last 7 days e koto taka dhukeche ar koto taka ber hoyeche?", "গত ৭ দিনে: "), ("গত ৭ দিনে কত টাকা ঢুকেছে আর কত টাকা বের হয়েছে?", "গত ৭ দিনে: "),
    ("How much money came in and went out in the last 7 days?", "In the last 7 days: "),
    ("Gat mashe dukane dhuke ashar taka ar baireye jaoar taka r ekta hisab dekhaben?", "গত মাসে: "),
    ("এই মাসে কত টাকা এল আর কত গেল?", "এই মাসে এ পর্যন্ত: "), ("Ei 8 soptah-e taka koto ashlo ar koto khorch holo?", "গত ৮ সপ্তাহে: "),
    ("গত ৮ সপ্তাহে টাকা কতটা আসল আর কতটা খরচ হলো", "গত ৮ সপ্তাহে: ")])
def test_money_in_and_out_needs_no_model_and_keeps_its_time(seeded, client, monkeypatch, q, want) -> None:  # noqa: F811
    use(monkeypatch)
    r = ask(client, demo_profile(client, "01900000001", "Rahim Store")["id"], q)
    assert r["mode"] == "own" and r["reply"].startswith(want), r


@pytest.mark.parametrize("q", ["মাল বেচে কত টাকা এল এই মাসে?", "গেল মাসে কত টাকা ঢুকল?", "ঋণের কত টাকা এসেছে আর কত গেছে?", "Did the loan money come in or go out?"])
def test_one_half_or_a_loan_is_not_money_in_and_out(q) -> None:
    assert not (all(w.search(q) for w in (reader.MONEY, reader.MONEY_IN, reader.MONEY_OUT)) and not reader.NOT_ALL.search(q))


def test_a_failed_reply_never_gives_this_month_for_another_time(seeded, client, monkeypatch) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    monkeypatch.setattr(reader, "answer", lambda *_: None)
    monkeypatch.setattr(reader, "pick", lambda *_: (None, None))
    for q, want in (("গত ৭ দিনের হিসাব দেখাও", "গত ৭ দিনে: "), ("গত বছরের হিসাব দেখাও", "এই প্রশ্নের যাচাই করা উত্তর দিতে পারিনি")):
        use(monkeypatch, Fake(tool_call("get_money_summary"), "আপনার বিক্রি Tk 987654."))
        r = ask(client, pid, q)
        assert r["mode"] == "template" and r["reply"].startswith(want), r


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
    r = ask(client, pid, " মাল  কোত্থেকে আসে মূলত?")  # SUG-87: this wording is known now, no model is asked
    assert r["mode"] == "read" and "৬৫.০%" in r["reply"] and len(fake.calls) == 1
    r = ask(client, pid, "মাল আসে কোত্থেকে মূলত?")  # a key we did not offer: the hosted model answers as before
    assert r["mode"] == "llm" and len(fake.calls) == 3
    sent = {t["function"]["name"] for t in fake.calls[2]["tools"]}  # only the tools our guesses need go along
    assert {"get_supplier_dependency", "get_money_summary", "get_help"} <= sent and "get_latest_forecast" not in sent


def test_short_jobs_use_the_small_model(monkeypatch) -> None:
    from app.ai.provider import providers
    from app.config import get_settings
    s = get_settings()
    for k, v in {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "q", "GEMINI_API_KEY": "", "NVIDIA_API_KEY": ""}.items():
        monkeypatch.setattr(s, k, v)
    for job in ("question_pick", "purpose_parse"):
        assert [(p.model, p.extra) for p in providers(job)] == [(m, {"reasoning_effort": "low"}) for m in (s.GROQ_SMALL_MODEL, s.GROQ_MODEL)]
    p, = providers("advisor")
    assert (p.model, p.extra) == (s.GROQ_MODEL, {})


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


def test_plain_words_the_live_rehearsal_missed(client, clean_db, monkeypatch) -> None:
    """14 Dec, the last life-like test: these four got another question's answer, or none without a hosted model."""
    from datetime import timedelta

    from app.core.clock import today
    from tests.helpers import create_profile

    use(monkeypatch)
    pid = shop(client)
    day = lambda n: (today() + timedelta(days=n)).isoformat()  # noqa: E731
    r = client.post(f"{V1}/profiles/{pid}/financing-requests", json={"requested_amount": "80000", "purpose_text": "কাপড়",
                                                                     "purpose_category": "inventory"}).json()
    client.patch(f"{V1}/profiles/{pid}/financing-requests/{r['id']}", json={
        "schedule_type": "equal_installments", "installment_count": 10, "installment_frequency": "weekly",
        "first_due_date": day(6), "interest_fees_total": "8000"})
    got = ask(client, pid, "কিস্তি কত টাকা আর কবে শুরু?")["reply"]
    assert "কোনো কিস্তি নেই" in got and "৮,৮০০" in got and "ঋণদাতার অফার নয়" in got  # no loan yet: the planned one is meant
    client.post(f"{V1}/profiles/{pid}/debts", json={
        "lender_type": "mfi", "lender_label": "সমিতি", "original_principal": "50000", "outstanding_balance": "30000",
        "installment_amount": "2500", "installment_frequency": "weekly", "next_due_date": day(2), "is_overdue": True,
        "overdue_amount": "5000"})
    for q in ("ঋণ নেওয়ার পরে আমার কত টাকা ঋণ বাকি?", "amar koto taka rin baki?", "আমার কি কোনো কিস্তি বকেয়া আছে?",
              "সমিতির কাছে কত বাকি?", "How much do I still owe on my loans?"):
        got = ask(client, pid, q)
        assert got["mode"] == "own" and ("৩০,০০০" in got["reply"] or "30,000" in got["reply"]), (q, got)
        assert "৫,০০০" in got["reply"] or "5,000" in got["reply"]
    assert "এমন কোনো খবর" in ask(client, pid, "আমার এলাকার আগুনের খবরটা কী?")["reply"]  # never another story instead
    assert "আগুন" not in ask(client, pid, "রাস্তা বন্ধ থাকলে আমার কী হবে?").get("reply", "")
    farm = create_profile(client, "খেত", "crop_farm")["id"]
    s = client.post(f"{V1}/profiles/{farm}/seasons", json={
        "crop_name": "টমেটো", "season_name": "winter_vegetables", "area_value": "60", "area_unit": "decimal",
        "sowing_date": day(-20), "expected_harvest_date": day(70)}).json()
    client.post(f"{V1}/profiles/{farm}/seasons/{s['id']}/cost-items", json={
        "category": "labour", "item_name": "শ্রমিক", "quantity": "40", "unit": "জন", "unit_cost": "600"})
    for q in ("tomato te koto khoroch hobe?", "টমেটোর খরচ কত?"):
        assert "২৪,০০০" in ask(client, farm, q)["reply"], q
    assert "ধরেছিলেন" not in ask(client, farm, "টমেটোর কেজিপ্রতি কত দামে খরচ উঠবে?")["reply"]  # a price question, not what was paid
    client.post(f"{V1}/profiles/{farm}/debts", json={
        "lender_type": "dealer_credit", "lender_label": "ডিলার", "original_principal": "5000", "outstanding_balance": "5000",
        "installment_frequency": "single", "next_due_date": day(85)})
    got = ask(client, farm, "kobe kisti dite hobe?")["reply"]  # nothing in 30 days, but the date itself is the answer
    assert "৫,০০০" in got and "পরের কিস্তি" in got
    from app.services.market_service import crop_words
    assert crop_words("বোরো ধান") & crop_words("amar dhaner khoroch koto?") and not crop_words("টমেটো") & crop_words("আলুর খরচ কত?")


@pytest.mark.parametrize("q", ["টাকা কীভাবে ভাগ করে রাখব, একটা বুদ্ধি দাও", "দোকানের বিক্রি বাড়ানোর উপায় বলো", "খরচ কমাতে চাই, কী করব?",
                               "সবজি নষ্ট হওয়া কমাব কীভাবে?", "টাকা জমানোর সহজ নিয়ম কী?", "How can I increase my sales?", "kivabe khoroch komabo"])
def test_open_advice_is_refused_with_the_owners_own_figures(client, clean_db, monkeypatch, q) -> None:
    """14 Dec, live: "how do I split my money?" was answered with how to share records with a lender."""
    from app.core.clock import today

    pid = shop(client)
    client.post(f"{V1}/profiles/{pid}/transactions", json={"txn_type": "sale_cash", "amount": "8500", "value_date": today().isoformat()})
    fake = Fake('{"key": "help_share"}')
    use(monkeypatch, fake)
    r = ask(client, pid, q)
    assert r["mode"] == "own" and not fake.calls and ("পরামর্শ আমি দিই না" in r["reply"] or "general business" in r["reply"])
    assert "৮,৫০০" in r["reply"] or "8,500" in r["reply"]
