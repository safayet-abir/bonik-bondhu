# Design S intent model — validation (SUG-73, B5b)

tf-idf + logistic regression; train 12693 questions, validation 3162 (other profiles + validation-only wordings). Labels: 23 tool-call sets.

Exact tool calls (names + arguments): **0.970** · tool names only: **0.978**

Most common misses (gold → predicted):

- 17× `[["get_money_summary", {"period": "this_week"}]]` → `[["get_latest_forecast", {}]]`
- 16× `[["get_money_summary", {"period": "this_month"}]]` → `[["get_money_summary", {"period": "this_week"}]]`
- 13× `[["get_scenarios", {}]]` → `[["get_latest_assessment", {}]]`
- 13× `[["get_latest_assessment", {}]]` → `[["get_latest_forecast", {}]]`
- 12× `[["get_scenarios", {}]]` → `[["get_upcoming_installments", {"days": 7}]]`
- 11× `[["get_money_summary", {"period": "this_month"}]]` → `[["get_money_summary", {"period": "last_8_weeks"}]]`
- 10× `[["get_recent_entries", {"limit": 5}]]` → `[]`
- 4× `[["get_latest_forecast", {}]]` → `[["get_money_summary", {"period": "this_week"}]]`
