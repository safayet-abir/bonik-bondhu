# Bonik Bondhu (বণিক বন্ধু)

*Loans that move with your money.* A mobile-first, bilingual web app that helps Bangladeshi
shop owners and crop farmers record money correctly, see a forecast, test whether a proposed
repayment fits their cash, and share a consent-scoped case with a lender officer.
**Bonik Bondhu never lends, approves or scores — the lender decides.**

The full development blueprint is in [`docs/`](docs/README.md). Start there.

## What works today (14 December 2026)

Live: <https://bonik-bondhu.onrender.com> (free hosting; the first page can take a minute to wake up). Every demo person,
shop and lender is fictional and marked DEMO.

| For | What they can do |
|---|---|
| **Shop owner** | Record 12 kinds of entries (by hand or from a receipt photo they check), see money in and out, a cash forecast, loans, suppliers and how much depends on each |
| **Farmer** | Plan a crop season, see costs, break-even price and expected income, and the government's daily market prices next to their own planned price |
| **Both** | Describe a loan need, test the repayment against their own cash, see "what if" (late supplier, price change, poor harvest, local news), ask questions in Bangla, English or Bangla in Latin letters, and choose exactly what a lender sees, for how long |
| **Lender officer** | Ask for access, read only what the owner approved, try other terms on that copy, ask questions, record their own decision, agree a meeting and print one page for their committee |

**The result of the Check comes from tested code, never from AI.** There are three results: information missing, payments do
not fit in the careful case, or ready for a lender to review.

**Five small models we trained ourselves** run inside the app: one understands the owner's question (code then writes the
answer), one sorts local news, and three set the size of a "what if". The models that did not pass our own marks were not
shipped. Numbers, tests and limits: [`docs/07_Submission/OWN_MODELS.md`](docs/07_Submission/OWN_MODELS.md).
The app also works with every outside AI service switched off.

**Checks:** about 600 backend tests, 19 browser walkthroughs on phone and desktop sizes, golden numbers for four worked
examples, and security tests for access, consent and privacy. What is real and what is simulated:
[`docs/06_Handoff/HACKATHON_DEMO_AND_HANDOFF.md`](docs/06_Handoff/HACKATHON_DEMO_AND_HANDOFF.md).

**Known limits:** not yet tested with real owners or lenders; the forecast has not been checked against real Bangladeshi
businesses; repayment terms are the owner's own proposal; no link to the credit bureau (CIB); news and government prices
are shown as published, with their date, and are not checked by us.

## Stack

React + Vite + Tailwind + TypeScript · Python FastAPI (modular monolith) · PostgreSQL 16 ·
our own small models in plain Python · outside LLMs behind one OpenAI-compatible adapter, tried in turn (Groq → NVIDIA
NIM → Gemini), for receipt photos and for questions our own model is unsure of. `LLM_PROVIDER=none` turns them off.

## Local setup

**1. Database** — either Docker:

```bash
docker compose up -d db
```

or a native PostgreSQL 16 install, then as the `postgres` superuser:

```sql
CREATE ROLE bb LOGIN PASSWORD 'bb';
CREATE DATABASE bonik_bondhu      OWNER bb ENCODING 'UTF8' TEMPLATE template0;
CREATE DATABASE bonik_bondhu_test OWNER bb ENCODING 'UTF8' TEMPLATE template0;
```

**2. Backend** (Python 3.11+)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows   (Linux/macOS: . .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env              # set SECRET_SALT; LLM_PROVIDER=none is fine
alembic upgrade head
uvicorn app.main:create_app --factory --reload --port 8000
```

Windows only: if importing SQLAlchemy fails with *"An Application Control policy has blocked
this file"*, install the pure-Python wheel (see the note in `backend/requirements.txt`).

**3. Frontend** (Node 20+)

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173 (proxies /api to :8000)
```

**4. Tests**

```bash
cd backend && python -m pytest    # needs TEST_DATABASE_URL in .env (that DB is wiped by tests)
cd frontend && npm run check:i18n && npm run build
python scripts/check_dist_secrets.py frontend/dist
```

Health check: `GET http://localhost:8000/api/v1/health` → `{"status":"ok","db":"ok","llm":"disabled"}`.

**5. Browser E2E (optional, Windows with Microsoft Edge)** — build the frontend, start the
backend on :8000 (it serves `frontend/dist`), then:

```bash
cd frontend && node e2e/p1-slice.mjs http://localhost:8000 e2e-shots [lenderPhone] [lenderPassword]
cd frontend && node e2e/p2-walkthrough.mjs http://localhost:8000 e2e-shots-p2   # shop + farm
# P3/P4 use the DEMO seed: run `python -m app.cli reset-demo` first; password from DEMO_PASSWORD
cd frontend && node e2e/p3-walkthrough.mjs http://localhost:8000 e2e-shots-p3
cd frontend && node e2e/p4-walkthrough.mjs http://localhost:8000 e2e-shots-p4
cd frontend && node e2e/p5-walkthrough.mjs http://localhost:8000 e2e-shots-p5   # owner + lender (E2E-3)
cd frontend && node e2e/p6-walkthrough.mjs http://localhost:8000 e2e-shots-p6   # AI features with LLM_PROVIDER=none
cd frontend && node e2e/own-reader.mjs http://localhost:8000 e2e-shots-reader   # our own AI in the advisor
```

## Admin CLI

```bash
cd backend
python -m app.cli create-lender --org "DEMO Bank Ltd (fictional)" --org-type bank \
    --name "Nasrin Officer (DEMO)" --phone 01900000101 --email l1.nasrin@demo.invalid --demo
python -m app.cli reset-password --phone 01712345678     # after an offline identity check
python -m app.cli seed-demo | reset-demo                 # fictional DEMO data (DEMO_PASSWORD)
python -m app.cli import-news ../data/news/curated_news.csv   # curated news (see data/news/README.md)
```

Passwords are typed at a hidden prompt (or read from `BB_NEW_PASSWORD` for scripts).

## Repository layout

```
backend/   FastAPI app (api → services → engine | models | ai), Alembic, tests
  db/      schema.sql + seed_demo.sql (copies of the reviewed files in docs/03_Technical; CI checks they match)
frontend/  React app (owner app mobile-first, lender portal desktop)
data/news/ Curated news CSV (real items with links + rules; imported by the CLI)
docs/      The MVP blueprint (PRD, flows, UI spec, API, schema, plan, tests, decisions)
scripts/   CI helpers
```

## Working rules

Implement one task ID at a time from `docs/05_Development/IMPLEMENTATION_PLAN.md`, use the exact
names from `docs/03_Technical/DATABASE_SCHEMA.md` and `API_SPECIFICATION.md`, and make the related
tests in `docs/05_Development/TESTING_AND_ACCEPTANCE.md` pass before moving on.
