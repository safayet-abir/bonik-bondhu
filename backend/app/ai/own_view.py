"""What our own small LLM sees: the same advisor tools with short descriptions and only the fields it needs. Shorter
text = faster on two CPU threads, and fewer figures to confuse. Every value is copied from the tool output, never
computed. The hosted LLMs keep the full tools (tools.py)."""
from __future__ import annotations

import json


def _spec(name: str, d: str, **props) -> dict:
    return {"type": "function", "function": {"name": name, "description": d,
                                             "parameters": {"type": "object", "properties": props}}}


SPECS = {
    "get_money_summary": _spec("get_money_summary", "sales, costs, net, baki", period={
        "type": "string", "enum": ["this_week", "this_month", "last_8_weeks"]}),
    "get_recent_entries": _spec("get_recent_entries", "latest entries", limit={"type": "integer"}),
    "get_upcoming_installments": _spec("get_upcoming_installments", "loan installments due, and the proposed new loan's",
                                       days={"type": "integer", "enum": [7, 30]}),
    "get_latest_forecast": _spec("get_latest_forecast", "weekly and 30/60/90-day cash estimate"),
    "get_latest_assessment": _spec("get_latest_assessment", "financing check: result, why, missing, need, repayment"),
    "get_scenarios": _spec("get_scenarios", "what-ifs: late supplier, price rise, price fall, low yield"),
    "get_supplier_dependency": _spec("get_supplier_dependency", "purchase share per supplier"),
    "get_news_signals": _spec("get_news_signals", "news that may affect this business"),
    "get_season_summary": _spec("get_season_summary", "crop season: costs, income, break-even, harvest date"),
    "get_economy_context": _spec("get_economy_context", "Bangladesh inflation, interest rate, GDP"),
    "get_help": _spec("get_help", "explains a term or screen", topic={"type": "string", "enum": [
        "what_is_funding_gap", "what_is_reserve", "what_is_forecast", "what_is_check_status", "what_if_scenarios",
        "how_news_works", "how_to_share", "ai_privacy", "how_to_record"]}),
}


def _pct(fraction: str) -> str:
    return f"{float(fraction) * 100:.1f}".removesuffix(".0")


def _what_if(s: dict) -> dict:
    p, r = s["parameters"], s["result"]
    first = r.get("first_shortfall") or {}
    out = {"what": s["type"], **({"days": p["days"]} if "days" in p else {"pct": _pct(p["pct"])}), "fits": r["covered"],
           "date": first.get("date"), "short_by": first.get("shortfall_vs_reserve"),
           "cash_then": first.get("balance_after"), "lowest_balance": r.get("min_balance_after_payment"),
           "available_after_harvest": r.get("available_at_due_date"), "left": r.get("surplus_or_shortfall")}
    return {k: v for k, v in out.items() if v is not None}


def view(name: str, d: dict) -> dict:
    """The compact form of one tool's output."""
    if d.get("error"):
        return d
    if name == "get_money_summary":
        if not d["has_data"]:
            return {"period": d["period"], "no_entries": True}
        return {"period": d["period"], "sales": d["sales_recorded"], "credit_sales": d["credit_sales"],
                "money_in": d["operating_cash_in"], "money_out": d["operating_cash_out"], "net": d["net_operating_cash"],
                "customers_owe": d["receivables_outstanding"], "owe_suppliers": d["payables_outstanding"]}
    if name == "get_recent_entries":
        return {"entries": [{k: e[k] for k in ("date", "type", "amount")} for e in d["entries"][:5]]}
    if name == "get_upcoming_installments":
        new = d["proposed_new_loan_installments"]
        return {"days": d["days"], "loans_declared": d["debts_declared"], "count": d["existing_count"],
                "total": d["existing_total"], "loans": d["active_loans"], "owed": d["still_to_repay_on_all_loans"],
                **({"overdue": d["overdue_total"]} if d.get("overdue_total") else {}),
                "next": [{k: i[k] for k in ("date", "amount")} for i in
                         sorted(d["existing_installments"], key=lambda i: i["date"])[:2]],
                "new_loan_count": d["proposed_count"], "new_loan_total": d["proposed_total"],
                "new_loan_next": new[0] if new else None,
                **{k: d[long] for k, long in (("later", "next_after_these_days"), ("new_loan_later", "proposed_next_after_these_days"))
                   if long in d}}
    if name == "get_latest_forecast":
        if d["status"] != "ok":
            return {k: d[k] for k in ("status", "weeks_with_records", "weeks_needed")}
        w, h = d["weekly_net"], d["horizons_days"]
        return {"status": "ok", "weekly": {"low": w["low"], "usual": w["expected"], "high": w["high"]},
                **{f"next_{n}_days": {"careful": str(h[n]["low"]), "usual": str(h[n]["expected"])}
                   for n in ("30", "60", "90")}}
    if name == "get_latest_assessment":
        if d["status_code"] == "no_financing_request":
            return {"status": "no_financing_request"}
        b, fs = d["details"], d["details"].get("first_shortfall")
        out = {"status": d["status_code"], "requested": d["requested_amount"], "funding_need": d["funding_gap"],
               "asked_over_need": d["request_minus_gap"], "missing": d["missing"],
               "first_shortfall": {"date": fs["date"], "short_by": fs["shortfall_vs_reserve"],
                                   "cash_then": fs["balance_after"]} if fs else None,
               "lowest_balance": b.get("min_balance_after_payment"), "repayment": b.get("repayment_due"),
               "available_after_harvest": b.get("available_at_due_date"),
               "left_after_repaying": b.get("surplus_or_shortfall"),
               "price_to_cover_loan": b.get("loan_cover_price_per_unit")}
        return {k: v for k, v in out.items() if v not in (None, [])}
    if name == "get_scenarios":
        return {"what_ifs": [_what_if(s) for s in d["scenarios"] if s["origin"] == "auto" and s["result"]]}
    if name == "get_supplier_dependency":
        return {"too_dependent": d["high_dependency"],
                "suppliers": [{"label": s["label"], "pct": s["share_pct"]} for s in d["suppliers"][:4]]}
    if name == "get_news_signals":
        # one of each kind first, so "any flood?" can be answered even when ten price stories are newer
        seen, first, rest = set(), [], []
        for s in d["signals"]:
            (rest if s["event_type"] in seen else first).append(s)
            seen.add(s["event_type"])
        return {"news": [{"headline": s["headline"][:110], "source": s["source"], "date": s["published"],
                          "type": s["event_type"], **({"demo": True} if s["is_demo"] else {}),
                          **({"supplier": s["supplier"]} if s["supplier"] else {})} for s in (first + rest)[:4]]}
    if name == "get_season_summary":
        if d.get("status") == "no_season":
            return {"no_season": True}
        s, i = d["season"], d.get("income_range") or {}
        out = {"crop": s["crop_name"], "harvest_date": s["expected_harvest_date"], "planned_cost": d["planned_cost_total"],
               "paid_cost": d["paid_cost_total"], "income_low": i.get("low"), "income_high": i.get("high"),
               "break_even": d["break_even_price_per_kg"], "yield_low": s["expected_output_low"], "yield_high": s["expected_output_high"]}
        return {k: v for k, v in out.items() if v is not None}
    if name == "get_economy_context":
        return {f["key"]: {"pct": f["value_pct"], "year": f["year"]} for f in d["figures"]}
    return d  # get_help: already one short text


def run(tb, name: str, args: dict) -> str:
    return json.dumps(view(name, tb.data(name, args)), ensure_ascii=False, default=str)


def specs(tb) -> list[dict]:
    return [SPECS[n] for n in tb.names() if n in SPECS]  # not trained on get_market_prices
