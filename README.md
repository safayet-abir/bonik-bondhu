# Bonik Bondhu (বণিক বন্ধু)

**Loans that move with your money.** A Bangla-first web app for shop owners and farmers in Bangladesh. They write down
their money on a cheap phone, test whether a loan's installments fit their own cash *before* they borrow, and show a
lender only what they choose.

**Live app: <https://bonik-bondhu.onrender.com>** (free hosting: after a quiet spell the first page takes about a minute)

[![CI](https://github.com/safayet-abir/bonik-bondhu/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/safayet-abir/bonik-bondhu/actions/workflows/ci.yml)

![Owner app: the shop's day, the loan check, and a question typed in Bangla with Latin letters](docs/images/owner.webp)

> **Bonik Bondhu never lends, approves or scores anyone. The lender decides.**

## The problem, and what we do about it

A grocer in Savar buys stock every week and sells partly on credit. A rice farmer spends for five months and is paid once.
A loan with the wrong dates hurts both, and the lender cannot see why, because the records are in a notebook or nowhere.

1. **Write it down.** Twelve kinds of entries, by hand or from a receipt photo that the owner checks.
2. **Test the loan.** The app walks through every installment date in the *careful* case and shows the first day the cash
   would run short. For a farmer it uses the harvest date, a low yield and a low price.
3. **See what could go wrong.** A late supplier, a price rise, a poor harvest, local news. These are "what if" only.
4. **Share with consent.** The owner picks the sections and the number of days. The lender sees a fixed copy with a
   SHA-256 fingerprint, asks questions and records their own decision. The owner can stop it at any time.

![Lender's view: a shared copy of one case, what to look at first, and the lender's own review](docs/images/lender.webp)

## What makes it different

| | |
|---|---|
| **AI reads, code calculates, people decide** | No AI model ever works out a taka figure or the result of the check. Every number comes from tested code |
| **Five small models we trained ourselves** | One understands the owner's question (Bangla, English or "ei mashe koto bikri holo?"), one sorts local news, three set the size of a "what if". They run inside the app, on a free server, with no GPU. [How we made and tested them](docs/07_Submission/OWN_MODELS.md) |
| **It works with outside AI switched off** | Typing entries, the check, sharing and most questions need no outside service |
| **Made for people who read little** | Twenty silent clips of 8 to 15 seconds at the bottom of the pages show where to tap |
| **It says "I don't know"** | Too few records gives "more information needed", never a guess |

## For judges: where to look

| To check | Open |
|---|---|
| What is real, what is simulated, what is not built | [Honesty table](docs/06_Handoff/HACKATHON_DEMO_AND_HANDOFF.md#2-what-is-real-what-is-simulated-what-is-not-built) |
| The money rules | [`backend/app/engine/`](backend/app/engine) and the independent [reference calculation](docs/05_Development/reference_calculations.py) it must match |
| Our own AI: data, tests, and the models we did *not* ship | [OWN_MODELS.md](docs/07_Submission/OWN_MODELS.md), [`ml/`](ml) |
| Security and privacy | [SECURITY.md](SECURITY.md), [`backend/tests/security/`](backend/tests/security) |
| Tests | [`backend/tests/`](backend/tests) and [`frontend/e2e/`](frontend/e2e) |
| Why each decision was made | [Decision register](docs/06_Handoff/DECISIONS_ASSUMPTIONS_AND_BACKLOG.md) |
| All documents | [docs/README.md](docs/README.md) |

You can register and try everything with your own made-up shop or farm. The ready-made demo accounts are fictional and
marked DEMO; the team gives their password privately.

## How it is built

```mermaid
flowchart LR
  P["Owner's phone<br/>React, Bangla / English"] --> A
  L["Lender's computer"] --> A
  subgraph A["One container · FastAPI"]
    API["API<br/>login, ownership, consent"] --> S[Services]
    S --> E["Engine<br/>pure functions, exact decimals"]
    S --> M["Our own small models"]
  end
  S --> D[("PostgreSQL")]
  S -. "only with the owner's OK, or when our model is unsure" .-> X["Hosted AI<br/>Groq → NVIDIA → Gemini"]
  S -. "once a day" .-> N["News search, government market prices"]
```

React 19 + TypeScript + Vite + Tailwind · Python + FastAPI + SQLAlchemy · PostgreSQL 16 · Docker · GitHub Actions.

```
backend/    app/engine    money rules: pure functions, no database, no AI
            app/services  what the app does; every query is bound to the owner's business
            app/ai        our question reader, the hosted-AI adapter and the number check
            app/api       HTTP routes · app/models  tables · migrations/  Alembic
            tests/        unit, API, security, database and AI tests
frontend/   src/          the app · e2e/  browser walkthroughs · public/howto  the clips
ml/         how each of our models was trained, with its data and reports
data/news/  news checked by hand, with source links
docs/       product, design, technical, security, decisions; docs/archive = old working notes
```

## What we checked, and the limits

- **629 backend tests** and browser walkthroughs on phone and desktop sizes. Four worked examples must match the
  reference calculation to the paisa. GitHub Actions runs the backend tests, the build and the Docker image on every push.
- **Many people at once** (14 December 2026). 200 on a development computer: every request answered, 271 MB of memory;
  before that day's fixes, 100 people took 1,090 MB and 70 could not log in. 100 on the same computer held down to a
  tenth of one processor core and 512 MB, about what the free host gives: every request answered, but half of them waited
  36 seconds or more to log in. A bigger host removes the wait; nothing in the code has to change.
- **Not yet done:** no test with real owners or lenders. The forecast has not been compared with real Bangladeshi
  businesses. There is no link to the credit bureau (CIB). Repayment terms are the owner's own proposal, not an offer.
  News and market prices are shown as published, with their date; we do not check them.

## Run it yourself

You need Python 3.11+, Node 20+ and PostgreSQL 16 (or Docker).

```bash
docker compose up -d db                   # or your own PostgreSQL, see below
cd backend
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                      # set SECRET_SALT; LLM_PROVIDER=none needs no AI key
alembic upgrade head
DEMO_PASSWORD=choose-one python -m app.cli seed-demo     # optional: the fictional demo people
uvicorn app.main:create_app --factory --reload --port 8000

cd ../frontend                            # in a second terminal
npm install && npm run dev                # http://localhost:5173
```

<details><summary>Own PostgreSQL, tests, browser walkthroughs, admin commands</summary>

```sql
CREATE ROLE bb LOGIN PASSWORD 'bb';
CREATE DATABASE bonik_bondhu      OWNER bb ENCODING 'UTF8' TEMPLATE template0;
CREATE DATABASE bonik_bondhu_test OWNER bb ENCODING 'UTF8' TEMPLATE template0;
```

```bash
cd backend && python -m pytest            # needs TEST_DATABASE_URL; that database is wiped
cd frontend && npm run check:i18n && npm run build
python scripts/check_dist_secrets.py frontend/dist

# Browser walkthroughs (Microsoft Edge). Build the frontend and start the backend on :8000 first.
cd frontend && node e2e/p1-slice.mjs http://localhost:8000 e2e-shots
# The others need DEMO_PASSWORD and fresh demo data: python -m app.cli reset-demo
cd frontend && node e2e/p5-walkthrough.mjs http://localhost:8000 e2e-shots-p5

cd backend
python -m app.cli create-lender --org "DEMO Bank Ltd (fictional)" --org-type bank \
    --name "Nasrin Officer (DEMO)" --phone 01900000101 --email l1.nasrin@demo.invalid --demo
python -m app.cli reset-password --phone 01712345678      # after checking who is asking
python -m app.cli import-news ../data/news/curated_news.csv
```

Windows: if SQLAlchemy fails with *"An Application Control policy has blocked this file"*, see the note in
`backend/requirements.txt`. Deployment: [DEPLOY.md](docs/06_Handoff/DEPLOY.md).
</details>

Made for the International AI Builders Congress 2026. Photo credits: [CREDITS.md](frontend/public/photos/CREDITS.md).
