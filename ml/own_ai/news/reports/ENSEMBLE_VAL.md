# Transformer + n-gram mix — validation only

Train ≤ 2026-06-30: 2959; validation Jul–Oct 2026: 399. w = transformer share.

| w | best threshold | validation macro-F1 |
|---|---|---|
| 0.0 | 0.3 | 0.722 |
| 0.25 | 0.3 | 0.750 |
| 0.5 | 0.7 | 0.705 |
| 0.75 | 0.7 | 0.686 |
| 1.0 | 0.7 | 0.638 |

Best: w=0.25, threshold 0.3, macro-F1 0.750 (n-gram alone 0.722, transformer alone 0.638).
