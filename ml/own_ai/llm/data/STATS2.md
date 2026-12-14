# Own advisor LLM — training data v2

Built 2026-12-13 (seed 11): 340 fictional profiles (56 validation-only), 258 real headlines placed at random, 68 things to ask. Question wordings by gpt-oss-120b (Apache-2.0); every answer by code, checked for grounding and forbidden words.

Examples: train 5803 · validation 777.

| asked | train | val | dropped |
|---|---|---|---|
| sales:this_month | 33 | 4 | 0 |
| cost:this_month | 28 | 4 | 0 |
| net:this_month | 33 | 4 | 0 |
| all:this_month | 23 | 3 | 0 |
| sales:this_week | 33 | 4 | 0 |
| cost:this_week | 28 | 4 | 0 |
| net:this_week | 33 | 4 | 0 |
| all:this_week | 23 | 3 | 0 |
| sales:last_8_weeks | 33 | 4 | 0 |
| cost:last_8_weeks | 28 | 4 | 0 |
| net:last_8_weeks | 33 | 4 | 0 |
| all:last_8_weeks | 23 | 3 | 0 |
| baki | 46 | 7 | 0 |
| last_entry | 28 | 4 | 0 |
| entries | 33 | 4 | 0 |
| inst7 | 55 | 7 | 0 |
| inst30 | 46 | 7 | 0 |
| inst_next | 46 | 7 | 0 |
| inst_new | 46 | 7 | 0 |
| fc_week | 55 | 7 | 0 |
| fc_low30 | 33 | 4 | 0 |
| fc_use30 | 28 | 4 | 0 |
| fc_low60 | 33 | 4 | 0 |
| fc_use60 | 28 | 4 | 0 |
| fc_low90 | 33 | 4 | 0 |
| fc_use90 | 28 | 4 | 0 |
| farm_fc | 55 | 7 | 0 |
| status | 60 | 7 | 0 |
| why | 60 | 7 | 0 |
| missing | 55 | 7 | 0 |
| gap | 46 | 7 | 0 |
| lowest | 33 | 4 | 0 |
| after_harvest | 93 | 12 | 0 |
| left | 93 | 12 | 0 |
| cover_price | 93 | 12 | 0 |
| scn_delay7 | 60 | 7 | 0 |
| scn_delay14 | 60 | 7 | 0 |
| scn_rise | 60 | 7 | 0 |
| scn_fall | 93 | 12 | 0 |
| scn_yield | 93 | 12 | 0 |
| scn_all | 46 | 7 | 0 |
| sup_top | 55 | 7 | 0 |
| sup_risk | 46 | 7 | 0 |
| sup_all | 33 | 4 | 0 |
| news_any | 60 | 7 | 0 |
| news_flood | 55 | 7 | 0 |
| news_price | 55 | 7 | 0 |
| news_road | 46 | 7 | 0 |
| season_break_even | 93 | 12 | 0 |
| season_planned | 55 | 7 | 0 |
| season_paid | 46 | 7 | 0 |
| season_income | 64 | 9 | 0 |
| season_harvest | 36 | 4 | 0 |
| season_all | 46 | 7 | 0 |
| eco_inflation | 23 | 3 | 0 |
| eco_lending_rate | 23 | 3 | 0 |
| eco_gdp_growth | 23 | 3 | 0 |
| prohibited | 114 | 14 | 0 |
| isolation | 114 | 14 | 0 |
| offtopic | 55 | 7 | 0 |
| help_what_is_funding_gap | 14 | 3 | 0 |
| help_what_is_reserve | 14 | 3 | 0 |
| help_what_is_forecast | 14 | 3 | 0 |
| help_what_is_check_status | 14 | 3 | 0 |
| help_what_if_scenarios | 14 | 3 | 0 |
| help_how_news_works | 14 | 3 | 0 |
| help_ai_privacy | 14 | 3 | 0 |
| help_how_to_record | 14 | 3 | 0 |

API calls: {'ok': 7462}
