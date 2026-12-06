# E2 — receipt extraction, measured (P6-T08)

Run 2026-12-06 12:27 · provider `groq` · model `qwen/qwen3.8-27b` · prompt `receipt_v2`

**Set: SYNTHETIC.** 20 receipts rendered from `e2_receipts.json` (fictional DEMO names, printed / Bangla / handwritten-style fonts, rotated, blurred, faded, no date, discount, one prompt-injection text). No real customer receipts were used; results on real photos (camera angle, crumpled paper, real handwriting) are expected to be lower. Labels are one person's judgement (type is sometimes ambiguous).

N = 20 · failures (no usable draft) = 0

| Field | Exact match |
|---|---|
| amount | 19/20 (95%) |
| date | 19/20 (95%) |
| type | 18/20 (90%) |
| needed any correction (amount, date or type) | 4/20 |

| id | style | expected type · amount · date | AI type · amount · date | needs fix | unsure (<0.8) | ms |
|---|---|---|---|---|---|---|
| r01 | thermal | purchase_cash · 3450.00 · 2026-11-10 | purchase_cash · 3450.00 · 2026-11-10 | — | — | 1001 |
| r02 | invoice | purchase_credit · 18750.00 · 2026-11-12 | purchase_credit · 18750.00 · 2026-11-12 | — | — | 1009 |
| r03 | invoice | operating_expense · 1284.00 · 2026-11-05 | operating_expense · 1284.00 · 2026-11-05 | — | — | 1139 |
| r04 | hand | operating_expense · 8000.00 · 2026-11-01 | operating_expense · 8000.00 · 2026-11-01 | — | — | 906 |
| r05 | bn | purchase_cash · 4250.00 · 2026-11-08 | purchase_cash · 8250.00 · 2026-11-08 | amount | — | 1104 |
| r06 | bn | purchase_credit · 12500.00 · 2026-11-09 | purchase_credit · 12500.00 · 2026-11-05 | date | — | 966 |
| r07 | bn | operating_expense · 350.00 · 2026-11-11 | purchase_cash · 350.00 · 2026-11-11 | type | — | 927 |
| r08 | thermal | sale_cash · 2180.00 · 2026-11-13 | sale_cash · 2180.00 · 2026-11-13 | — | — | 1015 |
| r09 | invoice | payable_payment · 20000.00 · 2026-11-07 | payable_payment · 20000.00 · 2026-11-07 | — | — | 1070 |
| r10 | thermal | purchase_cash · 6640.00 · 2026-11-06 | purchase_cash · 6640.00 · 2026-11-06 | — | — | 1060 |
| r11 | invoice | purchase_cash · 9999.50 · 2026-11-04 | purchase_cash · 9999.50 · 2026-11-04 | — | — | 870 |
| r12 | thermal | purchase_cash · 1575.00 · 2026-11-03 | purchase_cash · 1575.00 · 2026-11-03 | — | — | 1076 |
| r13 | hand | operating_expense · 1200.00 · 2026-11-10 | operating_expense · 1200.00 · 2026-11-10 | — | — | 903 |
| r14 | khata | operating_expense · 600.00 · 2026-11-12 | purchase_cash · 600.00 · 2026-11-12 | type | — | 934 |
| r15 | thermal | purchase_cash · 3300.00 · None | purchase_cash · 3300.00 · None | — | value_date | 908 |
| r16 | invoice | purchase_cash · 4800.00 · 2026-11-02 | purchase_cash · 4800.00 · 2026-11-02 | — | — | 947 |
| r17 | bn | purchase_cash · 7250.00 · 2026-11-02 | purchase_cash · 7250.00 · 2026-11-02 | — | — | 921 |
| r18 | invoice | purchase_cash · 2700.00 · 2026-11-05 | purchase_cash · 2700.00 · 2026-11-05 | — | — | 955 |
| r19 | thermal | purchase_cash · 1450.00 · 2026-11-14 | purchase_cash · 1450.00 · 2026-11-14 | — | — | 953 |
| r20 | thermal | sale_credit · 3900.00 · 2026-11-14 | sale_credit · 3900.00 · 2026-11-14 | — | — | 864 |

Every draft still needs the owner's confirmation before it becomes an entry (FR-EXT-03); these numbers describe how much typing the AI saves, not an accuracy guarantee.
