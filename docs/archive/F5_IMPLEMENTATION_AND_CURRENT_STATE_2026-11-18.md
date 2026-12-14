# Bonik Bondhu — F5 Implementation ও বর্তমান অবস্থা

তারিখ: ১৮ নভেম্বর ২০২৬  
প্রস্তুতকৃত মূল project folder: `D:\Bonik_Bondhu(Main)\bonik-bondhu`

## সংক্ষিপ্ত উত্তর

হ্যাঁ—মূল local project folder এখন live deployment branch `feature/p7`-এর F5 release commit `41b61fe`-এর সঙ্গে হুবহু মিলছে। Bonik Bondhu-এর আগের P1–P7/F4 functionality-এর সঙ্গে নতুন F5 Applicant Details একসঙ্গে কাজ করছে।

তবে Git-এর `main` branch এখনো এই release নয়। `main` বর্তমানে পুরোনো P2 merge commit-এ আছে। Render live deployment `feature/p7` branch থেকে হয়; তাই live site-এ F5 আছে, কিন্তু GitHub `main`-এ merge করা হয়নি। এটি ইচ্ছাকৃত—পরীক্ষিত deployment branch-কে নিরাপদ রেখে আলাদা merge decision নেওয়ার জন্য।

## F5-এ কী করা হয়েছে

- ব্যবসা-মালিকের জন্য Applicant Details form যোগ করা হয়েছে।
- নাম, জন্মতারিখ, NID, ঠিকানা, nominee, trade licence এবং ব্যবসার বয়স রাখা যায়।
- NID ১০/১৩/১৭ digit validation এবং Bangla digit normalization আছে।
- সাধারণ API response-এ পূর্ণ NID বা জন্মতারিখ ফেরত আসে না; NID masked থাকে।
- owner-এর consent ছাড়া lender applicant details দেখতে পারে না।
- incomplete applicant section share করা যায় না।
- consent approve হওয়ার পর authorized snapshot-এ declared details দেখা যায়।
- consent revoke/expire হলে lender access বন্ধ হয়।
- existing financial records, assessment, transaction ও report flow বদলানো হয়নি।
- existing immutable snapshot আগের অবস্থায় থাকে; পরের consented snapshot-এ তখনকার declared data যায়।
- migration additive: নতুন `applicant_details` table এবং consent section allowlist যোগ হয়েছে।
- migration repeated upgrade-safe এবং populated downgrade guard করা হয়েছে।
- owner Sharing page, lender Case File, API client, Bangla/English text এবং responsive layout update করা হয়েছে।

## কোথায় কী আছে

- Backend API: `backend/app/api/applicant.py`
- Backend model: `backend/app/models/applicant.py`
- Validation schema: `backend/app/schemas/applicant.py`
- Business service: `backend/app/services/applicant_service.py`
- Snapshot/consent integration: `backend/app/services/snapshot_service.py`
- Database migration: `backend/migrations/versions/0002_applicant_details.py`
- Revision-specific SQL: `backend/db/applicant_0002.sql`
- Owner form: `frontend/src/components/ApplicantDetails.tsx`
- Owner sharing integration: `frontend/src/pages/owner/Sharing.tsx`
- Lender view: `frontend/src/pages/lender/CaseFile.tsx`
- API tests: `backend/tests/api/test_applicant_f5.py`
- Migration tests: `backend/tests/api/test_f5_migration.py`
- Browser flow: `frontend/e2e/f5-applicant.mjs`
- Recovery guide: `docs/06_Handoff/F5_RECOVERY.md`
- Detailed validation: `docs/06_Handoff/F5_VALIDATION_2026-11-18.md`

## পরীক্ষা ও ফলাফল

মূল `bonik-bondhu` folder থেকে ১৮ নভেম্বর ২০২৬-এ আবার যাচাই করা হয়েছে:

- Backend: **299 tests collected, 299 passed**।
- Frontend TypeScript: `tsc --noEmit` pass।
- Frontend production build: pass; 2252 modules transformed।
- F5 source branch CI: backend, frontend ও Docker pass।
- Live release branch CI: backend, frontend ও Docker pass।
- Recovery branch CI: backend, frontend ও Docker pass।
- Existing 9 browser regression suites pass।
- F5 owner → consent → lender → revoke browser flow pass।
- Accessibility scan: tested Sharing ও Case File views-এ 0 detected violations।
- Mobile/desktop responsive checks pass।
- Live public check: page HTTP 200; health `status=ok`, database `db=ok`।
- Live JavaScript bundle আগে local tested release bundle-এর exact checksum-এর সঙ্গে মিলিয়ে দেখা হয়েছে।
- Live database migration `0002_applicant_details` এবং consent constraints read-only check দিয়ে verified।
- Pre/post fingerprints অনুযায়ী existing financial records ও shared reports অপরিবর্তিত ছিল।

প্রথম local rerun-এ Windows-এর default pytest temp folder permission-এর কারণে 17টি fixture setup error হয়েছিল; কোনো assertion failure ছিল না। Workspace-এর isolated `--basetemp` ব্যবহার করে একই full suite পুনরায় চালালে 299/299 pass হয়েছে।

## Deployment ও branch অবস্থা

- Live URL: https://bonik-bondhu.onrender.com/
- Live/deployment branch: `feature/p7`
- Live release commit: `41b61fe`
- মূল local folder: `feature/p7`, একই `41b61fe`
- F5 source/docs branch: `feature/f5-applicant`, latest `a7859ae`
- Prepared recovery branch: `recovery/f5-ready-20261118`, commit `a7e05da`
- GitHub `main`: এখনো `23fa67e`; F5/P3–P7 merge করা হয়নি।

Render `feature/p7`-এ push পাওয়া গেলে build করে। Container start-এর সময় Alembic migration run হয়, তারপর FastAPI চালু হয়। Frontend একই container থেকে serve হয় এবং `/api/v1` দিয়ে backend-এর সঙ্গে কথা বলে। Database Neon PostgreSQL।

## Backup ও recovery

- Release-এর আগে private Neon backup নেওয়া হয়েছে।
- Backup public repository বা chat-এ প্রকাশ করা হয়নি।
- Backup archive decode/structure যাচাই করা হয়েছে।
- Synthetic local data দিয়ে backup → restore → recovery build drill pass হয়েছে।
- Live data local trust-auth demo database-এ restore করা হয়নি।
- Recovery branch app code ফিরিয়ে দিতে পারে, কিন্তু F5 table/data অক্ষত রাখে।
- Database migration 0002 হওয়ার পরে সরাসরি pre-F5 image-এ blind rollback করা যাবে না; prepared recovery commit ব্যবহার করতে হবে।

## Security ও সীমাবদ্ধতা

- কোনো secret, token, password বা connection string এই report-এ রাখা হয়নি।
- Applicant data সাধারণ response-এ masked/minimized।
- Authorization consent, organization, expiry ও revocation guard অনুসরণ করে।
- NID বর্তমানে database text field-এ আছে; আলাদা field-level encryption নেই। বাস্তব ব্যক্তির production onboarding-এর আগে encryption, retention/deletion policy এবং legal/privacy review প্রয়োজন।
- এটি identity verification/KYC service নয়; user-declared information সংরক্ষণ ও consented sharing করে।
- F6/F7 এখনো implement করা হয়নি। Farmer expansion, bank self-registration ও lender-company verification-ও future work।

## Cleanup ও যেগুলো রাখা হয়েছে

F5 implementation-এর temporary local development worktrees, synthetic test runtime এবং temporary verification directory কাজ শেষ হওয়ার পরে সরানো হয়েছে। এগুলো product-এর প্রয়োজনীয় অংশ ছিল না।

ইচ্ছাকৃতভাবে রাখা হয়েছে:

- মূল `bonik-bondhu` project folder।
- Private pre-release backup—recovery safety-এর জন্য।
- Remote F5 source branch এবং recovery branch—history ও rollback safety-এর জন্য।
- Repository-এর committed validation/recovery documentation।
- User-এর আগে থেকে থাকা modified/untracked files; এগুলো পরিবর্তন বা delete করা হয়নি।

## চূড়ান্ত অবস্থা

মূল local folder, remote `feature/p7` এবং live application একই F5 application release ব্যবহার করছে। Full backend tests, frontend type-check/build, CI, browser flows, accessibility, migration, recovery এবং live health checks সফল। Live system বর্তমানে operational। GitHub `main` branch আলাদা ও পুরোনো—এটি live source নয় এবং এখনো merge করা হয়নি।
