# Test report (14 December 2026)

What we checked, what passed, and what did not. The numbers are from our own runs.

## Result in short

| Area | Result |
|---|---|
| Backend tests | 629. GitHub runs them again on every push |
| Money rules | Four worked examples (two shops, one tailor, one rice farm) match a separate calculation to the paisa |
| Browser walkthroughs | Owner, farmer, lender, sharing, questions and market prices pass |
| Sharing on the live site | Request, approve, read, ask, decide and stop: pass |
| How-to clips on the live site | 20 of 20 play to the end, each under 15 seconds |
| Security | Another owner's data, a lender without consent, a stopped or expired consent, wrong passwords and bad files are all refused in tests |

## Our own AI

| Model | Result |
|---|---|
| Question reader (Bangla, English, Bangla in Latin letters) | Answered 112 of 135 new questions by itself; 104 of those 112 were right. It passes the rest on |
| Choosing the question with a small hosted model | Of 20 hard questions: 17 right, 3 "not sure", 0 wrong |
| News sorter, on a week it had not seen | Found 63 of 77 events; 11 false alarms in 563 other headlines |
| Receipt photos, hosted AI (20 made-up receipts) | 19 of 20 amounts right. Not yet measured on real, crumpled receipts |

More: [our own models](OWN_MODELS.md).

## Many people at once

| Test | Result |
|---|---|
| 200 people, our computer | 0 errors, 271 MB of memory |
| 100 people, computer held to the size of a free server | 0 errors, but half waited 36 seconds or more to log in |
| 20 people, live site | 0 errors, half logged in within 5.5 seconds |

## What did not work

- **Our own larger language models** (two sizes) were trained and tested but not good enough, so the app does not use them.
- **100 people from one address on the live site:** most were stopped by the host's protection and the free server
  restarted. We fixed the health check and made the pages lighter, but have not repeated 100 on the live site.
- **One loan check on the live site** did not open within 30 seconds. The same test passed when it was run again; we did
  not find the cause.
- **Not tested with real owners or lenders yet.** The forecast has not been compared with real businesses.
