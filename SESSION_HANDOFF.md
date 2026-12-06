# SESSION HANDOFF — Bonik Bondhu (written 16 Nov 2026)

Recovered from the exported P6/P7 transcript (`%USERPROFILE%\Documents\BonikBondhu_P6_Full_Transcript.txt`,
438k chars; kept OUTSIDE git on purpose) and checked against the repository. The transcript starts at
"P5 done"; anything earlier comes from `../.claude/CLAUDE.md` (project memory) and the blueprint in `docs/`.
No API keys, passwords or connection strings are in this file (none were found in the transcript either).

Source-of-truth order: blueprint docs in `docs/` (Master Prompt §23 > S1 Team Plan > other docs) →
`docs/06_Handoff/DECISIONS_ASSUMPTIONS_AND_BACKLOG.md` (DEC/SUG register) → `../.claude/CLAUDE.md` (map/state) → this file.

---

## 1. Verified repository state (16 Nov 2026)

| Fact | Value (checked) |
|---|---|
| Repo | `d:\Bonik_Bondhu(Main)\bonik-bondhu` |
| Current branch | `feature/p7`, working tree clean before this file was added |
| HEAD | `8f51f87` docs: SUG-52 receipt data only, SUG-53 warning colour |
| Pushed | `origin/feature/p7` = `8f51f87` (in sync). `origin/main` = P2 merge `23fa67e` (PR #1). feature/p3..p6 local only |
| Commits since P5 | `67ecdc8` pre-P6 fixes · `cefd4e5` P6 · `c30e439` live-provider fixes · `5e9f530` P6-T08 E2/E10 · `7d413f5` P7 · `3f82b60` + `8f51f87` SUG-52/53 |
| Backend tests | **248 passed** (`.\.venv\Scripts\python.exe -m pytest -q` from `backend/`, run 16 Nov) |
| Exist | `render.yaml`, `docs/06_Handoff/{DEPLOY.md,P7_STATUS.md,review/README.md,review/bn_review.csv}`, `backend/tests/ai/reports/{E2,E10}_report.md`, `backend/app/news_feed.py` |
| Does NOT exist yet | `backend/neon.env.local` (gitignored — check passes; user must create it) |
| Not verified | GitHub CI result after the push (`gh` CLI not installed); Render deploy (not started); browser E2E not re-run this session |

## 2. Hard rules (do not break)

- Bonik Bondhu **never lends, approves, scores or computes probability of default; the lender decides.**
- Code calculates every money figure (Decimal, ROUND_HALF_UP, API money = 2-dp strings). **AI never calculates money and never fills prices**; AI output is a draft the owner confirms. Everything works with `LLM_PROVIDER=none`.
- Forbidden words in payloads/advisor/UI: approved, eligible, credit score, probability of default (+ guaranteed, Bangla equivalents in the advisor check).
- Ownership: `get_owned_profile` → 404 never 403; scenarios never change status (DEC-30); missing info → `insufficient_information`.
- Supplier names never leave the owner: lender snapshot and LLM tools use "Supplier 1/2/3" + whole-word name scrub (SUG-41/46/48).
- Golden numbers D1–D4 / E1 (CLAUDE.md §8) must stay exact.
- Secrets: keys live only in `backend/.env` (gitignored) and the Render dashboard. **Never print, log, paste in chat, or copy keys into any file.** User was told never to send keys in chat.
- Git: commit/push only when asked; never merge to `main` locally — merge via GitHub PR **after deploy passes, and ask the user first**.

## 3. User preferences & decisions in this period

- User writes Bangla/Banglish; reply the same way. Wants slow, careful, verified work ("piche somosa rekhe samne jabo na") — find and fix problems, don't just say "works/doesn't".
- Owner **delegated implementation decisions to Claude**; each is recorded as a SUG row in DECISIONS §2.1. SUG-30..53 all recorded as approved.
- Free providers only for now ("working system with AI features with FREE LLM provider").
- Ponytail (lazy/minimal-change) mode is the default style for this user.
- GateGuard hook (ECC plugin) blocks the first edit/command per file: state the facts asked (callers, effect, user instruction), then retry.

| SUG | What (short) |
|---|---|
| 45 | Daily automatic news: Google News RSS, keyword rules, `curated_by=auto-news-search`, CLI `fetch-news [--dry-run]`, `NEWS_FETCH_HOURS` (0 = off; 24 for demo), never overwrites hand-curated rows, label "collected automatically — not checked by a person" |
| 46 | Whole-word supplier scrub (fixed "QuSupplier 1ty" bug); national farm-input price shock matches crop farms |
| 47 | **6 Dec: three vendors, order `LLM_PROVIDER` first then groq → nvidia → gemini; live sets `LLM_PROVIDER=groq` because Gemini answers 400 `FAILED_PRECONDITION` from the Singapore Render service (works locally with the same key). NVIDIA NIM `NVIDIA_MODEL=nvidia/nemotron-3.5-lightning-30b-a3b`, `NVIDIA_VISION_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b`, sent `chat_template_kwargs.enable_thinking=false` (with thinking on it returned no answer), timeout ≥ 45 s; vision E2 16/20 amounts, 0 failures. Daily cap counts one owner action (distinct created_at); provider failures log status + vendor error category.** One httpx OpenAI-compatible adapter: Gemini primary, Groq fallback for **every** feature (6 Dec: receipt photos → `GROQ_VISION_MODEL=qwen/qwen3.8-27b`, E2 19/20 amounts, report `tests/ai/reports/E2_groq_report.md`; a provider whose answer is unreadable also falls through; provider HTTP status logged as `ai provider failed`, never body/key); `LLM_MODEL`/`LLM_VISION_MODEL` = `gemini-flash-lite-latest`, `GROQ_MODEL=openai/gpt-oss-120b`; empty model in .env → default; Gemini assistant message echoed back unchanged (thought_signature) |
| 48 | Advisor: 10 read-only tools bound to session profile, ≤3 tool rounds, grounding check, template fallback, help topics |
| 49 | Nav Home·Entries·Financing·Advisor·More; manual entry may attach owned `document_id`; AI items need price+source to count |
| 50 | Prompts `receipt_v2`, `advisor_v2`; broken `\u` escape tolerated; date >1 year old → confidence ≤0.5; assessment tool plain words + live read-only check; forbidden-phrase reply → fixed "lender decides" text |
| 51 | P7 hardening: Render+Neon; uvicorn `--proxy-headers --forwarded-allow-ips *` + `$PORT`; prod refuses to start without SECRET_SALT ≥16; DB errors logged as type+SQLSTATE; upload storage → 503; missing photo → 404; login returns to `state.from` |
| 52 | **Receipts: keep data, not photo** — image deleted on save/discard (`document_service.drop_file`); `documents` row keeps sha256/size/upload time so duplicate warning still works |
| 53 | Warning colour `#975A00` (AA 5.2:1; was `#B26A00` 3.9:1) |

Rejected / not done on purpose: Neon's `neon init/deploy` prompt (JS-oriented, adds `neon.ts` + object storage) and the Neon "agent setup" plugin (too much DB control for an agent) — only a connection string is needed. Keep-alive pinger: **not needed** (data lives in Neon; ~1 min cold start; open URL 2–3 min before demo). Local merge to main: no.

## 4. The six AI features — actual status

| Feature | Where | Status (verified by tests/transcript) |
|---|---|---|
| **F1** Financial data extraction (receipt photo → draft) | `app/ai/extraction.py`, `prompts/receipt_v2.txt`, `services/{ai_service,document_service}.py`, `api/documents.py`, `frontend/src/pages/owner/Photo.tsx` + `AddEntry.tsx` | Built + live-tested with Gemini flash-lite. Per-upload AI consent; draft only; owner confirms → `photo_assisted` + `document_attached`; photo deleted after save (SUG-52). Fallback: manual form. E2: 19/20 on **20 synthetic** receipts after tuning on the same set (17/20 before) — no real receipts measured. Receipt has no non-Gemini backup |
| **F3** Cash flow forecasting | `app/engine/baseline.py`, `services/forecast_service.py` | Deterministic (no LLM), golden D1 green; shop only. Advisor reads it via `get_latest_forecast` |
| **F7** Loan purpose understanding | `app/ai/purpose.py`, `prompts/purpose_v1.txt`, `POST …/financing-requests/{rid}/parse-purpose`, `FinancingWizard.tsx` (`AiItemConfirm`) | Built + live-tested (Gemini and Groq). Items without prices, unconfirmed; count only after owner price+source. Cache in process memory (lost on restart). Funding gap itself = deterministic `engine/funding.py` |
| **L1** News risk radar | `services/news_service.py`, `app/news_feed.py`, `data/news/curated_news.csv`, CLI `import-news` / `fetch-news` | Deterministic keyword/location rules (no LLM). Curated real news ages out after 14 Dec 2026 → daily collector needed for 18–25 Dec demo. Proposals need owner confirm |
| **L2** Supplier intelligence | `engine/concentration.py`, `services/supplier_service.py`, scenarios | Deterministic, golden D1 (65/25/10%, high dependency) green |
| **F12** Financial advisor | `app/ai/{advisor,tools,grounding,templates}.py`, `prompts/advisor_v2.txt`, `api/advisor.py`, `pages/owner/Advisor.tsx`, `help/help_topics.json` | Built + live-tested. E10: 16/20 passed (10 bn + 10 en), fact present 19/20, 0 forbidden, 0 cross-profile leaks; varies run to run. Groq fallback only smoke-tested, not in E10 |

Integration path: `api → services/ai_service → ai/* → ai/provider.py` (only vendor-touching module); tools read via services; daily caps 30/10/10 from `ai_interactions` (metadata only, no content).

## 5. P7 status (Implementation Plan §10; detail in `docs/06_Handoff/P7_STATUS.md`)

Done locally: DB constraint script (18 cases), route-guard audit test, FS-01/03, E2E-1 + E2E-4 (`frontend/e2e/p7-e2e.mjs`), E2E-2/3 via p3/p4/p5 walkthroughs, AI on/off walkthroughs, "what is real" table in HACKATHON_DEMO_AND_HANDOFF.md §2, review packs.

Pending:
1. **Deploy (blocked on user):** Neon → Connect with pooling **off**, change `postgresql://` → `postgresql+psycopg://`; Render → New → Blueprint → repo `bonik-bondhu`, branch `feature/p7`; set `DATABASE_URL`, `GEMINI_API_KEY`, `GROQ_API_KEY` in dashboard (SECRET_SALT auto-generated); same URL into `backend/neon.env.local` for seeding. User said both accounts exist, linked to GitHub (Neon project id `lucky-rice-63025458`).
2. After deploy (Claude): seed demo + news against Neon, run all E2E against the deployed URL, HTTPS/HSTS/cookie/header checks, confirm GitHub CI (incl. `docker` job) is green.
3. Demo rehearsal ×3 timed + backup recording (Claude can automate with Playwright `recordVideo` on the deployed URL; humans still rehearse). Show only real features; DEMO labels visible.
4. Human reviews: Bangla native review (`review/bn_review.csv`, 818 rows), accessibility (TalkBack, 200% zoom, keyboard) per `review/README.md`.
5. Then: PR feature/p7 → main (ask user first).

Known limits to say honestly: free Render sleeps after 15 min (~1 min wake); E2 synthetic only; E10 small N and unstable; forecast not validated on BD data; news small, auto-collected items unchecked; free Gemini tier may use data (fine for DEMO data, GAP-05); Docker not installed locally (CI builds the image).

Gotchas: per-IP auth limit 30/10 min trips after several E2E runs from one machine → restart server; run `reset-demo` before each walkthrough; E2E scripts need `DEMO_PASSWORD` from `.env` in env (never printed); a page reload restores saved language (scripts click "EN" again).

## 6. Uncertain / not verified this session

- GitHub CI result for `8f51f87` (no `gh`); Docker image build never run locally.
- Whether the user has already created `neon.env.local` elsewhere or set Render env vars (file absent in repo).
- Browser E2E not re-run after SUG-52/53 (backend tests were; transcript says build + i18n passed).
- Transcript Bangla narration was partly auto-summarised; exact wording of some user messages may differ slightly.

## 7. Update — later on 16 Nov 2026 (supersedes §5 steps 1–3)

- **Live:** https://bonik-bondhu.onrender.com (Render, branch `feature/p7`), Neon `0001_initial (head)`, demo seeded
  (`reset-demo` done last), curated + auto news imported. `backend/neon.env.local` exists (gitignored); the CLI
  does NOT read it itself — load `DATABASE_URL` from it into the terminal env, then `Remove-Item Env:DATABASE_URL`.
- Commits pushed: `9e3927c` (75 Bangla review fixes), `88b6786` (SUG-54 Bangladesh-only national news + E2E
  timing + `e2e/rec.mjs`), `db43f4e` (robust selectors, P7_STATUS live section). 248 backend tests green.
- Live verified: security headers/cookies/CSRF/CORS; E2E-1..4 + p3/p4/p5/p6-ai-on with real Gemini; 3 recorded
  rounds all green → `D:\Bonik_Bondhu(Main)\demo-recordings\` (outside git) + `timings.csv`. Details: P7_STATUS.md.
- E2E test owners cleaned from Neon (16 Nov, one transaction): 22 `e2e.*@example.com` users + 13 profiles +
  367 own records deleted; 3 real non-demo users, 6 demo users, 67 demo transactions, 317 audit rows, news and
  lender orgs unchanged. Final live round after redeploy (p7/p4/p5/p6-ai-on) green; `reset-demo` done last.
  Re-running live E2E creates new `e2e.*` owners again — clean them the same way (scratchpad script, not in repo).
- GitHub CI run #7 on `db43f4e` PASS and Render live on `db43f4e` (owner's screenshots, 16 Nov); repo is
  private, so Claude cannot read CI itself (API 404, no `gh`).
- DEMO_PASSWORD rotated 16 Nov (new 32-char value in backend/.env only): `reset-password` on the 6 demo phones
  on Neon and local DB, all 6 live logins 200, 6 `admin.reset_password` audit rows; no rows deleted.
- `11f57f6` a11y fixes + `c39630a` docs: live axe 0 violations, 320 px reflow OK (P2 left: 200 % zoom money rows,
  native date segments). Audit script lives in the scratchpad (axe-core installed there, not in the project).
- Owner's own uncommitted change: `review/bn_review.csv` updated, `bn_review_.csv` deleted (all corrections already in bn.json).
- **Plan Ultra APPROVED 16 Nov (owner delegated; deadline 20 Nov; judging criteria in the plan §1).** Final plan
  rewritten with phases F0–F9. **F0 + F1 DONE and live** (`bebe331`): Repayment Fit Finder
  (`engine/schedule_search.py`, `GET …/schedule-options`, wizard step 5), farm examples; 254 tests;
  `frontend/e2e/ultra-fit.mjs` green on live. **F2 World Bank DONE and live** (`9649f84`, `1857266`):
  `economy_service` + snapshot `app/data/worldbank_bgd.json` (2025: inflation 8.8, lending 8.6, GDP 3.5, private
  credit 34.5), economy-context / economy-whatif APIs, lender case section, advisor tool + quick answer; 260 tests;
  ultra-fit + p5 green on live. **Next: F3 look and motion** (landing page, SVG scenes, CSS motion, cash-flow chart).
  Work continues on `feature/p7` because Render deploys from it.
- (Earlier note) plan first drafted as a proposal: `docs/05_Development/BONIK_BONDHU_PLAN_ULTRA.md` — owner gave
  the real challenge brief (SME Capital Engine) on 16 Nov; plan maps it to A1 Fit Finder, A2 Supply Graph, A3 News
  NLP, A4 Benchmark Proof, B1 World Bank (API verified with httpx), B2 statement import, C applicant details,
  D1 visual/motion, D2 farm examples. §4 lists 8 decision changes the owner must approve before any code.
- **F3 DONE and live (17 Nov):** world "Daripalla" (`ad58b2e`, `0379345`, `42e42b1`, `e50890d`): `components/Balance.tsx`,
  new tokens, Anek Bangla, Welcome rebuilt, app chrome/result/lender header. Impeccable finish review → ship on all
  scored fixes. Optional craft still open: pan pendulum lag, counter plane, brass highlights, wall texture, world
  deeper in app screens; 200 % zoom money rows (P2).
- **Inner screens round 1 (17 Nov, `ac253d1`, owner asked "full web krba na?"):** PageShell signboard band (all
  titled screens), Chips/EmptyState in world, Login/Register/Profiles language plates in the band. E2E + axe green.
  **First-time Home done** (`components/Scenes.tsx` LedgerScene + small Balance on the two doors, staggered
  settle-in, `.bb-write` stroke animation) — VERIFY with a delayed screenshot (p1-slice 04 shot is captured
  mid-animation; second door not yet visible at capture). Owner (17 Nov, screenshot of the white first-time Home):
  "sb pages a kisu photos animation motions add kro" — every page needs authored scenes + motion.
  **OWNER DESIGN BRIEF ROUND 2 (17 Nov ~02:10, binding — the brief wins over craft-floor defaults):** owner finds
  the inner pages plain ("white, nothing"); shared 8 screenshots of the superdesign "Lumina SaaS Landing Page"
  style (neo-brutalist: bold yellow #ffe17c-type fields, 2px black borders, hard zero-blur offset shadows, big
  heavy grotesk headlines, alternating section bands yellow / near-black / white / sage, numbered steps 1-2-3 as
  big circles with colour state, "old way vs new way" comparison cards, audience cards in different colours,
  colourful icon tiles, pill badges) and references creativeitinstitute.com, shecare-bd…onrender.com,
  ja-chai-five.vercel.app, dribbble.com/tags/web-design. Asks for: (1) a **creative logo** for Bonik Bondhu;
  (2) **photos / imagery on every page** — we have none: use free-licence photos (Unsplash/Pexels, Bangladeshi
  shops, bazaar, rice fields; record licence + URL per image, self-host under frontend/public, CSP is self-only)
  plus authored SVG illustrations; (3) **colourful icons** (coloured icon tiles), different colour touches per
  section; (4) **steps with done states** ("1 done ✓, 2 done") — wizard progress, onboarding checklist on Home;
  (5) section-by-section "vag vag" layouts on pages (Profiles page screenshot: plain list on grey — needs this).
  Keep: honesty labels, AA contrast, E2E labels, Bangla-first, brass balance as the brand's signature. Direction:
  evolve the Daripalla world into a bolder, multi-colour, neo-brutalist-leaning system (teal wall + brass +
  iron black + enamel + a sunny accent, hard offset shadows, 2px iron borders) — update PRODUCT.md brand
  commitments + DESIGN.md when done. Start order: logo → shared tokens/components (Card, Button, icon tile, step
  bar, section band) → Profiles + Home (first-time & returning) → wizard steps → Entries/Summary/Forecast →
  Advisor/More/Sharing/Seasons/lender → landing sections (old way vs new way, audiences, steps). Then E2E + axe +
  live check, commit/push to feature/p7 (Render deploys from it).
  **Still to do (owner wants the whole web to match the landing):** returning Home (no title → no band; give it its own wall
  greeting with this month's balance), Entries rows, financing wizard step bar as weights, Advisor chat bubbles,
  More menu, Sharing, Summary/Forecast charts, farm Seasons, lender Cases/CaseFile, Photo page. Then re-run the
  impeccable finish review on inner screens. After that: F4 Supply Graph.

## 8. DESIGN ROUND 3 — "full design, 0 to all" (17 Nov 2026, owner's binding brief; supersedes the F4–F9 order)

Owner (17 Nov): frontend LOGIC is fine — do not change behaviour. Problems are visual only: (a) no logo — make one
that represents us + keep files for posters; (b) on PC the pages are a narrow column with huge white space — fill it
with photos + interactive things so nothing looks empty; (c) the landing is good but after login everything looks
plain — EVERY page from login to the last screen must share one design so you never feel "where did I land".
Lumina screenshots were only an idea; Claude designs it. F4/F5/F6/F7/F8 are dropped for now — finish the full design.
Keep this section updated after every step so another person/agent can continue.

Plan (status in brackets):
1. Logo [DONE]: `frontend/public/brand/logo-mark.svg` (single source: app `<img>`, favicon, posters) +
   `logo-mark-1024.png`, `logo-full-light.png`, `logo-full-dark.png` (transparent, Anek Bangla wordmark) for posters.
   Concept: brass balance on the teal tile with iron edge + hard shadow; left pan taka coins (shop), right pan rice
   sheaf (farm), beam level. `Logo` component in `src/components/Brand.tsx`. index.html favicon + theme-color.
2. Photos [DONE]: 11 Wikimedia Commons photos (CC BY / CC BY-SA, no children) in `frontend/public/photos/<slug>-{800,1600}.webp`;
   credits `frontend/public/photos/CREDITS.md` + `src/data/photo-credits.json` (author/licence/source) shown via
   `PhotoCredit`. Commons API needs a tool-style User-Agent (generic one → 403); no personal contact sent.
3. Frame [DONE]: `src/components/Frame.tsx` — `SCENES` (section → photo/tone/icon), `sectionFor(path, farm)`,
   `FrameContext` (set by OwnerLayout), `SignBand` (title band with section photo behind a teal fade),
   `ScenePanel` (≥1280 px right column: photo + caption + credit, tips carousel, promise), `GuestFrame`
   (≥1024 split screen for pages outside the owner frame). `PageShell` uses them automatically.
   OwnerLayout: ≥1024 logo in header, nav becomes left column of colour tiles (same <nav> element), ≥1280 ScenePanel.
4. Auth/guest pages [DONE via GuestFrame]: login, register, profiles, profiles/new, not-found. Mobile shows logo row.
5. Style [DONE]: tokens `--color-tile-*` (6 tone pairs), utilities `bb-hard`/`bb-hard-sm` (@utility, variant-able),
   `bb-drift` (slow photo zoom), `bb-fade`. Card/EmptyState/list boxes → `rounded-xl bb-hard-sm` (scripted replace of
   `rounded-bb border border-bb-border bg-bb-surface`). Button → iron edge, press sinks into shadow.
   Colour tiles: nav, More menu, Home quick-add. Profiles rows show shop/paddy photo thumbnails.
6. Lender [DONE]: LenderShell teal header with Logo, title in SignBand (lender photo).
7. Landing additions [DONE]: "Who it is for" 3 photo cards (shop/farm/lender), closing paddy-field band with promise
   + CTA + photo credits link.
8. i18n: keys `brand.*`, `scene.*` (11 sections × title/line/tip1-3), `photo.<slug>` alts, `land.for_who/aud_*`.
   Added with scratchpad script (text-append, refuses duplicates); parity 951 keys.
9. Verify [DONE locally]: tsc + vite build OK; i18n parity 951; contrast computed (tiles 5.8–6.8:1, white on wall
   5.96:1); FastAPI serves /photos, /brand, CREDITS.md from dist; E2E green against vite (reset-demo before each):
   p7-e2e, p1-slice, p3, p4, p5, ultra-fit. Bug found + fixed: a 2nd "Create account" BUTTON on the landing broke
   p7's strict getByRole — closing CTA is now a Link (keep ONE button per accessible name per page!).
   Screenshots 1440 + 360 reviewed. Committed `98d9984` on feature/p7 (bn_review csv + this file left out).
   NOT pushed yet (asked owner). NOT run: p2/p6 walkthroughs, axe (old audit script lived in a lost scratchpad).

10. Round 3b — "each owner sees their own world" [DONE, LIVE] (owner, 17 Nov: farmer must not see bazaar, shop owner
   must not see fields, lender sees both and knows which case is which):
   - +5 farm photos (plough-oxen, rice-trader, farmer-field, farmer-portrait, paddy-drying) = 16 photos total.
   - `sceneOf(section, farm)` in Frame.tsx: SCENES[x].farm = {photo, text}; farm wording keys
     `scene.{entries,financing,advisor}_farm.*`; `more` farm = photo only. FrameContext value is now `{section, farm}`.
   - `both` sections (auth, profiles, lender): shop + field side by side (`PAIR`), chips "দোকান" / "ফসলের খামার".
   - Lender: Cases rows show the shop/farm IconTile; CaseFile passes `kind` → band shows that world + chip.
   - a11y fix: Logo subtitle on the wall = wall mist #d6ece8 (brass 3.1:1 failed axe).
   - e2e fix: p6-walkthrough expected the pre-SUG-52 text; now "Please type the entry yourself, looking at the photo."
   - Commits `98d9984`, `de2ccb1` PUSHED to origin/feature/p7 (owner said "live kro"); Render live on de2ccb1.

FULL TEST STATUS (17 Nov, after de2ccb1):
   - backend pytest: 260 passed. Frontend: tsc, vite build, i18n parity 971 keys.
   - E2E local vs built dist on :8000 (AI on) — p1, p2, p3, p4, p5, p7, ultra-fit, p6-ai-on (receipt r01.jpg from
     make-receipts.mjs) all green; p6-walkthrough vs :8001 started with LLM_PROVIDER=none — green.
   - axe-core 4.10.3 (scratchpad/axe/run.mjs, bypassCSP only in the test browser): 0 violations on 21 screens × 1440/360,
     local AND live.
   - LIVE: p4, p5, ultra-fit green (p5 needs a fresh `reset-demo` first — it failed after p4 had changed Rahim's
     requests, passed after reset). p3/p7 NOT run on live on purpose (they register e2e.* owners in Neon).
   - Neon `reset-demo` done last (DATABASE_URL loaded from backend/neon.env.local into the shell env, then removed).
   - Gotcha: auth limit 30/10 min per IP → restart the local API between big batches (429 on login).

11. Round 3c — phones + tablets [DONE, LIVE `e50f7db`] (owner: farmers/shops use phones, PC beauty must reach them;
   "side bar gola niche nia aso", no blank white page under the header):
   - Phone: teal tab bar (`h-[76px]`, `pb-[76px]`), IconTile per tab, open tab raised + brass bar.
   - Every owner page ends with `<ScenePanel compact>` (photo + caption + tips + promise), `xl:hidden`;
     desktop keeps the sticky right panel. Lender pages end with the same (case's own photo via `photo` prop).
   - Owner frame breakpoint moved lg → md (tablet ≥768 gets the left tile nav + card bands); guest split stays lg.
   - `GuestHero` (Frame.tsx): phones/tablets on login/register/profiles get logo over shop + field with chips.
   - Title bands: section IconTile beside the h1; lighter fade (photo more visible).
   - Returning shop Home titled "scene.home.title"; wizard Progress = numbered circles (done tick / open brass).
   - Gotcha fixed: tip button name "Next tip"/"পরের পরামর্শ" collided with the wizard's Next/পরে in E2E
     substring matches (p2/p3/p7 failed) → renamed "Show another tip"/"আরেকটি পরামর্শ". Never give a helper
     button a name that contains a flow button's name.

PLAN ULTRA §9 GATE (17 Nov, on e50f7db): full pytest 260 passed (no backend change after it) · vite build ·
   i18n parity 971 · dist secret scan clean (`scripts/check_dist_secrets.py dist`) · E2E local p1–p7 + p6 AI on/off
   + ultra-fit green · axe 0 (local + live) · live p4/p5/ultra-fit green · Neon reset-demo done last.
   NOT verified: GitHub CI run (repo private, no gh — owner checks Actions tab); E2E-1/4 (p7) and p3 not run on
   live on purpose (they register e2e.* owners in Neon).

12. Audit + demo personas [DONE, LIVE `621fecf`+]: full report `docs/06_Handoff/STATUS_REPORT_2026-11-17.md`
   (flows, feature status, six AI features, verification, 7 fixes, demo accounts + demo paths, limits).
   `backend/app/demo_extra.py` (SUG-61) seeded by CLI seed-demo/reset-demo AFTER demo.seed (tests' demo.seed = 6
   users unchanged): 6 owners (+8801900000201..206) + 2 lenders (…111 samity, …112 bank). Results: Nasima ready,
   Jamal not affordable, Rokeya ready (samity case, info requested), Monir ready (bank request pending), Hasan and
   Abdul tracking loans. tests/api/test_demo_extra.py (4). pytest 264. Neon reset-demo now seeds 14 demo users.
   Live p6-ai-on passed after fixing its login helper (it used isVisible() → no wait on a slow page).
   Poultry/fish asked for → NOT built (DEC-05 crop only), recorded in SUG-61.

13. Plan Ultra F4 Supply graph [DONE, LIVE `cf19352`] (SUG-62): `engine/graph.py` (pure; exposure = sum of
   distinct suppliers' shares behind a node, unknown stays unknown), `services/graph_service.py`, routes
   `GET …/supply-graph` (OwnedProfile) + `…/supply-graph/whatif?node&days=7|14` (ShopProfile → reuses
   scenario_service.compute supplier_delay on latest assessment's evaluate() extra; read-only). Snapshot
   `supplier_risk.graph` (outside=True → Supplier n labels; local import breaks the snapshot↔graph cycle).
   Frontend `components/SupplyGraph.tsx` (GraphView SVG, top-6 news in picture; NodeList = accessible picker;
   scroll region tabIndex=0 role=region for axe), `pages/owner/SupplyGraph.tsx` (route `supply-graph`, linked
   from Suppliers), read-only graph in lender CaseFile. Tests: tests/unit/test_graph_f4.py (5),
   tests/api/test_supply_graph_f4.py (5), e2e/f4-graph.mjs (local + live). pytest 274. i18n 997.
   Gotcha: live news headlines can share a node's first word ("Rice…") → use exact accessible names in E2E.

Next, per the approved cut order (Plan Ultra §8; deadline 20 Nov): (F4 done) F5 Applicant details →
F6 Benchmark Proof → F7 News NLP (F8 statement import first to drop); F9 story/deck/recording/merge on 19–20 Nov,
never cut. Ask the owner before merging feature/p7 → main.

Design polish still optional:
- advisor chat bubbles; lender CaseFile section headers with tiles.
- register shares the login photo (section "auth"); could give it its own scene.
- re-run impeccable finish review on inner screens; axe via a fresh script (axe-core in scratchpad, not the repo).

- Phase 8 does not exist in the Implementation Plan (P0–P7); ask the user what they mean before starting.
- The DEMO_PASSWORD now protects public demo accounts on the live URL — consider a stronger one + `reset-demo`.
- Open: team rehearsal of the spoken demo; accessibility manual check (review/README.md); PR `feature/p7` → `main`
  (ask the user first); GitHub CI result not checked (no `gh`).

## 9. 18 Nov – 6 Dec 2026 (latest — read this first)

- 17 Nov (late): submission pack built in `docs/07_Submission/` — one-page PDF (`one_page_summary.html` →
  `render_pdf.mjs`), `VIDEO_SCRIPT_3MIN.txt`, `record_clips.mjs` (9 silent clips), `make_voice.ps1` (robot voice
  guide). Media files are gitignored (rebuild with the scripts). `docs/05_Development/PLAN_ULTRA_F5_F7_HANDOFF.md`.
- 18 Nov: **F5 Applicant details was built by another agent (ChatGPT/Codex)**, SUG-63, live on `feature/p7`
  `41b61fe` (Neon migration 0002 applied; private backup taken). Report:
  `docs/06_Handoff/F5_IMPLEMENTATION_AND_CURRENT_STATE_2026-11-18.md`, `F5_VALIDATION_2026-11-18.md`,
  `F5_RECOVERY.md`. Branches: `feature/f5-applicant` (source + docs), `recovery/f5-ready-20261118` (revert of the
  app code that keeps the F5 table — use it instead of a blind rollback), `checkpoint/pre-f5-20261118`.
- A later ChatGPT validation audit said F5 had a wording defect (owner saw "Declared by the owner"), no fresh axe,
  stale docs; F6/F7 not built; F6 doc conflict (column vs Plan Ultra's no-schema rule).
- 6 Dec (Claude, owner approved "1–6 + design + push"): owner label `applicant.declared_you` ("Declared by you"),
  lender keeps `applicant.declared`; approve form shows the server's field message (e.g. missing identity details);
  `ApplicantDetails.tsx` restyled (plum IconTile, turmeric pill, brass progress bar with role=progressbar,
  tick tiles, wizard-style step circles); `a7859ae` cherry-picked into p7 (`b3daab3`); P7_STATUS phase table fixed;
  submission PDF/script updated (299 tests, 1,030 texts, F5 built); F5–F7 handoff marks F5 done and resolves the
  F6 data conflict in favour of Plan Ultra (ask the owner before any schema change; widening the consent
  section list needs a small migration and the owner's OK).
- Gotcha found 6 Dec: the local dev DB was still at migration 0001, so `reset-demo` failed silently in scripts
  (demo_extra inserts into applicant_details) and every D1-based E2E failed on stale demo data. Fixed with
  `alembic upgrade head` on the dev DB. After pulling a migration, always upgrade the dev DB.
- Verified 6 Dec: pytest all green (299), tsc, build, i18n 1030, dist secret scan; all 11 E2E suites green on the
  built app (f5-applicant with fresh axe: owner Sharing + lender CaseFile at 360 and 1440 px, 0 violations).
- Next: F6 Benchmark Proof → F7 News NLP (see the F5–F7 handoff), then F9 and the PR to `main` (ask first).
- 6 Dec (later, owner approved all suggestions + commit/push): **F6 Benchmark proofs built (SUG-64)** —
  `engine/{merkle,benchmarks}.py`, `services/benchmark_service.py`, migration `0003_benchmark_section` (only widens
  the consent section CHECKs; Dockerfile runs `alembic upgrade head` on deploy, so Neon gets it automatically),
  questions kept in the `consent.request` audit metadata. 321 backend tests; 12 browser suites green incl. new
  `e2e/f6-benchmark.mjs` (axe 0). Gotcha: a test that downgrades must re-upgrade to head afterwards (later
  migrations step down first). Next: F7 News NLP.
- F6 committed + pushed (`114c42f`, `28acf37`) and live-tested (p5 + f6 on Render/Neon).
- 6 Dec (owner: "ha, F7 shuru koro"): **F7 News NLP built (SUG-65)** — `ai/news_classify.py` + `news_v1.txt`, one
  batch ≤ 40 per daily run, `news_feed.decide` agreement table, Bangla edition searched when AI is on,
  `ai_classified` flag + label "AI-classified — not confirmed". AI off/failed = exactly SUG-45. 327 backend tests.
  Measured on 40 real headlines (gold by Claude, needs a person's check): shipped 36–37/40 vs rules 24/40
  (`tests/ai/reports/F7_report.md`). No migration. Next: F9.
- F7 committed + pushed `a2e586b`, live tests green (p4, f4-graph, p5, f6; Neon reset-demo before/after).
- 6 Dec F9 (docs): "what is real" table up to date (F1, F2, F5, F6 rows, deployed ✔), one-page PDF re-rendered
  (F6/F7 no longer listed as "next"; footer DEMO line was clipped — fixed), video script + voice guide,
  new `docs/07_Submission/{DECK_NOTES,FEDERATED_LEARNING_DESIGN}.md`. Clips not re-recorded (demo screens
  unchanged). Open: human voice-over, person check of the F7 gold labels, PR `feature/p7` → `main` (ask first).
- 6 Dec live check (`c4f4f13`): p4, f4-graph, p5, f6, ultra-fit green; read-only smoke over all 14 DEMO accounts
  (9 owners shop/farm, 5 lenders) 209 GETs, 0 problems, D1–D4 statuses = golden. **Found: Gemini fails on live
  for every call since ≥ 4 Dec** (`ai_interactions`: gemini=error, groq=ok). Advisor/purpose survive via Groq;
  **receipt photo → 503 AI_UNAVAILABLE** (Groq has no vision). Same code + local key works. Fix = owner checks
  `GEMINI_API_KEY` in the Render dashboard (and the Render log). The HTTP reason is not logged (provider discards it).
- 7 Dec: PR #2 `feature/p7` → `main` merged by the owner (`ae19b3d`). F7 gold checked by a person (4 of 40
  changed); re-run with Groq: shipped 32/40, rules 26/40 (`tests/ai/reports/F7_report.md`) — quotable now.
