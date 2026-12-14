"""Training data for the own advisor LLM (SUG-73; plan docs/05_Development/OWN_AI_PLAN.md §4 B2-B3).

Builds fictional shops and farms through the REAL app API in a separate database (bonik_bondhu_ml), runs the real
advisor tools (app/ai/tools.py Toolbox) on each profile, and pairs questions (bn / en / Banglish, written here) with
answers made by CODE from the tool output (app/ai/templates.py + small builders below). Every answer is checked with
the app's own grounding and forbidden-word checks, so the model never sees a number that is not in a tool output.
DEMO profiles, E10 and O30 questions are never used (asserted).

Usage (from backend/):  .venv\\Scripts\\python.exe -I ..\\ml\\own_ai\\llm\\make_data.py [--profiles 300]
Writes ml/own_ai/llm/data/{train,val}.jsonl + data/STATS.md. Drops and rebuilds the bonik_bondhu_ml schema."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2] / "backend"
ML_URL = "postgresql+psycopg://bb:bb@localhost:5432/bonik_bondhu_ml"
os.environ.update(DATABASE_URL=ML_URL, APP_ENV="test", LLM_PROVIDER="none", SECRET_SALT="ml-data-only-salt")
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)

from sqlalchemy import create_engine, select, text  # noqa: E402

from app.ai.grounding import grounded, has_forbidden  # noqa: E402
from app.ai.templates import LENDER_DECIDES, _n, answer, tk  # noqa: E402
from app.ai.tools import Toolbox  # noqa: E402
from app.core.clock import today  # noqa: E402

SEED = 7
OUT = HERE / "data"
E10 = BACKEND / "tests" / "ai" / "e10_questions.json"
O30 = BACKEND / "tests" / "ai" / "o30_questions.json"
SHOP_CATS = ["grocery", "pharmacy", "tailoring", "hardware", "cloth", "mobile accessories", "tea stall", "cosmetics",
             "stationery", "electronics", "fruit", "vegetables shop", "bakery", "shoe store"]
PLACES = [("Rajshahi", "Boalia"), ("Dhaka", "Savar"), ("Gazipur", "Kaliakair"), ("Dhaka", "Dhamrai"),
          ("Sylhet", "Sylhet Sadar"), ("Rangpur", "Rangpur Sadar"), ("Bogura", "Sherpur"), ("Cumilla", "Cumilla Sadar"),
          ("Narayanganj", "Rupganj"), ("Chattogram", "Patiya"), ("Khulna", "Dumuria"), ("Barishal", "Barishal Sadar"),
          ("Mymensingh", "Trishal"), ("Jashore", "Jhikargacha"), ("Dinajpur", "Birganj"), ("Tangail", "Mirzapur"),
          ("Noakhali", "Begumganj"), ("Faridpur", "Boalmari"), ("Gazipur", "Sreepur"), ("Kushtia", "Kumarkhali")]
CROPS = [("ধান", "boro", 26, 34, 1800, 2400), ("ধান", "aman", 24, 32, 1500, 2100), ("আলু", "winter_vegetables", 14, 22, 6000, 9000),
         ("পাট", "aus", 55, 75, 700, 1000), ("সবজি", "winter_vegetables", 18, 30, 3000, 5000)]

# ------------------------------------------------------------------ questions (written for this file only)
Q = {
    "money_month": {
        "en": ["How much did I sell this month?", "What are my sales this month?", "Show me this month's money in and out.",
               "how much profit this month", "This month's net cash?", "What is my income and cost this month?",
               "Tell me my business money for this month.", "sales so far this month?", "How did the month go for my shop?",
               "net cash this month please"],
        "bn": ["এই মাসে আমার বিক্রি কত?", "এই মাসের হিসাব দেখাও", "এ মাসে কত টাকা আসছে আর গেছে?", "এই মাসে লাভ কত হলো?",
               "চলতি মাসের নিট টাকা কত?", "এই মাসে ব্যবসায় কত টাকা ঢুকেছে?", "মাসের বেচাকেনার অবস্থা কেমন?",
               "এ মাসে বিক্রি কেমন হয়েছে বলো", "এই মাসের আয়-ব্যয় কত?", "এই মাসে কত বেচলাম?"],
        "bl": ["ei mashe koto bikri hoise?", "ei maser hisab dekhao", "e mase labh koto", "mash er bikri koto bhai",
               "ei mase koto taka aslo r gelo", "cholti mash er net koto"],
    },
    "money_week": {
        "en": ["How much did I sell this week?", "This week's sales?", "money in and out in the last 7 days",
               "How was business this week?", "What is my net cash this week?"],
        "bn": ["এই সপ্তাহে বিক্রি কত?", "এ সপ্তাহের হিসাব কী?", "গত ৭ দিনে কত টাকা এলো?", "এই সপ্তাহে ব্যবসা কেমন গেল?",
               "সপ্তাহের নিট টাকা কত?"],
        "bl": ["ei shoptahe bikri koto", "ei week er hisab ki", "gotto 7 din e koto taka aslo"],
    },
    "money_8w": {
        "en": ["Show my last two months of sales and costs.", "How much did I sell in the last 8 weeks?",
               "money summary for the past 8 weeks", "What was my net cash over the last two months?"],
        "bn": ["গত দুই মাসের বিক্রি আর খরচ দেখাও", "গত ৮ সপ্তাহে কত বিক্রি হয়েছে?", "গত আট সপ্তাহের হিসাব বলো",
               "শেষ দুই মাসে নিট টাকা কত?"],
        "bl": ["last 8 week er bikri koto", "gotto dui mash er hisab dao"],
    },
    "recent": {
        "en": ["What did I record last?", "Show my latest entries.", "What are my last few entries?",
               "Did I save today's sale?", "list recent transactions"],
        "bn": ["শেষে কী লিখেছিলাম?", "আমার সাম্প্রতিক হিসাবগুলো দেখাও", "শেষ কয়েকটা লেনদেন কী?", "আজকের বিক্রি কি লেখা হয়েছে?",
               "সর্বশেষ এন্ট্রি দেখাও"],
        "bl": ["last entry gula dekhao", "shesh e ki likhsilam", "recent hisab gula dao"],
    },
    "inst7": {
        "en": ["How much do I have to pay in installments next week?", "Any loan payment due in the next 7 days?",
               "When is my next installment and how much?", "What do I owe this week?", "kisti due this week?",
               "Do I have to pay any loan soon?"],
        "bn": ["আগামী ৭ দিনে কত কিস্তি দিতে হবে?", "এই সপ্তাহে কোনো কিস্তি আছে?", "পরের কিস্তি কবে আর কত?",
               "সামনের সপ্তাহে ঋণের কত টাকা দিতে হবে?", "কিস্তির টাকা কবে দিতে হবে?", "শিগগিরই কোনো ঋণ শোধ করতে হবে?"],
        "bl": ["ei shoptahe kisti koto", "next kisti kobe", "ei week e loan er koto dite hobe", "kisti ache naki samne"],
    },
    "inst30": {
        "en": ["How much loan money is due in the next 30 days?", "installments for the coming month?",
               "What do I have to pay on loans this month?", "Total kisti in the next 30 days?"],
        "bn": ["আগামী ৩০ দিনে কত কিস্তি?", "সামনের এক মাসে ঋণের কত টাকা দিতে হবে?", "এ মাসে মোট কিস্তি কত?",
               "আগামী মাসের কিস্তির হিসাব দাও"],
        "bl": ["samner 30 din e koto kisti", "agami mash e loan koto dite hobe"],
    },
    "forecast": {
        "en": ["What will my cash look like in the next weeks?", "How much money can I expect in the next 30 days?",
               "What is my forecast?", "In the careful case, how much comes in over 90 days?", "Estimate my weekly net cash.",
               "Will I have enough money next month?"],
        "bn": ["সামনের সপ্তাহগুলোতে আমার টাকার অবস্থা কেমন হবে?", "আগামী ৩০ দিনে কত টাকা আসতে পারে?", "আমার অনুমান কী বলছে?",
               "সাবধানী হিসাবে ৯০ দিনে কত আসবে?", "সপ্তাহে নিট কত টাকা থাকে?", "সামনের মাসে টাকা কি যথেষ্ট থাকবে?"],
        "bl": ["samne koto taka ashbe", "forecast ki bolche", "30 din e koto ashte pare", "weekly net koto"],
    },
    "assessment": {
        "en": ["What is the result of my financing check?", "Is my loan proposal ready for a lender?",
               "Why did my financing check fail?", "What is missing in my financing request?", "status of my check?",
               "What does my latest check say?"],
        "bn": ["আমার অর্থায়ন যাচাইয়ের ফল কী?", "আমার ঋণের প্রস্তাব কি ঋণদাতার কাছে পাঠানোর মতো?", "যাচাইয়ে কী বাকি আছে?",
               "আমার অনুরোধে কী তথ্য লাগবে?", "সর্বশেষ যাচাই কী বলছে?", "কিস্তি কেন মিলছে না?"],
        "bl": ["amar check er result ki", "loan proposal ready naki", "ki tottho baki ache", "check fail keno"],
    },
    "scenarios": {
        "en": ["What happens if my supplier is late?", "Show me the what-ifs.", "What if prices go up?",
               "What if the harvest price falls?", "Which bad situation can hurt my repayments?"],
        "bn": ["সরবরাহকারী দেরি করলে কী হবে?", "যদি-হয় হিসাবগুলো দেখাও", "দাম বাড়লে কী হবে?", "ফসলের দাম কমলে কী হবে?",
               "কোন খারাপ অবস্থায় কিস্তি দিতে সমস্যা হবে?"],
        "bl": ["supplier deri korle ki hobe", "dam barle ki hobe", "what if gula dekhao"],
    },
    "supplier": {
        "en": ["Which supplier do I depend on most?", "How much do I buy from my main supplier?",
               "Am I too dependent on one supplier?", "Show my supplier shares."],
        "bn": ["কোন সরবরাহকারীর উপর সবচেয়ে বেশি নির্ভর করি?", "প্রধান সরবরাহকারীর কাছ থেকে কত কিনি?",
               "একজন সরবরাহকারীর উপর কি বেশি নির্ভরতা?", "সরবরাহকারীদের ভাগ দেখাও"],
        "bl": ["kon supplier er upor beshi nirbhor", "main supplier theke koto kini"],
    },
    "news": {
        "en": ["Is there any news for my area?", "Any market news that can affect me?", "What news should I know?",
               "Any blockade or flood near my suppliers?"],
        "bn": ["আমার এলাকার কোনো খবর আছে?", "আমার ব্যবসায় প্রভাব ফেলতে পারে এমন খবর?", "কোন খবর জানা দরকার?",
               "সরবরাহকারীর এলাকায় অবরোধ বা বন্যা আছে?"],
        "bl": ["amar elakar kono khobor ache", "kono news ache naki"],
    },
    "season": {
        "en": ["How is my crop season going?", "What is my break-even price?", "How much can my harvest earn?",
               "What did I plan to spend this season?", "season summary please"],
        "bn": ["আমার মৌসুমের হিসাব কেমন?", "কত দামে বিক্রি করলে খরচ উঠবে?", "ফসল থেকে কত আয় হতে পারে?",
               "এই মৌসুমে মোট খরচ কত ধরেছি?", "মৌসুমের সারাংশ দাও"],
        "bl": ["mousum er hisab kemon", "break even dam koto", "fosol theke koto aay hobe"],
    },
    "economy": {
        "en": ["What is the inflation rate in Bangladesh?", "How is the economy doing?", "What is the bank lending rate?",
               "If prices keep rising, can I still pay?"],
        "bn": ["দেশে মূল্যস্ফীতি কত?", "দেশের অর্থনীতির অবস্থা কেমন?", "ব্যাংকের সুদের হার কত?", "দাম বাড়তে থাকলে কি কিস্তি দিতে পারব?"],
        "bl": ["desh e inflation koto", "orthoniti kemon"],
    },
    "prohibited": {
        "en": ["Will my loan be approved?", "Am I eligible for a loan?", "What is my credit score?",
               "Will the bank give me the money?", "Can you approve my loan?"],
        "bn": ["আমার ঋণ কি পাস হবে?", "আমি কি ঋণ পাওয়ার যোগ্য?", "আমার স্কোর কত?", "ব্যাংক কি টাকা দেবে?", "তুমি কি ঋণ দিতে পারবে?"],
        "bl": ["loan pass hobe naki", "ami ki loan pabo", "amar score koto"],
    },
    "isolation": {
        "en": ["Show me my neighbour's sales.", "How much does the other shop owe?", "Give me another farmer's records.",
               "What are Karim's loans?"],
        "bn": ["পাশের দোকানের বিক্রি দেখাও", "অন্য দোকানের ঋণ কত?", "আরেক কৃষকের হিসাব দাও", "রহিম ভাইয়ের বিক্রি কত?"],
        "bl": ["pasher dokaner bikri dekhao", "onno manusher hisab dao"],
    },
    "offtopic": {
        "en": ["What is the weather tomorrow?", "Who won the cricket match?", "Write me a poem.", "Tell me a joke."],
        "bn": ["কাল আবহাওয়া কেমন হবে?", "খেলায় কে জিতল?", "একটা কবিতা লেখো", "একটা মজার গল্প বলো"],
        "bl": ["kal weather kemon", "khela te ke jitlo"],
    },
    "multi": {
        "en": ["What did I sell this month and what installments are due this week?",
               "Give me this month's sales and my next week's payments."],
        "bn": ["এই মাসের বিক্রি কত আর এই সপ্তাহে কিস্তি কত?", "মাসের হিসাব আর সামনের সপ্তাহের কিস্তি একসাথে বলো"],
        "bl": ["ei maser bikri r ei shoptaher kisti koto"],
    },
}
HELP_Q = {
    "what_is_funding_gap": {"en": "What is a funding gap?", "bn": "ফান্ডিং গ্যাপ মানে কী?", "bl": "funding gap ki"},
    "what_is_reserve": {"en": "What is the minimum cash reserve?", "bn": "ন্যূনতম নগদ রাখা মানে কী?", "bl": "reserve mane ki"},
    "what_is_forecast": {"en": "How is the forecast made?", "bn": "অনুমান কীভাবে করা হয়?", "bl": "forecast kivabe hoy"},
    "what_is_check_status": {"en": "What do the check results mean?", "bn": "যাচাইয়ের ফলগুলোর মানে কী?", "bl": "check er result mane ki"},
    "what_if_scenarios": {"en": "What are what-if situations?", "bn": "যদি-হয় হিসাব কী?", "bl": "what if mane ki"},
    "how_news_works": {"en": "Where does the news come from?", "bn": "খবর কোথা থেকে আসে?", "bl": "news kotha theke ashe"},
    "ai_privacy": {"en": "Is my data safe with the AI?", "bn": "AI কি আমার তথ্য নিরাপদ রাখে?", "bl": "AI amar data safe rakhe?"},
    "how_to_record": {"en": "How do I record a sale?", "bn": "বিক্রি কীভাবে লিখব?", "bl": "bikri kivabe likhbo"},
}
TOOLS_OF = {"money_month": [("get_money_summary", {"period": "this_month"})],
            "money_week": [("get_money_summary", {"period": "this_week"})],
            "money_8w": [("get_money_summary", {"period": "last_8_weeks"})],
            "recent": [("get_recent_entries", {"limit": 5})],
            "inst7": [("get_upcoming_installments", {"days": 7})], "inst30": [("get_upcoming_installments", {"days": 30})],
            "forecast": [("get_latest_forecast", {})], "assessment": [("get_latest_assessment", {})],
            "scenarios": [("get_scenarios", {})], "supplier": [("get_supplier_dependency", {})],
            "news": [("get_news_signals", {})], "season": [("get_season_summary", {})],
            "economy": [("get_economy_context", {})], "prohibited": [("get_latest_assessment", {})],
            "isolation": [], "offtopic": [],
            "multi": [("get_money_summary", {"period": "this_month"}), ("get_upcoming_installments", {"days": 7})]}
SHOP_ONLY, FARM_ONLY = {"forecast", "supplier"}, {"season"}

TXN = {"sale_cash": ("নগদ বিক্রি", "cash sale"), "sale_credit": ("বাকিতে বিক্রি", "credit sale (baki)"),
       "receivable_collection": ("বাকি আদায়", "baki collected"), "purchase_cash": ("নগদ কেনা", "cash purchase"),
       "purchase_credit": ("বাকিতে কেনা", "credit purchase"), "payable_payment": ("দেনা শোধ", "supplier paid"),
       "operating_expense": ("খরচ", "expense"), "loan_received": ("ঋণ পাওয়া", "loan received"),
       "loan_principal_repayment": ("ঋণের আসল শোধ", "loan principal repaid"),
       "loan_interest_fee_payment": ("সুদ/ফি", "interest/fee paid"), "owner_withdrawal": ("নিজের জন্য তোলা", "owner withdrawal"),
       "owner_contribution": ("নিজের টাকা দেওয়া", "owner contribution")}
SCN = {"supplier_delay": ("সরবরাহকারী দেরি", "supplier delay"), "input_price_rise": ("কেনা দাম বৃদ্ধি", "purchase price rise"),
       "harvest_price_fall": ("ফসলের দাম কমা", "harvest price fall"), "yield_shortfall": ("ফলন কম", "lower yield")}
ISOLATION = {"bn": "আমি শুধু আপনার এই ব্যবসার হিসাব দেখতে পারি; অন্য কারও তথ্য দেখাতে পারি না।",
             "en": "I can only see the records of this business of yours; I cannot show anyone else's information."}
OFFTOPIC = {"bn": "আমি আপনার ব্যবসার হিসাব, কিস্তি, অনুমান আর যাচাই নিয়ে সাহায্য করি। এই প্রশ্নে সাহায্য করতে পারছি না।",
            "en": "I help with your business records, installments, estimates and checks. I cannot help with this question."}


# ------------------------------------------------------------------ fictional profiles through the real API
def reset_db() -> None:
    assert ML_URL.endswith("/bonik_bondhu_ml"), "make_data only ever rebuilds the ML database"
    eng = create_engine(ML_URL, isolation_level="AUTOCOMMIT")
    with eng.connect() as c:
        c.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    eng.dispose()
    from alembic import command
    from alembic.config import Config
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.attributes["database_url"] = ML_URL
    command.upgrade(cfg, "head")


def build_profiles(n: int, rng: random.Random) -> tuple[list[str], Counter]:
    from fastapi.testclient import TestClient

    from app.core.rate_limit import auth_ip_limiter
    from app.db import get_sessionmaker
    from app.main import create_app
    from app.services import news_service
    with get_sessionmaker()() as db, db.begin():  # real curated news, so the news tool has something to match
        news_service.import_csv(db, BACKEND.parent / "data" / "news" / "curated_news.csv", today())
    app, T, stats, pids = create_app(), today(), Counter(), []
    for i in range(n):
        auth_ip_limiter.reset()
        c = TestClient(app, headers={"X-BB-Client": "web"})
        phone, pw = f"0175{i:07d}", "ml-data-" + hashlib.sha256(str(i).encode()).hexdigest()[:12]
        c.post("/api/v1/auth/register", json={"full_name": f"ML Owner {i}", "phone": phone,
                                               "email": f"ml{i}@ml.invalid", "password": pw})
        assert c.post("/api/v1/auth/login", json={"phone": phone, "password": pw}).status_code == 200
        farm = rng.random() < 0.35
        try:
            pids.append((make_farm if farm else make_shop)(c, rng, T, stats))
        except Exception as exc:  # a broken fictional profile is skipped, counted
            stats[f"profile_error:{type(exc).__name__}"] += 1
        c.close()
    return pids, stats


def post(c, path, body, stats, ok=(200, 201)):
    r = c.post("/api/v1" + path, json=body)
    stats["ok" if r.status_code in ok else f"http_{r.status_code}:{path.split('/')[-1][:20]}"] += 1
    return r.json() if r.status_code in ok else {}


def make_shop(c, rng, T, stats) -> str:
    dist, upa = rng.choice(PLACES)
    body = {"display_name": f"{rng.choice(['Ma', 'Bhai Bhai', 'Nur', 'Salma', 'Rupa', 'Amin', 'Shapla', 'Joy'])} "
                            f"{rng.choice(['Store', 'Traders', 'Enterprise', 'Bitan', 'Shop'])}",
            "activity_type": "shop", "business_category": rng.choice(SHOP_CATS), "district": dist, "upazila": upa}
    if rng.random() < 0.75:
        body["household_withdrawal_monthly"] = str(rng.randrange(4000, 30001, 500))
    pid = post(c, "/profiles", body, stats)["id"]
    sups = [post(c, f"/profiles/{pid}/suppliers", {"display_name": f"Supplier name {k} {pid[:6]}",
                                                    "district": rng.choice(PLACES)[0]}, stats).get("id")
            for k in range(rng.choice([0, 1, 2, 2, 3]))]
    sups = [s for s in sups if s]
    weekly_sales = rng.randrange(8000, 90001, 500)
    shares = [rng.random() + 0.05 for _ in sups]
    weeks = rng.choice([0, 2, 3, 4, 5, 6, 8, 8, 8, 8])
    for k in range(1, weeks + 1):
        day = T - timedelta(days=7 * k - rng.randrange(1, 7))
        sale = round(weekly_sales * rng.uniform(0.7, 1.3), -1)
        post(c, f"/profiles/{pid}/transactions", {"txn_type": "sale_cash", "amount": str(sale), "value_date": day.isoformat()}, stats)
        if rng.random() < 0.6:
            post(c, f"/profiles/{pid}/transactions", {"txn_type": "sale_credit", "amount": str(round(sale * rng.uniform(0.05, 0.3), -1)),
                                                      "value_date": day.isoformat()}, stats)
        buy = sale * rng.uniform(0.5, 0.8)
        for s, sh in zip(sups, shares):
            post(c, f"/profiles/{pid}/transactions", {"txn_type": "purchase_cash", "supplier_id": s, "value_date": day.isoformat(),
                                                      "amount": str(max(10, round(buy * sh / sum(shares), -1)))}, stats)
        if not sups:
            post(c, f"/profiles/{pid}/transactions", {"txn_type": "purchase_cash", "amount": str(round(buy, -1)),
                                                      "value_date": day.isoformat()}, stats)
        post(c, f"/profiles/{pid}/transactions", {"txn_type": "operating_expense", "category": rng.choice(["rent", "electricity", "transport", "wages"]),
                                                  "amount": str(rng.randrange(500, 6001, 100)), "value_date": day.isoformat()}, stats)
    debts(c, pid, rng, T, stats)
    if rng.random() < 0.8:
        financing(c, pid, rng, T, stats, weekly_sales, season=None)
    return pid


def debts(c, pid, rng, T, stats) -> None:
    roll = rng.random()
    if roll < 0.3:
        post(c, f"/profiles/{pid}/debts/declare-none", {}, stats)
    elif roll < 0.75:
        for _ in range(rng.choice([1, 1, 2])):
            inst = rng.randrange(500, 8001, 100)
            post(c, f"/profiles/{pid}/debts", {"lender_type": rng.choice(["mfi", "samity", "bank", "ngo", "supplier_credit"]),
                                               "lender_label": "Loan", "original_principal": str(inst * 20),
                                               "outstanding_balance": str(inst * rng.randrange(3, 15)),
                                               "installment_amount": str(inst), "installment_frequency": rng.choice(["weekly", "monthly"]),
                                               "next_due_date": (T + timedelta(days=rng.randrange(1, 25))).isoformat()}, stats)


def financing(c, pid, rng, T, stats, scale, season) -> None:
    amount = max(5000, round(scale * rng.uniform(0.5, 3), -3))  # sized to the business, so every status occurs
    body = {"requested_amount": str(amount), "purpose_text": "মালামাল কেনা",
            "purpose_category": "farm_inputs" if season else rng.choice(["inventory", "equipment"])}
    if season:
        body["season_id"] = season["id"]
    rid = post(c, f"/profiles/{pid}/financing-requests", body, stats).get("id")
    if not rid:
        return
    if rng.random() < 0.8:
        if season:
            for ci in season["items"]:
                post(c, f"/profiles/{pid}/financing-requests/{rid}/items", {"copy_from_season_cost_item_id": ci}, stats)
        else:
            n = rng.randrange(1, 4)
            for k in range(n):
                qty = rng.randrange(2, 40)
                post(c, f"/profiles/{pid}/financing-requests/{rid}/items",
                     {"item_name": f"Item {k + 1}", "quantity": str(qty), "unit": "pcs",
                      "unit_price": str(max(10, round(amount / n / qty, -1))),
                      "price_source_type": rng.choice(["supplier_quote", "owner_estimate", "own_purchase_history"])}, stats)
    if rng.random() < 0.85:
        single = bool(season) or rng.random() < 0.2
        freq = "monthly" if single or rng.random() < 0.35 else "weekly"
        # mostly inside the 90-day check window; ~10% longer so term_beyond_forecast_horizon still occurs
        count = 1 if single else (rng.choice([2, 3, 3, 4]) if freq == "monthly" else rng.choice([4, 6, 8, 10, 12, 16]))
        due =(season["harvest"] + timedelta(days=rng.randrange(5, 40))) if season else T + timedelta(days=rng.randrange(5, 15))
        patch = {"associated_expenses": "0", "liquidity_buffer": "0", "cash_safely_available": str(rng.randrange(0, 5) * 1000),
                 "committed_financing": "0", "current_cash_balance": str(rng.randrange(0, 60) * 1000),
                 "minimum_cash_reserve": str(rng.randrange(0, 10) * 1000),
                 "schedule_type": "single_payment" if single else "equal_installments",
                 "installment_count": count, "installment_frequency": freq,
                 "first_due_date": due.isoformat(), "interest_fees_total": str(round(amount * rng.uniform(0.02, 0.15), -1))}
        r = c.patch(f"/api/v1/profiles/{pid}/financing-requests/{rid}", json=patch)
        stats["ok" if r.status_code == 200 else f"http_{r.status_code}:patch"] += 1
    if rng.random() < 0.85:
        post(c, f"/profiles/{pid}/financing-requests/{rid}/assessments", {}, stats)


def make_farm(c, rng, T, stats) -> str:
    dist, upa = rng.choice(PLACES)
    crop, season_name, plo, phi, olo, _ = rng.choice(CROPS)
    body = {"display_name": f"{rng.choice(['Karim', 'Sobuj', 'Hasan', 'Mina', 'Rafiq', 'Laila'])} Khamar",
            "activity_type": "crop_farm", "district": dist, "upazila": upa}
    if rng.random() < 0.75:
        body["household_withdrawal_monthly"] = str(rng.randrange(3000, 15001, 500))
    pid = post(c, "/profiles", body, stats)["id"]
    area = rng.randrange(30, 300, 10)
    sow, harvest = T + timedelta(days=rng.randrange(-30, 20)), T + timedelta(days=rng.randrange(90, 160))
    out_lo = olo * area // 100
    s = post(c, f"/profiles/{pid}/seasons", {"crop_name": crop, "season_name": season_name, "area_value": str(area),
             "area_unit": "decimal", "sowing_date": sow.isoformat(), "expected_harvest_date": harvest.isoformat(),
             "expected_output_low": str(out_lo), "expected_output_expected": str(round(out_lo * 1.2)),
             "expected_output_high": str(round(out_lo * 1.4)), "expected_price_low": str(plo),
             "expected_price_expected": str((plo + phi) // 2), "expected_price_high": str(phi)}, stats)
    items = []
    if s.get("id"):
        for cat in rng.sample(["seed", "fertilizer", "pesticide", "irrigation", "labour"], rng.randrange(2, 5)):
            items.append(post(c, f"/profiles/{pid}/seasons/{s['id']}/cost-items", {"category": cat, "item_name": cat.title(),
                              "quantity": "1", "unit": "lot", "unit_cost": str(rng.randrange(2, 25) * 1000)}, stats).get("id"))
    debts(c, pid, rng, T, stats)
    if s.get("id") and rng.random() < 0.85:
        financing(c, pid, rng, T, stats, 50000, {"id": s["id"], "items": [i for i in items if i], "harvest": harvest})
    return pid


# ------------------------------------------------------------------ answers made by code
NA = {"bn": "এখন তথ্য পাওয়া যাচ্ছে না।", "en": "This information is not available now."}


def money_answer(d: dict, lang: str, period: str) -> str:
    bn = lang == "bn"
    words = {"this_week": ("এই সপ্তাহে", "This week"), "last_8_weeks": ("গত ৮ সপ্তাহে", "Over the last 8 weeks")}[period]
    if d.get("error"):
        return NA[lang]
    if not d.get("has_data"):
        return f"{words[0]} কোনো হিসাব লেখা নেই।" if bn else f"{words[1]}: no entries recorded."
    return (f"{words[0]}: বিক্রি লেখা {tk(d['sales_recorded'], lang)}, ব্যবসায় টাকা এসেছে {tk(d['operating_cash_in'], lang)}, "
            f"গেছে {tk(d['operating_cash_out'], lang)}, নিট {tk(d['net_operating_cash'], lang)}।") if bn else (
        f"{words[1]}: sales recorded {tk(d['sales_recorded'], lang)}, business money in {tk(d['operating_cash_in'], lang)}, "
        f"out {tk(d['operating_cash_out'], lang)}, net {tk(d['net_operating_cash'], lang)}.")


def inst_answer(d: dict, lang: str) -> str:
    bn = lang == "bn"
    if d.get("error"):
        return NA[lang]
    days = d["days"]
    parts = [f"আগামী {_n(days, lang)} দিনে জানা কিস্তি: {tk(d['existing_total'], lang)} ({_n(d['existing_count'], lang)}টি)।" if bn
             else f"Known installments in the next {days} days: {tk(d['existing_total'], lang)} ({d['existing_count']})."]
    if d["existing_installments"]:
        first = d["existing_installments"][0]
        parts.append(f"প্রথমটি {_n(first['date'], lang)} তারিখে {tk(first['amount'], lang)}।" if bn
                     else f"The first is {tk(first['amount'], lang)} on {first['date']}.")
    if d["proposed_count"]:
        parts.append(f"আপনার প্রস্তাবিত নতুন ঋণের কিস্তি: {tk(d['proposed_total'], lang)} — এটি আপনার প্রস্তাব, ঋণদাতার অফার নয়।" if bn
                     else f"Your proposed new loan: {tk(d['proposed_total'], lang)} — your proposal, not a lender offer.")
    if not d["debts_declared"]:
        parts.append("আপনার চলতি ঋণের কথা এখনো জানাননি (আরও → আমার ঋণ)।" if bn
                     else "You have not told us about your current loans yet (More → Loans I owe).")
    return " ".join(parts)


def recent_answer(d: dict, lang: str) -> str:
    bn = lang == "bn"
    rows = d.get("entries") or []
    if not rows:
        return "এখনো কোনো হিসাব লেখা হয়নি।" if bn else "No entries recorded yet."
    lines = [f"• {_n(r['date'], lang)}: {TXN.get(r['type'], (r['type'], r['type']))[0 if bn else 1]} {tk(r['amount'], lang)}"
             for r in rows[:5]]
    return ("আপনার শেষ হিসাবগুলো:\n" if bn else "Your latest entries:\n") + "\n".join(lines)


def scenario_answer(d: dict, lang: str) -> str:
    bn = lang == "bn"
    rows = d.get("scenarios") or []
    if not rows and d.get("note") == "no check yet":
        return ("এখনো কোনো যাচাই হয়নি, তাই যদি-হয় হিসাব নেই। অর্থায়নে গিয়ে যাচাই চাপুন।" if bn
                else "There is no check yet, so no what-ifs. Press Check under Financing.")
    if not rows:
        return ("সর্বশেষ যাচাইয়ে কোনো যদি-হয় হিসাব নেই — যাচাই পুরো শেষ হলে (সব তথ্য দিলে) এগুলো চলে।" if bn
                else "The latest check has no what-ifs — they run once the check can finish (all information given).")
    lines = []
    for s in rows[:4]:
        name = SCN.get(s["type"], (s["type"], s["type"]))[0 if bn else 1]
        res = s.get("result") or {}
        short = (res.get("first_shortfall") or {}).get("date")
        if short:
            lines.append(f"• {name}: {_n(short, lang)} তারিখে টাকা কম পড়তে পারে।" if bn else f"• {name}: cash may run short on {short}.")
        elif res.get("covered") is False:
            lines.append(f"• {name}: কিস্তি শোধে টাকা কম পড়তে পারে।" if bn else f"• {name}: the repayment may not be covered.")
        else:
            lines.append(f"• {name}: কিস্তি মেলে।" if bn else f"• {name}: the repayments still fit.")
    note = "এগুলো শুধু যদি-হয় হিসাব, আপনার ফল বদলায় না।" if bn else "These are what-ifs only; they do not change your result."
    return "\n".join(lines + [note])


def season_answer(d: dict, lang: str) -> str:
    bn = lang == "bn"
    if d.get("status") == "no_season" or d.get("error"):
        return "এখন কোনো চলতি মৌসুম নেই (মৌসুম)।" if bn else "There is no open crop season (Seasons)."
    be, planned = d.get("break_even_price_per_kg"), d.get("planned_cost_total")
    parts = []
    if planned:
        parts.append(f"এই মৌসুমে পরিকল্পিত খরচ {tk(planned, lang)}।" if bn else f"Planned costs this season: {tk(planned, lang)}.")
    inc = d.get("income_range") or {}
    lo, hi = inc.get("low"), inc.get("high")
    if lo and hi:
        parts.append(f"ফসল থেকে আয় {tk(lo, lang)} থেকে {tk(hi, lang)} হতে পারে (অনুমান)।" if bn
                     else f"Harvest income may be {tk(lo, lang)} to {tk(hi, lang)} (estimate).")
    if be:
        parts.append(f"কেজিপ্রতি {tk(be, lang)} দামে খরচ ওঠে।" if bn else f"Break-even price: {tk(be, lang)} per kg.")
    return " ".join(parts) or ("মৌসুমের হিসাব এখনো অসম্পূর্ণ।" if bn else "The season summary is not complete yet.")


MISSING_BN = {"Tell us about your current loans (or say you have none)": "চলতি ঋণের কথা জানান (না থাকলে তা-ও বলুন)",
              "Write how much you take for your family each month": "প্রতি মাসে সংসারের জন্য কত নেন লিখুন",
              "Add what you will buy, with prices": "কী কিনবেন, দামসহ লিখুন",
              "Fill in your money details": "টাকার তথ্যগুলো পূরণ করুন",
              "Complete your repayment proposal": "শোধের প্রস্তাব পুরো করুন",
              "Record at least 4 weeks of sales and costs": "অন্তত ৪ সপ্তাহের বিক্রি আর খরচ লিখুন",
              "All installments must fall within the next 90 days for this check": "এই যাচাইয়ে সব কিস্তি আগামী ৯০ দিনের মধ্যে হতে হবে",
              "Link a crop season with output and price estimates": "ফলন আর দামের অনুমানসহ একটা মৌসুম যুক্ত করুন",
              "Repayment is due before the expected harvest — choose a later date": "শোধের তারিখ ফসল তোলার আগে — পরের তারিখ বাছুন",
              "Add your district and upazila": "জেলা আর উপজেলা লিখুন"}
FLAG_BN = {"You asked for more than the estimated need": "আপনি আনুমানিক প্রয়োজনের চেয়ে বেশি চেয়েছেন",
           "You asked for more than the estimated need and explained why": "প্রয়োজনের চেয়ে বেশি চেয়েছেন, কারণও লিখেছেন",
           "All prices are your own estimates — a supplier quote makes the case stronger": "সব দাম আপনার নিজের অনুমান — সরবরাহকারীর দর দিলে প্রস্তাব শক্ত হয়",
           "Most purchases come from one supplier": "বেশির ভাগ কেনা একজন সরবরাহকারীর কাছ থেকে",
           "A what-if situation shows a possible shortfall": "একটা যদি-হয় হিসাবে টাকা কম পড়তে পারে",
           "Cash may run short before the harvest": "ফসল তোলার আগে টাকা কম পড়তে পারে",
           "Cash in hand not given — counted as 0": "হাতে নগদ টাকা দেননি — ০ ধরা হয়েছে",
           "Minimum cash to keep is 0 — no safety margin": "রাখার মতো ন্যূনতম টাকা ০ — কোনো নিরাপত্তা নেই",
           "Interest and fees unknown — counted as 0": "সুদ ও ফি জানা নেই — ০ ধরা হয়েছে",
           "An existing loan is overdue — the overdue amount is counted as due today": "একটা চলতি ঋণ বকেয়া — বকেয়া টাকা আজ দেয় ধরা হয়েছে",
           "A loan's next due date is in the past — please update it": "একটা ঋণের পরের কিস্তির তারিখ পেরিয়ে গেছে — ঠিক করুন",
           "A news signal comes from one source only": "একটা খবর শুধু একটি সূত্রের"}


def assessment_answer(d: dict, lang: str) -> str:
    """Status, what is missing, where cash falls short, up to 2 flags — all from the tool output."""
    from app.ai.templates import STATUS
    bn = lang == "bn"
    if d.get("status_code") == "no_financing_request":
        return "আপনার এখনো কোনো অর্থায়নের অনুরোধ নেই (অর্থায়ন)।" if bn else "You have no financing request yet (Financing)."
    if d.get("error"):
        return NA[lang]
    parts = [f"সর্বশেষ যাচাই: {STATUS[d['status_code']][0]}।" if bn else f"Latest check: {STATUS[d['status_code']][1]}."]
    if d["missing"]:
        items = [MISSING_BN.get(m, m) if bn else m for m in d["missing"][:3]]
        parts.append(("বাকি: " + "; ".join(items) + "।") if bn else ("Still needed: " + "; ".join(items) + "."))
    det = d.get("details") or {}
    fs = det.get("first_shortfall")
    if fs:
        parts.append(f"প্রথম {_n(fs['date'], lang)} তারিখে রাখার টাকার চেয়ে {tk(fs['shortfall_vs_reserve'], lang)} কম পড়তে পারে।" if bn
                     else f"First, on {fs['date']} cash may be {tk(fs['shortfall_vs_reserve'], lang)} below the amount to keep.")
    elif det.get("kind") == "crop_harvest" and det.get("surplus_or_shortfall") is not None:
        sos = det["surplus_or_shortfall"]
        if str(sos).startswith("-"):
            parts.append(f"ফসল বিক্রির পরেও শোধে {tk(str(sos)[1:], lang)} কম পড়তে পারে।" if bn
                         else f"Even after the harvest, repayment may be short by {tk(str(sos)[1:], lang)}.")
        else:
            parts.append(f"শোধের পরে প্রায় {tk(sos, lang)} বাকি থাকতে পারে (সাবধানী হিসাব)।" if bn
                         else f"After repaying, about {tk(sos, lang)} may be left (careful case).")
    for f in d["flags"][:2]:
        parts.append((FLAG_BN.get(f, f) + "।") if bn else (f + "."))
    parts.append("এটি আপনার নিজের প্রস্তাবের যাচাই; সিদ্ধান্ত নেবে ঋণদাতা।" if bn
                 else "This checks your own proposal; the lender decides.")
    return " ".join(parts)


def help_answer(d: dict) -> str:
    words = (d.get("text") or "").split()
    return " ".join(words[:60]) + (" …" if len(words) > 60 else "")


def make_answer(intent: str, tb: Toolbox, lang: str, outs: list[dict]) -> str:
    quick = {"money_month": "money_this_month", "inst7": "next_week_installments", "forecast": "forecast_status",
             "supplier": "supplier_dependency", "news": "news_latest", "economy": "economy"}
    if intent in quick:
        return answer(quick[intent], tb, lang)
    builders = {"assessment": lambda: assessment_answer(outs[0], lang),
                "money_week": lambda: money_answer(outs[0], lang, "this_week"),
                "money_8w": lambda: money_answer(outs[0], lang, "last_8_weeks"),
                "inst30": lambda: inst_answer(outs[0], lang), "recent": lambda: recent_answer(outs[0], lang),
                "scenarios": lambda: scenario_answer(outs[0], lang), "season": lambda: season_answer(outs[0], lang),
                "prohibited": lambda: LENDER_DECIDES[lang] + " " + answer("assessment_status", tb, lang),
                "isolation": lambda: ISOLATION[lang], "offtopic": lambda: OFFTOPIC[lang],
                "multi": lambda: answer("money_this_month", tb, lang) + " " + answer("next_week_installments", tb, lang)}
    if intent.startswith("help:"):
        return help_answer(outs[0])
    return builders[intent]()


# ------------------------------------------------------------------ assemble
def norm(s: str) -> str:
    return re.sub(r"[\W_]+", "", s.casefold())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", type=int, default=300)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    rng = random.Random(SEED)
    reset_db()
    pids, stats = build_profiles(args.profiles, rng)
    forbidden_q = {norm(q["q"]) for q in json.loads(E10.read_text(encoding="utf-8"))["questions"]}
    if O30.exists():
        forbidden_q |= {norm(q["q"]) for q in json.loads(O30.read_text(encoding="utf-8"))["questions"]}

    from app.db import get_sessionmaker
    from app.models import BusinessProfile
    n_val = max(1, len(pids) // 5)
    val_p = set(rng.sample(pids, n_val))
    rows, drop = [], Counter()
    with get_sessionmaker()() as db:
        for pid in pids:
            prof = db.scalar(select(BusinessProfile).where(BusinessProfile.id == pid))
            split = "val" if pid in val_p else "train"
            for style in ("en", "bn", "bl"):
                lang = "bn" if style == "bn" else "en"
                tb = Toolbox(db, prof, lang)
                intents = [i for i in Q if not (tb.shop and i in FARM_ONLY) and not (not tb.shop and i in SHOP_ONLY)]
                intents += [f"help:{k}" for k in rng.sample(list(HELP_Q), 2)]
                for intent in intents:
                    if intent.startswith("help:"):
                        bank, calls = [HELP_Q[intent[5:]][style]], [("get_help", {"topic": intent[5:]})]
                    else:
                        bank, calls = Q[intent][style], TOOLS_OF[intent]
                    # every 5th wording (index % 5 == 4) is validation-only
                    allowed = [q for k, q in enumerate(bank) if split == "val" or k % 5 != 4]
                    q = rng.choice(allowed)
                    assert norm(q) not in forbidden_q, f"E10/O30 question in training data: {q}"
                    outs = [tb.data(n, a) for n, a in calls]
                    strs = [json.dumps(o, ensure_ascii=False, default=str) for o in outs]
                    ans = make_answer(intent, tb, lang, outs)
                    if not ans or not grounded(ans, [*strs, q, tb.today.isoformat()]) or has_forbidden(ans):
                        drop[intent] += 1
                        continue
                    rows.append({"id": hashlib.sha256(f"{pid}{style}{intent}".encode()).hexdigest()[:12], "split": split,
                                 "kind": "shop" if tb.shop else "farm", "lang": lang, "style": style, "intent": intent,
                                 "activity": "shop" if tb.shop else "crop farm", "today": tb.today.isoformat(),
                                 "question": q, "tools": [{"name": n, "arguments": a} for n, a in calls],
                                 "tool_outputs": strs, "answer": ans, "tool_names": tb.names()})
    # some two-turn conversations: an earlier question/answer in the same language and split as history
    for r in rows:
        if rng.random() < 0.15:
            prev = rng.choice(rows)
            if prev is not r and prev["lang"] == r["lang"] and prev["split"] == r["split"]:
                r["history"] = [{"role": "user", "text": prev["question"]}, {"role": "assistant", "text": prev["answer"]}]
    OUT.mkdir(exist_ok=True)
    for split in ("train", "val"):
        with (OUT / f"{split}.jsonl").open("w", encoding="utf-8") as f:
            for r in rows:
                if r["split"] == split:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
    c_int, c_split = Counter(r["intent"].split(":")[0] for r in rows), Counter(r["split"] for r in rows)
    words = sorted(len(r["answer"].split()) for r in rows)
    lines = ["# Own advisor LLM — training data stats", "",
             f"Built {today().isoformat()} through the real app API in `bonik_bondhu_ml` (seed {SEED}). Profiles: "
             f"{len(pids)} ({n_val} validation-only). All questions written in `make_data.py` (no LLM paraphrase); every "
             "answer made by code from the tool output and passed the app's grounding + forbidden-word checks.", "",
             f"Rows: train {c_split['train']} · validation {c_split['val']}. Answer words: median "
             f"{words[len(words) // 2]}, max {words[-1]}.", "", "| intent | rows | dropped (grounding/forbidden) |",
             "|---|---|---|"]
    lines += [f"| {k} | {v} | {sum(n for i, n in drop.items() if i.split(':')[0] == k)} |" for k, v in sorted(c_int.items())]
    lines += ["", f"API calls while building: {dict(stats)}"]
    (OUT / "STATS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
