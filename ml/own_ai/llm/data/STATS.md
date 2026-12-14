# Own advisor LLM — training data stats

Built 2026-12-08 through the real app API in `bonik_bondhu_ml` (seed 7). Profiles: 300 (60 validation-only). All questions written in `make_data.py` (no LLM paraphrase); every answer made by code from the tool output and passed the app's grounding + forbidden-word checks.

Rows: train 12693 · validation 3162. Answer words: median 19, max 65.

| intent | rows | dropped (grounding/forbidden) |
|---|---|---|
| assessment | 900 | 0 |
| economy | 900 | 0 |
| forecast | 555 | 0 |
| help | 1800 | 0 |
| inst30 | 900 | 0 |
| inst7 | 900 | 0 |
| isolation | 900 | 0 |
| money_8w | 900 | 0 |
| money_month | 900 | 0 |
| money_week | 900 | 0 |
| multi | 900 | 0 |
| news | 900 | 0 |
| offtopic | 900 | 0 |
| prohibited | 900 | 0 |
| recent | 900 | 0 |
| scenarios | 900 | 0 |
| season | 345 | 0 |
| supplier | 555 | 0 |

API calls while building: {'ok': 6631}
