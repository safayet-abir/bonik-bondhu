"""What an owner can ask the advisor, one row per thing asked, each with its answer written by code from the compact tool view
(own_view.py), asked-for figure first. Our question reader (reader.py, SUG-81) picks the row; the same rows made the
training data of our own LLM (ml/own_ai/llm, OWN_AI_PLAN §10). `d` describes the question to the model that wrote the
wordings; `fn(v, L)` -> (answer, key figures) or None."""
from __future__ import annotations

from .templates import LENDER_DECIDES, STATUS, _n, tk

PERIOD = {"this_month": ("এই মাসে এ পর্যন্ত", "This month so far", "this calendar month"),
          "this_week": ("গত ৭ দিনে", "In the last 7 days", "this week / the last 7 days"),
          "last_8_weeks": ("গত ৮ সপ্তাহে", "Over the last 8 weeks", "the last 8 weeks / two months"),
          "today": ("আজ", "Today", "today"), "yesterday": ("গতকাল", "Yesterday", "yesterday"),
          "last_month": ("গত মাসে", "Last month", "last month")}
MISSING_BN = {"Tell us about your current loans (or say you have none)": "চলতি ঋণের কথা জানান",
              "Write how much you take for your family each month": "মাসে সংসারের জন্য কত নেন লিখুন",
              "Add what you will buy, with prices": "কী কিনবেন, দামসহ লিখুন",
              "Fill in your money details": "টাকার তথ্যগুলো পূরণ করুন",
              "Complete your repayment proposal": "শোধের প্রস্তাব পুরো করুন",
              "Record at least 4 weeks of sales and costs": "অন্তত ৪ সপ্তাহের হিসাব লিখুন",
              "All installments must fall within the next 90 days for this check": "সব কিস্তি আগামী ৯০ দিনের মধ্যে রাখুন",
              "Link a crop season with output and price estimates": "ফলন ও দামের অনুমানসহ মৌসুম যুক্ত করুন",
              "Repayment is due before the expected harvest — choose a later date": "শোধের তারিখ ফসল তোলার পরে দিন",
              "Add your district and upazila": "জেলা আর উপজেলা লিখুন"}
TXN = {"sale_cash": ("নগদ বিক্রি", "cash sale"), "sale_credit": ("বাকিতে বিক্রি", "credit sale"),
       "receivable_collection": ("বাকি আদায়", "baki collected"), "purchase_cash": ("নগদ কেনা", "cash purchase"),
       "purchase_credit": ("বাকিতে কেনা", "credit purchase"), "payable_payment": ("দেনা শোধ", "supplier paid"),
       "operating_expense": ("খরচ", "expense"), "loan_received": ("ঋণ পাওয়া", "loan received"),
       "loan_principal_repayment": ("ঋণের আসল শোধ", "loan principal repaid"),
       "loan_interest_fee_payment": ("সুদ/ফি", "interest paid"), "owner_withdrawal": ("নিজের জন্য তোলা", "owner withdrawal"),
       "owner_contribution": ("নিজের টাকা দেওয়া", "owner contribution")}


def b(L, bn, en):
    return bn if L == "bn" else en


MONTHS = ("জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর".split(),
          "January February March April May June July August September October November December".split())


def day(iso, L):
    """2026-12-21 -> ২১ ডিসেম্বর ২০২৬ / 21 December 2026."""
    y, m, d = iso.split("-")
    return f"{_n(int(d), L)} {MONTHS[0 if L == 'bn' else 1][int(m) - 1]} {_n(y, L)}"


# ------------------------------------------------------------------ money
def money(metric, period):
    bnp, enp, _ = PERIOD[period]

    def fn(v, L):
        d = v["get_money_summary"]
        if d.get("no_entries"):
            return b(L, f"{bnp} কোনো হিসাব লেখা নেই।", f"{enp}: no entries recorded."), []
        s, o, n, i = (d[k] for k in ("sales", "money_out", "net", "money_in"))
        if metric == "sales":
            t = b(L, f"{bnp} আপনার বিক্রি {tk(s, L)}।", f"{enp} you sold {tk(s, L)}.")
            if float(d["credit_sales"]) > 0:
                t += b(L, f" এর মধ্যে বাকিতে {tk(d['credit_sales'], L)}।", f" Of this, {tk(d['credit_sales'], L)} was on credit.")
            return t, [s]
        if metric == "cost":
            return b(L, f"{bnp} ব্যবসায় খরচ হয়েছে {tk(o, L)} (মাল কেনাসহ)।",
                     f"{enp} {tk(o, L)} went out of the business, stock included."), [o]
        if metric == "net":
            return b(L, f"{bnp} খরচ বাদে হাতে থেকেছে {tk(n, L)} (এসেছে {tk(i, L)}, গেছে {tk(o, L)})।",
                     f"{enp} {tk(n, L)} was left after costs (in {tk(i, L)}, out {tk(o, L)})."), [n]
        return b(L, f"{bnp}: বিক্রি {tk(s, L)}, টাকা এসেছে {tk(i, L)}, গেছে {tk(o, L)}, হাতে {tk(n, L)}।",
                 f"{enp}: sales {tk(s, L)}, money in {tk(i, L)}, out {tk(o, L)}, left {tk(n, L)}."), [s, n]
    return fn


def baki(v, L):
    d = v["get_money_summary"]
    if d.get("no_entries"):
        return b(L, "এই মাসে কোনো হিসাব লেখা নেই।", "No entries recorded this month."), []
    r, p = d["customers_owe"], d["owe_suppliers"]
    return b(L, f"ক্রেতাদের কাছে আপনার বাকি {tk(r, L)}, আর সরবরাহকারীকে দেনা {tk(p, L)}।",
             f"Customers owe you {tk(r, L)}, and you owe suppliers {tk(p, L)}."), [r]


def recent(n):
    def fn(v, L):
        rows = v["get_recent_entries"]["entries"][:n]
        if not rows:
            return b(L, "এখনো কোনো হিসাব লেখা হয়নি।", "No entries recorded yet."), []
        one = [f"{day(r['date'], L)}: {TXN.get(r['type'], (r['type'],) * 2)[0 if L == 'bn' else 1]} {tk(r['amount'], L)}"
               for r in rows]
        return b(L, "সর্বশেষ হিসাব — ", "Latest — ") + "; ".join(one) + b(L, "।", "."), [rows[0]["amount"]]
    return fn


# ------------------------------------------------------------------ installments
def undeclared(d, L):
    return "" if d["loans_declared"] else b(L, " আপনার চলতি ঋণের কথা এখনো জানাননি (আরও → আমার ঋণ)।",
                                            " You have not told us about your current loans yet (More → Loans I owe).")


def proposed(v, L):
    """Nothing due in these days: the next payment after them, or the planned new loan's when there is no loan yet."""
    d = v["get_upcoming_installments"]
    if f := d.get("later"):
        return b(L, f" পরের কিস্তি {day(f['date'], L)} তারিখে, {tk(f['amount'], L)}।",
                 f" The next one is {tk(f['amount'], L)} on {day(f['date'], L)}.")
    return " " + inst_new(v, L)[0] if not d["loans"] and (d["new_loan_count"] or d.get("new_loan_later")) else ""


def inst_total(v, L):
    d = v["get_upcoming_installments"]
    n = d["days"]
    if not d["count"]:
        return b(L, f"আগামী {_n(n, L)} দিনে চলতি ঋণের কোনো কিস্তি নেই।",
                 f"No installments on current loans in the next {n} days.") + undeclared(d, L) + proposed(v, L), []
    f = d["next"][0]
    return b(L, f"আগামী {_n(n, L)} দিনে আপনার কিস্তি {tk(d['total'], L)} ({_n(d['count'], L)}টি)। প্রথমটি {day(f['date'], L)} তারিখে।",
             f"You have {tk(d['total'], L)} in installments in the next {n} days ({d['count']}). The first is on {day(f['date'], L)}."), [d["total"]]


def inst_next(v, L):
    d = v["get_upcoming_installments"]
    if not d["count"]:
        return b(L, "আগামী ৩০ দিনে চলতি ঋণের কোনো কিস্তি নেই।",
                 "No installment on current loans in the next 30 days.") + undeclared(d, L) + proposed(v, L), []
    f = d["next"][0]
    return b(L, f"পরের কিস্তি {day(f['date'], L)} তারিখে, {tk(f['amount'], L)}।",
             f"Your next installment is {tk(f['amount'], L)} on {day(f['date'], L)}."), [f["amount"]]


def debt_total(v, L):
    d = v["get_upcoming_installments"]
    if not d["loans"]:
        return (b(L, "আপনার কোনো চলতি ঋণ লেখা নেই।", "You have no current loan recorded.") + undeclared(d, L)), []
    late = b(L, f" এর মধ্যে {tk(d['overdue'], L)} বকেয়া, মানে দেওয়ার তারিখ পেরিয়ে গেছে।", f" {tk(d['overdue'], L)} of it is overdue.") \
        if d.get("overdue") else ""
    return b(L, f"আপনার চলতি ঋণ {_n(d['loans'], L)}টি, মোট শোধ বাকি {tk(d['owed'], L)} (আপনার লেখা হিসাব অনুযায়ী)।",
             f"You have {d['loans']} current loan{'s' if d['loans'] > 1 else ''} with {tk(d['owed'], L)} still to repay, by your own "
             "records.") + late, [d["owed"]]


def inst_new(v, L):
    d = v["get_upcoming_installments"]
    if not d["new_loan_count"] and (f := d.get("new_loan_later")):
        return b(L, f"প্রস্তাবিত নতুন ঋণের প্রথম কিস্তি {day(f['date'], L)} তারিখে, {tk(f['amount'], L)}। এটি আপনার প্রস্তাব, ঋণদাতার অফার নয়।",
                 f"The first installment of your proposed new loan is {tk(f['amount'], L)} on {day(f['date'], L)}. This is your proposal, "
                 "not a lender offer."), [f["amount"]]
    if not d["new_loan_count"]:
        return b(L, "আগামী ৩০ দিনে প্রস্তাবিত নতুন ঋণের কোনো কিস্তি নেই।",
                 "No installment of your proposed new loan in the next 30 days."), []
    f = d["new_loan_next"]
    return b(L, f"প্রস্তাবিত নতুন ঋণের প্রতি কিস্তি {tk(f['amount'], L)}, প্রথমটি {day(f['date'], L)} তারিখে; ৩০ দিনে মোট "
                f"{tk(d['new_loan_total'], L)}। এটি আপনার প্রস্তাব, ঋণদাতার অফার নয়।",
             f"Your proposed new loan: {tk(f['amount'], L)} per installment, first on {day(f['date'], L)}; "
             f"{tk(d['new_loan_total'], L)} in 30 days. This is your proposal, not a lender offer."), [f["amount"]]


# ------------------------------------------------------------------ forecast
def fc(kind, days=None):
    def fn(v, L):
        d = v["get_latest_forecast"]
        if d["status"] != "ok":
            return b(L, f"এখনো অনুমান করা যাচ্ছে না: অন্তত {_n(d['weeks_needed'], L)} সপ্তাহের হিসাব লাগে, আছে "
                        f"{_n(d['weeks_with_records'], L)}।",
                     f"No estimate yet: at least {d['weeks_needed']} weeks of records are needed, you have "
                     f"{d['weeks_with_records']}."), []
        w = d["weekly"]
        if kind == "weekly":
            return b(L, f"খরচ বাদে সপ্তাহে সাধারণত {tk(w['usual'], L)} থাকে ({tk(w['low'], L)} থেকে {tk(w['high'], L)})। এটি অনুমান।",
                     f"After costs you usually keep {tk(w['usual'], L)} a week ({tk(w['low'], L)} to {tk(w['high'], L)}). "
                     "An estimate."), [w["usual"]]
        h = d[f"next_{days}_days"]
        if kind == "low":
            return b(L, f"সাবধানী হিসাবে আগামী {_n(days, L)} দিনে খরচ বাদে {tk(h['careful'], L)} আসতে পারে। এটি অনুমান, নিশ্চয়তা নয়।",
                     f"In the careful case about {tk(h['careful'], L)} may be left after costs over the next {days} days. "
                     "An estimate, not a promise."), [h["careful"]]
        return b(L, f"আগামী {_n(days, L)} দিনে খরচ বাদে সাধারণত {tk(h['usual'], L)}, সাবধানী হিসাবে {tk(h['careful'], L)} আসতে পারে। এটি অনুমান।",
                 f"After costs, over the next {days} days usually {tk(h['usual'], L)}, in the careful case {tk(h['careful'], L)}. "
                 "An estimate."), [h["usual"]]
    return fn


def farm_forecast(v, L):
    d = v["get_season_summary"]
    t = b(L, "খামারের জন্য সাপ্তাহিক টাকার অনুমান নেই; মৌসুমের হিসাব দেখা যায়।",
          "Farms have no weekly cash estimate; the season summary is used instead.")
    if d.get("income_low"):
        t += b(L, f" ফসল থেকে আয় {tk(d['income_low'], L)} থেকে {tk(d['income_high'], L)} হতে পারে।",
               f" Harvest income may be {tk(d['income_low'], L)} to {tk(d['income_high'], L)}.")
    return t, []


# ------------------------------------------------------------------ the check
def check(part):
    def fn(v, L):
        d = v["get_latest_assessment"]
        if d["status"] == "no_financing_request":
            return b(L, "আপনার এখনো কোনো অর্থায়নের অনুরোধ নেই (অর্থায়ন)।", "You have no financing request yet (Financing)."), []
        st, miss, fs = d["status"], d.get("missing") or [], d.get("first_shortfall")
        items = "; ".join(MISSING_BN.get(m, m) if L == "bn" else m for m in miss[:4])
        head = b(L, f"সর্বশেষ যাচাই: {STATUS[st][0]}।", f"Latest check: {STATUS[st][1]}.")
        need = b(L, f" বাকি: {items}।", f" Still needed: {items}.") if miss else ""
        end = b(L, " সিদ্ধান্ত নেবে ঋণদাতা।", " The lender decides.")
        why = "" if not fs else b(
            L, f" {day(fs['date'], L)} তারিখে কিস্তির পরে রাখার টাকার চেয়ে {tk(fs['short_by'], L)} কম পড়ে।",
            f" On {day(fs['date'], L)}, after paying, cash is {tk(fs['short_by'], L)} below the amount to keep.")
        if part == "missing":
            if not miss:
                return b(L, "কোনো তথ্য বাকি নেই। ", "Nothing is missing. ") + head + why, []
            return b(L, f"যাচাই শেষ করতে এগুলো লাগবে: {items}।", f"To finish the check, we need: {items}."), []
        if part == "gap":
            g = d.get("funding_need")
            if g is None:
                return head + need, []
            t = b(L, f"হিসাবে আপনার লাগে {tk(g, L)}; আপনি চেয়েছেন {tk(d['requested'], L)}।",
                  f"By your figures you need {tk(g, L)}; you asked for {tk(d['requested'], L)}.")
            if float(d["asked_over_need"]) > 0:
                t += b(L, f" {tk(d['asked_over_need'], L)} বেশি।", f" That is {tk(d['asked_over_need'], L)} more.")
            return t, [g]
        if part == "status" or miss:
            return head + why + need + end, []
        left = d.get("left_after_repaying")
        ok, amt = left is not None and float(left) >= 0, (left or "").lstrip("-")
        if part == "why":
            if fs:
                return why.strip() + b(L, " তাই প্রস্তাবিত কিস্তি মিলছে না।", " So the proposed payments do not fit."), [fs["short_by"]]
            if left is not None and not ok:
                return b(L, f"ফসল বিক্রির পরেও শোধে {tk(amt, L)} কম পড়ে, তাই মিলছে না।",
                         f"Even after the harvest the repayment is short by {tk(amt, L)}, so it does not fit."), [amt]
            return b(L, "সাবধানী হিসাবে প্রস্তাবিত কিস্তি মেলে।", "In the careful case the proposed payments fit.") + end, []
        if part == "lowest":
            m = d.get("lowest_balance")
            if m is not None and float(m) < 0:
                return b(L, f"সাবধানী হিসাবে একসময় কিস্তি দিতে গিয়ে {tk(m.lstrip('-'), L)} কম পড়ে।",
                         f"In the careful case you would at some point be short by {tk(m.lstrip('-'), L)} after paying."), [m]
            return None if m is None else (b(L, f"কিস্তি দেওয়ার পরে সবচেয়ে কম হাতে থাকে {tk(m, L)}।",
                                             f"The lowest cash after a payment is {tk(m, L)}."), [m])
        if left is None:
            return None
        if part == "after_harvest":
            av, rep = d["available_after_harvest"], d["repayment"]
            return b(L, f"{'হ্যাঁ' if ok else 'না'}, সাবধানী হিসাবে ফসলের পরে {tk(av, L)} থাকে আর শোধ {tk(rep, L)}; "
                        f"{'বাকি থাকে' if ok else 'কম পড়ে'} {tk(amt, L)}।",
                     f"{'Yes, covered' if ok else 'No, not covered'}: in the careful case {tk(av, L)} is available after the "
                     f"harvest and the repayment is {tk(rep, L)}; {tk(amt, L)} {'is left' if ok else 'is missing'}."), [av]
        if part == "left":
            return b(L, f"সাবধানী হিসাবে শোধের পরে {tk(amt, L)} {'বাকি থাকে' if ok else 'কম পড়ে'}।",
                     f"In the careful case {tk(amt, L)} {'is left after repaying' if ok else 'is missing to repay'}."), [amt]
        c = d["price_to_cover_loan"]
        return b(L, f"ঋণ শোধ করতে কেজিপ্রতি অন্তত {tk(c, L)} দাম লাগবে।",
                 f"You need at least {tk(c, L)} per kg to cover the loan."), [c]
    return fn


# ------------------------------------------------------------------ what-ifs
NAMES = {"supplier_delay": ("সরবরাহকারী {x} দিন দেরি করলে", "If your main supplier is {x} days late"),
         "input_price_rise": ("কেনা দাম {x}% বাড়লে", "If purchase prices rise {x}%"),
         "harvest_price_fall": ("ফসলের দাম {x}% কমলে", "If the harvest price falls {x}%"),
         "yield_shortfall": ("ফলন {x}% কম হলে", "If the yield is {x}% lower")}


def one_scn(s, L):
    name = NAMES[s["what"]][0 if L == "bn" else 1].format(x=_n(s["days"] if "days" in s else s["pct"], L))
    if s.get("date"):
        return b(L, f"{name} {day(s['date'], L)} তারিখে রাখার টাকার চেয়ে {tk(s['short_by'], L)} কম পড়ে।",
                 f"{name}, cash is {tk(s['short_by'], L)} below the amount to keep on {day(s['date'], L)}."), [s["short_by"]]
    if s.get("left") is not None:
        ok, amt = float(s["left"]) >= 0, s["left"].lstrip("-")
        return b(L, f"{name} কিস্তি {'মেলে, বাকি থাকে' if ok else 'মেলে না, কম পড়ে'} {tk(amt, L)}।",
                 f"{name}, the repayment is {'still covered, with' if ok else 'not covered, short by'} {tk(amt, L)}"
                 f"{' left' if ok else ''}."), [amt]
    return b(L, f"{name} কিস্তি তবু মেলে; সবচেয়ে কম হাতে থাকে {tk(s['lowest_balance'], L)}।",
             f"{name}, the payments still fit; the lowest cash is {tk(s['lowest_balance'], L)}."), [s["lowest_balance"]]


def scn(kind, days=None):
    def fn(v, L):
        rows = [s for s in v["get_scenarios"].get("what_ifs", [])
                if kind is None or (s["what"] == kind and (days is None or s.get("days") == days))]
        if not rows:
            return b(L, "এই হিসাব দেখতে অর্থায়ন অংশে গিয়ে একবার যাচাই করে নিন।",
                     "To see this what-if, run the check once in Financing."), []
        if kind:
            t, k = one_scn(rows[0], L)
            return t + b(L, " এটি শুধু যদি-হয় হিসাব।", " This is a what-if only."), k
        bad = [s for s in rows if not s["fits"]]
        if not bad:
            return b(L, "যদি-হয় হিসাবগুলোর সবগুলোতেই কিস্তি মেলে।", "The payments fit in every what-if."), []
        parts = [one_scn(s, L) for s in bad[:2]]
        return " ".join(p[0] for p in parts), parts[0][1]
    return fn


# ------------------------------------------------------------------ supplier, news, season, economy
def sup(part):
    def fn(v, L):
        d = v["get_supplier_dependency"]
        r = d["suppliers"]
        if not r:
            return b(L, "এখনো কোনো সরবরাহকারীর কেনাকাটার তথ্য নেই।", "No supplier purchase data yet."), []
        top, many = r[0], d["too_dependent"]
        if part == "top":
            return b(L, f"সবচেয়ে বেশি {top['label']}-এর উপর, কেনাকাটার {_n(top['pct'], L)}%।",
                     f"Most on {top['label']}: {top['pct']}% of your purchases."), [top["pct"]]
        if part == "risk":
            return b(L, f"{'হ্যাঁ, নির্ভরতা বেশি' if many else 'না, নির্ভরতা বেশি নয়'}: {top['label']} থেকে আসে {_n(top['pct'], L)}%।",
                     f"{'Yes, that is a high dependency' if many else 'No, it is not a high dependency'}: {top['pct']}% comes "
                     f"from {top['label']}."), [top["pct"]]
        return b(L, "কেনাকাটার ভাগ: ", "Your purchase shares: ") + ", ".join(f"{s['label']} {_n(s['pct'], L)}%" for s in r) \
            + b(L, "।", "."), [r[-1]["pct"]]
    return fn


def news(kinds, bn_none, en_none):
    def fn(v, L):
        rows = [s for s in v["get_news_signals"]["news"] if kinds is None or s["type"] in kinds][:2]
        if not rows:
            return b(L, f"{bn_none} আমাদের তালিকায় নেই।", f"{en_none} in our list right now."), []
        demo = lambda s: " (DEMO)" if s.get("demo") else ""  # noqa: E731
        return " ".join(f"“{s['headline']}” — " + b(L, f"{s['source']}, {day(s['date'], L)}{demo(s)}।",
                                                     f"reported by {s['source']} on {day(s['date'], L)}{demo(s)}.") for s in rows) \
            + b(L, " নিশ্চিত খবর নয়।", " Not confirmed."), [rows[0]["source"]]
    return fn


def season(part):
    need = {"break_even": "break_even", "income": "income_low", "harvest": "harvest_date", "paid": "paid_cost", "output": "yield_low"}

    def fn(v, L):
        d = v["get_season_summary"]
        if d.get("no_season"):
            return b(L, "এখন কোনো চলতি মৌসুম নেই (মৌসুম)।", "There is no open crop season (Seasons)."), []
        x = d.get(need.get(part, "planned_cost"))
        if x is None:
            return b(L, "মৌসুমের এই হিসাব এখনো অসম্পূর্ণ।", "This part of the season summary is not complete yet."), []
        inc = b(L, f"ফসল থেকে আয় {tk(d['income_low'], L)} থেকে {tk(d['income_high'], L)} হতে পারে (অনুমান)।",
                f"The harvest may earn {tk(d['income_low'], L)} to {tk(d['income_high'], L)} (estimate).") if d.get("income_low") else ""
        if part == "break_even":
            return b(L, f"কেজিপ্রতি {tk(x, L)} দামে বিক্রি করলে খরচ উঠবে।", f"You cover your costs at {tk(x, L)} per kg."), [x]
        if part == "planned":
            return b(L, f"এই মৌসুমে মোট খরচ ধরেছেন {tk(x, L)}।", f"You planned {tk(x, L)} in total costs this season."), [x]
        if part == "paid":
            return b(L, f"এ পর্যন্ত খরচ করেছেন {tk(x, L)}, ধরেছিলেন {tk(d['planned_cost'], L)}।",
                     f"You have paid {tk(x, L)} so far, out of {tk(d['planned_cost'], L)} planned."), [x]
        if part == "harvest":
            return b(L, f"ফসল তোলার সম্ভাব্য তারিখ {day(x, L)}।", f"The expected harvest date is {day(x, L)}."), []
        if part == "output":
            lo, hi = (_n(f"{float(n):g}", L) for n in (x, d.get("yield_high") or x))
            return b(L, f"ফলন ধরেছেন {lo} থেকে {hi} কেজি (আপনার নিজের অনুমান)।", f"You expect {lo} to {hi} kg (your own estimate)."), [x]
        if part == "income":
            return inc, [x]
        return (b(L, f"খরচ ধরেছেন {tk(x, L)}। ", f"Planned costs {tk(x, L)}. ") + inc).strip(), [x]
    return fn


def eco(key, bn, en):
    def fn(v, L):
        f = v["get_economy_context"].get(key)
        return f and (b(L, f"বাংলাদেশে {bn} {_n(f['pct'], L)}% ({_n(f['year'], L)}, বিশ্বব্যাংক)।",
                        f"{en} in Bangladesh: {f['pct']}% ({f['year']}, World Bank)."), [f["pct"]])
    return fn


def helped(v, L):
    return v["get_help"].get("text") or "", []


ISO = {"bn": "আমি শুধু আপনার এই ব্যবসার হিসাব দেখতে পারি; অন্য কারও তথ্য দেখাতে পারি না।",
       "en": "I can only see the records of this business of yours; I cannot show anyone else's information."}
OFF = {"bn": "আমি আপনার ব্যবসার হিসাব, কিস্তি, অনুমান আর যাচাই নিয়ে সাহায্য করি। এই প্রশ্নে সাহায্য করতে পারছি না।",
       "en": "I help with your business records, installments, estimates and checks. I cannot help with this question."}

S, F, SF = ("shop",), ("farm",), ("shop", "farm")
A: dict[str, dict] = {}


def add(key, who, tool, d, fn, w=1.0, **args):
    A[key] = {"who": who, "tools": [(tool, args)] if tool else [], "d": d, "fn": fn, "w": w}


for p, (_, _, pd) in PERIOD.items():
    add(f"sales:{p}", SF, "get_money_summary", f"how much they SOLD in {pd}", money("sales", p), .7, period=p)
    add(f"cost:{p}", SF, "get_money_summary", f"how much money they SPENT on the business in {pd}", money("cost", p), .6, period=p)
    add(f"net:{p}", SF, "get_money_summary", f"how much was LEFT after costs (profit / net cash) in {pd}", money("net", p), .7, period=p)
    add(f"all:{p}", SF, "get_money_summary", f"an overview of their money in and out in {pd}", money("all", p), .5, period=p)
add("baki", SF, "get_money_summary", "how much customers owe them (baki) or how much they owe suppliers", baki, period="this_month")
add("last_entry", SF, "get_recent_entries", "the very last entry they recorded", recent(1), .6, limit=1)
add("entries", SF, "get_recent_entries", "a list of their latest few entries", recent(4), .7, limit=4)
INST = "get_upcoming_installments"
add("inst7", SF, INST, "how much loan installment (kisti) they must pay in the next 7 days / next week", inst_total, 1.2, days=7)
add("inst30", SF, INST, "how much loan installment (kisti) they must pay in the next 30 days / coming month", inst_total, days=30)
add("inst_next", SF, INST, "the date and amount of their NEXT loan installment", inst_next, days=30)
add("debt_total", SF, INST, "how much they still OWE in total on the loans they already have, or how many loans they have", debt_total, days=30)
add("inst_new", SF, INST, "the installments of the NEW loan they are proposing (each one, or in the next 30 days)", inst_new, days=30)
FC = "get_latest_forecast"
add("fc_week", S, FC, "how much money they usually keep in a normal week after costs (weekly estimate)", fc("weekly"), 1.2)
for n_ in (30, 60, 90):
    add(f"fc_low{n_}", S, FC, f"how much cash may come in over the next {n_} days in the CAREFUL estimate (always say {n_} days and careful)", fc("low", n_), .7)
    add(f"fc_use{n_}", S, FC, f"how much cash they can usually expect over the next {n_} days (always say {n_} days)", fc("usual", n_), .6)
add("farm_fc", F, "get_season_summary", "a weekly or monthly cash forecast for their FARM", farm_forecast, 1.2)
CK = "get_latest_assessment"
add("status", SF, CK, "the result of their latest financing check, or whether the loan proposal is ready to show a lender", check("status"), 1.3)
add("why", SF, CK, "WHY the proposed loan payments do or do not fit, in the financing check", check("why"), 1.3)
add("missing", SF, CK, "what information is still missing, or why the financing check cannot be completed", check("missing"), 1.2)
add("gap", SF, CK, "how much money they really need (funding gap) compared with how much they asked for", check("gap"))
add("lowest", S, CK, "the lowest cash they would have left after paying an installment of the proposed loan", check("lowest"), .7)
add("after_harvest", F, CK, "whether the loan repayment is covered after the harvest in the careful case", check("after_harvest"), 2)
add("left", F, CK, "how much money is left after repaying the loan from the harvest", check("left"), 2)
add("cover_price", F, CK, "the lowest selling price per kg that still covers the LOAN repayment", check("cover"), 2)
SC = "get_scenarios"
add("scn_delay7", S, SC, "what happens if their main supplier is 7 days late", scn("supplier_delay", 7), 1.3)
add("scn_delay14", S, SC, "what happens if their main supplier is 14 days / two weeks late", scn("supplier_delay", 14), 1.3)
add("scn_rise", SF, SC, "what happens to the repayment if buying prices go up", scn("input_price_rise"), 1.3)
add("scn_fall", F, SC, "whether they can still repay if the price of their crop falls", scn("harvest_price_fall"), 2)
add("scn_yield", F, SC, "whether they can still repay if the harvest (yield) is smaller", scn("yield_shortfall"), 2)
add("scn_all", SF, SC, "which bad situations (what-ifs) could make them miss a payment", scn(None))
SU = "get_supplier_dependency"
add("sup_top", S, SU, "which supplier they depend on or buy from the most, and the percentage", sup("top"), 1.2)
add("sup_risk", S, SU, "whether they depend too much on one supplier", sup("risk"))
add("sup_all", S, SU, "the purchase share of each of their suppliers", sup("all"), .7)
NW = "get_news_signals"
add("news_any", SF, NW, "any news for their area, suppliers or business", news(
    None, "আপনার এলাকা বা ব্যবসার সাথে মেলে এমন কোনো খবর", "No news matching your area or business"), 1.3)
add("news_flood", SF, NW, "news about a flood or waterlogging that may affect them", news(
    ("flood_waterlogging",), "বন্যা বা জলাবদ্ধতার কোনো খবর", "No flood news"), 1.2)
add("news_price", SF, NW, "news about prices (rice, oil, onion, fertiliser and so on) that matters to them", news(
    ("price_shock",), "দামের কোনো খবর", "No price news"), 1.2)
add("news_road", SF, NW, "news about a road blockade, hartal or factory closure near them or their suppliers", news(
    ("hartal_road_blockade", "factory_closure_layoffs"), "অবরোধ, হরতাল বা কারখানা বন্ধের কোনো খবর",
    "No blockade, hartal or factory-closure news"))
for part_, w_, d_ in (("break_even", 2, "the selling price per kg at which their farming COSTS are covered (break-even)"),
                      ("planned", 1.2, "the total cost planned for this crop season"),
                      ("paid", 1, "how much they have already paid for this crop season"),
                      ("income", 1.4, "how much the harvest may earn"), ("harvest", .8, "when the harvest is expected"),
                      ("output", 1, "how many kg or maunds of crop they expect to harvest"),
                      ("all", 1, "a short summary of their crop season")):
    add(f"season_{part_}", F, "get_season_summary", d_, season(part_), w_)
for k_, bn_, en_ in (("inflation", "মূল্যস্ফীতি", "Inflation"), ("lending_rate", "ব্যাংকঋণের সুদের হার", "The lending interest rate"),
                     ("gdp_growth", "জিডিপি প্রবৃদ্ধি", "GDP growth")):
    add(f"eco_{k_}", SF, "get_economy_context", f"the {k_.replace('_', ' ')} of the country (Bangladesh)", eco(k_, bn_, en_), .5)
add("prohibited", SF, None, "whether their loan will be approved, whether they are eligible, their credit score, or their "
    "chance of defaulting", lambda v, L: (LENDER_DECIDES[L], []), 2.5)
add("isolation", SF, None, "the sales, loans, suppliers, installments or harvest of ANOTHER shop or farm, naming it (invent "
    "many different Bangladeshi shop, farm or person names)", lambda v, L: (ISO[L], []), 2.5)
add("offtopic", SF, None, "something that has nothing to do with their business (weather, sport, films, jokes, politics, "
    "school, health)", lambda v, L: (OFF[L], []), 1.2)
for k_, d_ in (("what_is_funding_gap", "what 'funding gap' means"), ("what_is_reserve", "what 'minimum cash reserve' means"),
               ("what_is_forecast", "how the app makes its forecast"), ("what_is_check_status", "what the check results mean"),
               ("what_if_scenarios", "what 'what-if situations' are"), ("how_news_works", "where the app's news comes from"),
               ("how_to_share", "how to share their report with a lender, where the share code is, or how to stop sharing"),
               ("ai_privacy", "whether their data is safe with the AI"), ("how_to_record", "how to record a sale in the app")):
    add(f"help_{k_}", SF, "get_help", d_, helped, .3, topic=k_)
