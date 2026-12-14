# Security

Bonik Bondhu holds people's money records, so privacy comes before features. This is a working prototype: it has had our
own tests and a source review, **not** an independent security audit. Please use made-up data.

**Found a problem?** Use *Security → Report a vulnerability* on this repository, or contact the team privately. Please do
not open a public issue, and do not test on other people's accounts.

## What protects the data

| Risk | Protection | Code · test |
|---|---|---|
| One owner reads another's records | Every query is bound to the signed-in owner's business; someone else's answers "not found". A test walks through all routes and fails if one has no guard | `core/deps.py` · `test_sec_p7_routes.py` |
| A lender sees too much | Only a fixed copy of the sections the owner approved, for 7, 14 or 30 days. Supplier names become "Supplier 1, 2, 3". The owner can stop it; every read is logged | `services/snapshot_service.py` · `test_consent_p5.py` |
| Stolen passwords or sessions | Argon2id hashes; the database keeps only a hash of the session token; HttpOnly, Secure, SameSite cookie | `core/security.py` · `test_auth.py` |
| Password guessing | Five wrong tries lock an account for 15 minutes (shared DEMO accounts excepted); 30 wrong tries lock out an address for 10 minutes | `core/rate_limit.py` · `test_sec_crowd.py` |
| Forged requests and scripts | Required request header, strict content security policy, no framing, HSTS | `core/middleware.py` · `test_sec_p1.py` |
| Harmful uploads | JPEG and PNG only, checked by content, drawn again without hidden data, never public, deleted once the entry is saved | `services/document_service.py` · `test_ai_p6.py` |
| AI inventing or leaking | Tools are read-only and bound to one business; every number is checked against the records; supplier names and phone numbers are not sent; a photo goes out only if the owner ticks the box | `ai/` · `test_ai_p6.py` |
| Secrets in the code | Keys live only in the host's settings. A search of the whole Git history on 14 December 2026 found none; CI scans the built frontend | `scripts/check_dist_secrets.py` |

Known gaps: phone and email are not verified, there is no self-service password reset, limits are kept in one process, and
there has been no legal review. Full threat list: [SECURITY_AND_PRIVACY.md](docs/04_AI_and_Security/SECURITY_AND_PRIVACY.md).
