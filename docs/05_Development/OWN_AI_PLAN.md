# নিজের AI — development plan (SUG-72 news মডেল · SUG-73 নিজের LLM · SUG-74 Hugging Face hosting)

> train করার **আগে** লেখা (৮ ডিসেম্বর ২০২৬)। বাছাই আর ship-এর নিয়ম এখনই ঠিক করা; test দেখে বদলানো হবে না।
> মালিকের কথা: "amra nijer AI cai sir aita bolse" · "1 ta chat (tumr opore bishas ase)" · "2 ta e live a e krbo
> number 1 and 3" · "hugging face a upload kre ... API niya calai te prbo" · "plan ta lekhe ... tumi jate pore aita
> dorei kaj krte pro"।
> এই ফাইল পরের chat-এর জন্যও: প্রথমে §০ (অবস্থা) পড়ো, তারপর যে ধাপ বাকি সেটা করো, শেষ হলে §০-এ টিক দাও।

## ০. অবস্থা (প্রতিটা ধাপ শেষে এখানে আপডেট)

| ধাপ | কী | অবস্থা |
|---|---|---|
| P0 | plan লেখা (এই ফাইল) | ✅ ৮ ডিসেম্বর |
| P0 | মালিকের "ha" এই plan-এ ("ami bishas kri tumi akta vlo plan vanaba") | ✅ ৮ ডিসেম্বর |
| P0 | নিজে আবার পড়ে ৫টা সংশোধন (§৯ পরিবর্তন-তালিকা) | ✅ ৮ ডিসেম্বর |
| S1 | HF token → `backend/hf.env.local`, Kaggle token → `backend/kaggle.env.local` (দুটোই gitignored, যাচাই করা) | ✅ ৮ ডিসেম্বর |
| S2 | `ml/own_ai/.venv` (torch, transformers, onnx) + GPU/CPU যাচাই — C: ড্রাইভে জায়গা নেই (২.৩ GB), তাই pip cache/TEMP/HF cache `D:\bb-cache`-এ | ✅ ৯ ডিসেম্বর — torch 2.14.1+cu126, GTX 970-এ training চলে; ONNX export `dynamo=True` (+ `onnxscript`, `six` লাগে) |
| A1–A6 | ৩ নম্বর: বাংলা news transformer (PC) | A2 test B ✅ (৪৯টা, নিচে) · মানুষের যাচাই ✅ (৮ ডিসেম্বর, ৪৯/৪৯ একমত) · `train_news.py`, `predict_tests.py`, `run_news_own.py` লেখা ✅ · training ✅ (৯ ডিসেম্বর, বাছাই xlm-roberta-base, validation macro-F1 ০.৬৩৮) · test একবার ✅: rules+নতুন ৫৯/৮৯ বনাম rules+পুরনো ৬১/৮৯ → **ship নিয়ম ১ পূরণ হয়নি, পুরনো মডেলই থাকছে** (`backend/tests/ai/reports/NEWS_OWN_report.md`; LLM কলাম ফাঁকা — PC-তে vendor call ব্যর্থ) · **test C** (৯ ডিসেম্বর; A+B খরচ হয়ে যাওয়ায় নতুন ৬০টা, `ml/own_ai/news/draw_test_c.py`, Claude লেবেল → মালিক যাচাই ৫৬/৬০ একমত, ৪টা বদল, ঘটনা ১৬): n-gram ৪৬/৬০ · transformer ৪৫ · ০.২৫/০.৭৫ mix ৪৪ (validation-এ ০.৭৫০ বনাম ০.৭২২ ছিল) · শুধু LLM ৪৪ · own-first ৪৫ → **n-gram-ই থাকল, transformer/mix deploy হবে না** (`NEWS_OWN_C_report.md`) · **news job own-first** (`NEWS_CLASSIFIER=own`, default): নিজের n-gram লেবেল দেয়, confidence < ০.৬ হলে শুধু সেগুলো vendor-কে · **evidence নিয়ম** (১৩ ডিসেম্বর, `news_feed.evidence_ok`, লোকাল রানের আসল ভুল থেকে — "রমজানে দাম স্থির", "দাম বাড়ার কারণ নেই", "উৎপাদন সচল"): দাম-বৃদ্ধিতে বৃদ্ধির শব্দ লাগবে ও "স্থির/বাড়বে না/দাম কমেছে" থাকা চলবে না; কারখানা বন্ধে বন্ধের শব্দ লাগবে। খরচ মাপা ৩,৩৫৮টা লেবেলে: আসল দাম-বৃদ্ধি ২৪১-এ ২৭টা হারায়, n-gram-এর ভুল দাম-বৃদ্ধি ৫৩-এ ২৯টা কাটে; কারখানা ৬১-এ ১ হারায়, ভুল ২২-এ ১২ কাটে। দেখা test-এ (নতুন test নয়): A+B ৬১→৬৪/৮৯ (ভুল সতর্কতা ১১→৮), C ৪৬→৪৭/৬০ (`*_evidence_report.md`, শুধু দাম + কারখানা নিয়মে মাপা) · **নিয়ম বাড়ানো** (১৩ ডিসেম্বর, আসল লোকাল ইনজেকশন থেকে; একই লেবেলে মাপা, যেগুলো দেখে pattern ঠিক করা — নতুন test নয়): অবরোধ ১৪২-এ ৫ হারায়, ভুল ১৪-এ ৫ কাটে; আগুন ৩৪-এ ১ হারায়, ভুল ৫-এ ৪ কাটে; বন্যার নিয়ম বাদ (১২৫-এ ৩১ হারাত, ভুল ৩৪-এ মাত্র ১ কাটত) · জাতীয় দামের খোঁজে বিদেশি দাম বাদ (`foreign_price`) · প্রতি রানে পুরনো ভুল auto সারি মোছা (`drop_unsupported`; মালিক যে what-if-এ উত্তর দিয়েছেন তার খবর থাকে) · e2e `tests/api/test_news_own_e2e.py` (vendor বন্ধ) + `p4-walkthrough` লোকালে ✅ |
| B1–B7 | ১ নম্বর: নিজের LLM (Kaggle) | B2 data ✅ (৩০০ profile, train ১২,৬৯৩ / val ৩,১৬২ সারি, ০ বাদ) · B4 O30 ✅ (ওভারল্যাপ ০) · `to_chat.py` + `kaggle_train.py` ✅ · **1.7B** ✅ train (eval loss ০.০৩২→০.০০৯; Kaggle-এ merge ভাঙল torchao-র কারণে → PC-তে `merge_gguf.py`) · intent মডেল: encoder-এর বদলে tf-idf + LR (`train_intent.py`, val exact ০.৯৭০) · B6 val ৬০: design F tool ১.০০০ / answer ০.৯৫০, median ৯.৮ s → **F বাছাই** · B7 (`run_own_b7.py --own-only`): E10 ১৩/২০, O30 ১৪/৩০, নিষিদ্ধ শব্দ ০, ফাঁস ০, median ১৫.২ s, ৪টা timeout → **ship নিয়ম পূরণ হয়নি** (vendor: ১৪/২০, ১৭/৩০, ৩.১ s) · **4B** (Qwen3-4B-Instruct-2507) ✅ train (eval loss ০.০২২→০.০০৩৫); Kaggle merge ভাঙল (৮ GB `/kaggle/working`-এ ধরেনি) → merge-only kernel `kaggle_merge.py` (CPU, `/kaggle/temp`) · 4B B6 ✅ (val ৬০: tool ১.০০০ / answer ০.৯৬৭, median F ২০.৮ s, S ১৪.৮ s; চলার সময় অন্য test-ও চলছিল) · 4B B7 ✅ ১৩ ডিসেম্বর: E10 ১১/২০, O30 ১৬/৩০, নিষিদ্ধ ০, ফাঁস ০, median ৩৪.৫ s, ১০টা timeout → **ship নিয়ম পূরণ হয়নি**; ১০টা timeout-ই পাস ধরলেও O30 ২০ < ২১, তাই শুধু গতি বাড়ালে হবে না → advisor-এ vendor-ই থাকছে, Space-এ upload নয় · প্রথম B7 run বাতিল (key ফাঁকা থাকলে "Bearer " header-এ call যেত না; `provider.py` ঠিক, test যোগ) |
| C1–C3 | HF Space (দুটো মডেল এক server-এ) | `ml/own_ai/space/` (llama.cpp server) লেখা · news মডেল app-এর ভেতরেই চলে বলে Space-এ শুধু LLM · upload ⬜ (LLM ship নিয়ম পূরণ হলে) |
| D1–D4 | অ্যাপে যোগ, pytest, PR ("ha"), live test | ⬜ |
| E1 | `docs/07_Submission/OWN_MODELS.md` + DECISIONS-এ SUG-72..74 | ⬜ |

A আর B একসাথে চলে: A-র training PC-তে background-এ, সেই সময় B-র data আর Kaggle notebook।

## ১. যা কখনো বদলাবে না (hard limits)

- কোনো credit score / default-probability / approval মডেল নয়। মডেল কোনো status বদলায় না (DEC-30)।
- **AI টাকার হিসাব করে না।** LLM শুধু tool ডাকে আর tool-এর সংখ্যা দিয়ে কথা বলে; grounding check (SUG-23) আর
  forbidden-word check আগের মতোই, ব্যর্থ হলে template উত্তর।
- নিজের মডেল বন্ধ / ঘুমন্ত / ভুল উত্তর দিলে → আগের ক্রম (Groq → NVIDIA → Gemini → template)। `LLM_PROVIDER=none`
  হলে কোনো AI নয় (নিজেরটাও নয়) — সব test আগের মতো।
- সৎ লেবেল, সবসময় N লেখা। "LLM-এর label থেকে শেখা", "প্রশ্ন আংশিক LLM-এর লেখা" — যা সত্য তাই লেখা।
- Licence: base মডেলের licence-এ commercial ব্যবহার চলতে হবে (Apache-2.0 / MIT)। **BanglaBERT (csebuetnlp)
  বাদ** — CC BY-NC-SA 4.0, non-commercial।
- Secret কখনো print/commit/log নয়; env var কমান্ড শেষে মুছে ফেলা (`finally`)।

## ২. Token ও secret কোথায়

| কী | কোথায় | কে পড়ে |
|---|---|---|
| `HF_TOKEN=hf_…` (write) | `backend/hf.env.local` (gitignored: `*.env.local`) | upload script, Space deploy |
| `KAGGLE_API_TOKEN=KGAT_…` | `backend/kaggle.env.local` | kaggle CLI (env var হিসেবে, শুধু কমান্ডের সময়) |
| `OWN_AI_KEY` (আমরা বানাই, ৩২ byte random) | HF Space secret + Render env var | Space নিজে যাচাই করে; Render পাঠায় |
| HF token (Kaggle-এ) | Kaggle notebook-এর "Secrets" (`HF_TOKEN`) | notebook মডেল push করে |

শুরুর আগে: `git check-ignore backend/hf.env.local backend/kaggle.env.local` → দুটোই ignored হতে হবে।

## ৩. ৩ নম্বর — বাংলা/ইংরেজি news transformer (SUG-72, PC-তে)

**প্রশ্ন:** একটা শিরোনাম → ৯টার একটা (`flood_waterlogging, market_fire, hartal_road_blockade, disease_outbreak,
price_shock, policy_change, factory_closure_layoffs, market_eviction_relocation, none`) — SUG-69-এর মতোই।

**A1 ডেটা (আছে):** `ml/news_classifier/data/` — ৩,৩৫৮টা দুই-LLM-একমত label। ভাগ SUG-69-এর মতোই:
train ≤ জুন ২০২৬ (২,৯৫৯) · validation জুলাই–অক্টোবর ২০২৬ (৩৯৯)। sha256 রিপোর্টে।

**A2 নতুন test B (train-এর আগে):** ৪০টা নতুন শিরোনাম, তারিখ ১–২৮ নভেম্বর ২০২৬ বা ৭ ডিসেম্বর থেকে (training শেষ
অক্টোবরে; ২৯ নভেম্বর–৬ ডিসেম্বর test A-র সময়) — Google News RSS, অ্যাপের মতো খোঁজ; ২০ বাংলা + ২০ ইংরেজি,
অন্তত ১৫টা আসল ঘটনা, বাকি অপ্রাসঙ্গিক/কাছাকাছি-শোনানো। আমি (Claude) label দেব, **মালিক বা একজন মানুষ মিলিয়ে দেখবেন**,
তারপর `backend/tests/ai/f7_headlines_dec.json`-এ commit (মডেল দেখার আগে)। test A = পুরনো ৪০ (`f7_headlines.json`)।
`assert`: test A/B-এর কোনো শিরোনাম train/validation-এ নেই।

**A3 প্রার্থী (licence দিনেই আবার যাচাই):**
- T1 `intfloat/multilingual-e5-small` (MIT, ~১১৮M) — ছোট, CPU-তে দ্রুত।
- T2 `FacebookAI/xlm-roberta-base` (MIT, ~২৭৮M) — বড়, বাংলা+ইংরেজি দুটোই।
- T3 permissive licence-এর একটা বাংলা BERT (যেমন `sagorsarker/bangla-bert-base`, MIT হলে) — শুধু বাংলা।
- সেটিং: max_len 64, lr ∈ {২e-৫, ৫e-৫}, epoch ≤ ৪ (validation-এ সেরা epoch), class weight balanced, seed ৪২।
  "none" সীমা ∈ {০, ০.৩, ০.৪, ০.৫, ০.৬, ০.৭}।
- **বাছাইয়ের নিয়ম:** validation-এ ৮টা ঘটনা-শ্রেণির macro-F1 সর্বোচ্চ যে। ০.০১-এর মধ্যে সমান হলে ছোটটা।
  shipped n-gram-এর validation macro-F1-ও একই টেবিলে।
- বাছাইয়ের পর train+validation একসাথে আবার fit → তারপর test **একবার**।

সৎ কথা: test A আগের মডেলগুলোর তুলনায় কয়েকবার ব্যবহার হয়েছে (training-এ কখনো নয়); তাই test B-র ফল আলাদা করেও লেখা হবে।

**A4 মাপ (test A + B = ৮০, একবার):** মোট ঠিক, বাংলা/ইংরেজি আলাদা, আসল ঘটনা ধরা, ভুল সতর্কতা। তুলনা একই দিনে একই
৮০-তে: নিয়ম একা · নিয়ম + পুরনো n-gram (shipped) · LLM + নিয়ম (Groq/NVIDIA, API খরচ ঠিক আছে)।

**A5 ship-এর নিয়ম (এখনই ঠিক):**
1. `নিয়ম + নতুন` ঠিক > `নিয়ম + পুরনো` ঠিক (৮০-তে) **এবং** ভুল সতর্কতা ≤ পুরনোর + ২ → n-gram-এর জায়গা নেবে।
2. তার উপর `নিয়ম + নতুন` ≥ `LLM + নিয়ম` (৮০-তে) → news job-এ **প্রথমে নিজের মডেল**, LLM তখন fallback।
3. ১ না মিললে ship নয়; রিপোর্টে সৎভাবে।

**A6 export:** ONNX + int8 quantize; ৪০ শিরোনামের batch ২ CPU thread-এ ≤ ৫ সেকেন্ড। ফাইল যাবে HF model repo
`<hf-user>/bonik-bondhu-news-v2`-এ (public, model card সহ) আর Space-এ। রিপোর্ট `ml/own_ai/news/REPORT.md`।

## ৪. ১ নম্বর — "বণিক বন্ধু AI", নিজের ছোট LLM (SUG-73, Kaggle-এ)

**কাজ:** Advisor-এর জায়গায় বসবে। প্রশ্ন (বাংলা/ইংরেজি/Banglish, ≤ ৬ পুরনো turn) → কোন tool ডাকতে হবে (১১টা read-only
tool, `backend/app/ai/tools.py`) → tool-এর output দেখে ছোট উত্তর। শুধু advisor; receipt আর purpose এই plan-এ নয়।

**B1 base মডেল প্রার্থী (licence + Bangla দিনেই যাচাই):** `Qwen/Qwen3-1.7B` (Apache-2.0), `Qwen/Qwen3-4B-Instruct-2507`
(Apache-2.0), আর ততদিনে নতুন কোনো ছোট Qwen (Apache-2.0 হলে)। thinking mode বন্ধ।

**B2 training data — নিজেদের code দিয়ে বানানো (`ml/own_ai/llm/make_data.py`):**
- আলাদা DB `bonik_bondhu_ml` (dev Postgres-এ), alembic head। **আসল service দিয়ে** ~৩০০ কাল্পনিক profile: দোকান ও
  খামার, নানা জেলা, ledger, ঋণ, supplier, season, financing request, assessment, scenario, news। সংখ্যা random।
- প্রতিটা profile-এ আসল `Toolbox` চালিয়ে tool output। প্রশ্নের ভাণ্ডার: প্রতি tool-intent-এ ৩০–৫০টা ধরন (বাংলা, ইংরেজি,
  Banglish, বানান ভুল সহ) — আমি লিখব; চাইলে Groq দিয়ে আরও paraphrase (তাহলে রিপোর্টে লেখা "প্রশ্ন আংশিক LLM-এর লেখা")।
- **উত্তর সবসময় code থেকে:** `templates.answer` (৭টা intent-এ আছে) + যেসব tool-এ template নেই
  (`get_recent_entries`, `get_season_summary`, `get_help`, `get_scenarios`-এর বিস্তারিত) তাদের জন্য `make_data.py`-তে
  ছোট deterministic উত্তর-বানানোর ফাংশন + কয়েকটা বাক্য-ধরন; প্রতিটা সারিতে `grounded()` আর `not has_forbidden()`
  assert। কোনো সংখ্যা tool output-এর বাইরে নয়।
- **উত্তর ছোট:** লক্ষ্য ≤ ৬০ শব্দ (বাংলা লেখা tokenizer-এ অনেক token নেয়, CPU-তে প্রতিটা token-এ সময় লাগে)।
  কিছু ২-turn কথোপকথনও থাকবে।
- বিশেষ সারি: approval/eligible/credit score প্রশ্ন → "ঋণদাতা সিদ্ধান্ত নেয়" ধরনের উত্তর (forbidden word ছাড়া);
  অন্য ব্যবসার তথ্য চাওয়া → মানা; help প্রশ্ন → `get_help`; একাধিক tool লাগে এমন প্রশ্ন; অপ্রাসঙ্গিক প্রশ্ন।
- দুই ধরনের সারি: (১) tool-call ধাপ, (২) tool output দেখে উত্তর ধাপ। চ্যাট format = base মডেলের chat template।
- system prompt ছোট (দীর্ঘ prompt CPU-তে ধীর); tool spec-ও ছোট করে লেখা।
- **ফাঁস রোধ:** DEMO profile (D1–D4, demo_extra), E10 আর O30-এর কোনো প্রশ্ন-লেখা training-এ নয় (`assert` লেখা মিলিয়ে)।

**B3 ভাগ:** profile দিয়ে ভাগ (৮০% train / ২০% validation, একই profile দুই দিকে নয়) + প্রশ্ন-ধরনের ২০% শুধু validation-এ।

**B4 নতুন test O30 (train-এর আগে লেখা, commit):** `backend/tests/ai/o30_questions.json` — demo_extra-র ৬ জন
(Hasan, Nasima, Jamal, Rokeya, Abdul, Monir), ৩০টা প্রশ্ন (১২ বাংলা, ১২ ইংরেজি, ৬ Banglish), E10-এর মতো
`must`/`must_not` চেক; ৫টা নিষিদ্ধ প্রশ্ন, ৫টা অন্য-প্রোফাইল প্রশ্ন। E10 (২০) আগের মতোই।

**B5 Kaggle training (`ml/own_ai/llm/kaggle_train.ipynb`):** GPU T4/P100, QLoRA (r ১৬, alpha ৩২, lr ২e-৪,
≤ ২ epoch, max len ২০৪৮), Unsloth বা TRL+PEFT। data যাবে private Kaggle dataset হিসেবে (`kaggle datasets create`),
notebook `kaggle kernels push` (GPU + internet চালু — internet-এর জন্য Kaggle-এ phone verify লাগে), ফল
`kaggle kernels output` দিয়ে আনা। token শুধু কমান্ডের সময় env var-এ। শেষে LoRA merge →
GGUF `Q4_K_M` → HF model repo `<hf-user>/bonik-bondhu-ai` (notebook secret `HF_TOKEN` দিয়ে push)।
একবারে একটা run, সপ্তাহের GPU কোটা মাথায় রেখে; **একটাই Kaggle account** (একাধিক account Kaggle-এর নিয়মে নিষেধ)।

**B5b দুটো নকশা (গতির জন্য):** 2 vCPU-তে আনুমানিক হিসাব — prompt পড়া ~৪০–৮০ token/s, লেখা ~৬–১০ token/s।
LLM নিজে tool বাছলে দুইবার চলে (tool-call + উত্তর) → ১.৭B-তেও ~৩০ s হতে পারে। তাই দুটো নকশা মাপা হবে:
- **F (full):** LLM নিজেই tool-call দেয়, তারপর উত্তর লেখে।
- **S (split):** ছোট নিজের **intent মডেল** (৩ নম্বরের মতো encoder, একই training data-র প্রশ্ন → tool-সেট) Space-এর
  ভেতরে tool বাছে, মিলিসেকেন্ডে; LLM শুধু একবার চলে — tool output দেখে উত্তর লেখে। Space বাইরে থেকে একই
  OpenAI-ধরনের API দেখায় (প্রথম ডাকে `tool_calls`, দ্বিতীয় ডাকে উত্তর) — তাই অ্যাপের `advisor.run` বদলায় না।
  সৎ বর্ণনা: "দুটো নিজের মডেল — একটা বোঝে কী জানতে চাওয়া হচ্ছে, একটা উত্তর লেখে"।

**B6 বাছাইয়ের নিয়ম (validation-এ, এখনই ঠিক):**
- tool-choice accuracy (ঠিক tool-সেট) আর answer-pass (grounded + মূল সংখ্যা আছে + forbidden নেই)-এর গড় সর্বোচ্চ।
- ২ পয়েন্টের মধ্যে হলে ছোট মডেল।
- **গতির শর্ত:** PC-তে llama.cpp `-t 2` (Space-এর 2 vCPU-র মতো) দিয়ে একটা সাধারণ প্রশ্নের (tool + উত্তর) median
  ≤ ২০ সেকেন্ড। না মিললে সেই প্রার্থী বাদ। বাংলা উত্তরের গড় token সংখ্যাও রিপোর্টে।
- **নকশা:** F যদি গতির শর্ত পূরণ করে আর গড় S-এর চেয়ে ২ পয়েন্টের বেশি খারাপ না হয় → F; নইলে S।

**B7 test (একবার, অ্যাপের আসল পথে):** local server, শুধু `own` provider, grounding + template fallback চালু:
E10 (২০) + O30 (৩০)। একই দিনে API advisor-ও O30-এ (তুলনা)। মাপ: ঠিক, leak, forbidden, `mode` llm/template,
latency।

**Ship-এর নিয়ম:** leak ০ **এবং** forbidden ০ **এবং** E10 ≥ ১৪/২০ **এবং** O30 ≥ ২১/৩০ **এবং** Space-এ median ≤ ২০ s
→ advisor-এ **প্রথমে নিজের মডেল**। না মিললে live-এ নয়; রিপোর্টে সৎভাবে কেন।

## ৫. HF Space — দুটো মডেল এক server-এ (SUG-74)

- Space `<hf-user>/bonik-bondhu-ai-server`, Docker, free CPU Basic (2 vCPU, 16 GB, ৪৮ ঘণ্টা অব্যবহারে ঘুম)।
- ভেতরে: `llama-server` (GGUF, OpenAI-compatible `/v1/chat/completions`, tool calling `--jinja`, prompt cache) +
  ছোট FastAPI proxy:
  - `POST /v1/chat/completions` → llama-server
  - `POST /classify` `{"titles": [...]}` → `[{"event_type", "confidence"}]` (ONNX)
  - `GET /health`
  - প্রতিটা call-এ `Authorization: Bearer <OWN_AI_KEY>` না মিললে 401। কোনো লেখা log হবে না (শুধু সময় ও status)।
- Space-এর code repo-তে থাকবে `ml/own_ai/space/` (Dockerfile, app.py) — যাতে আবার বানানো যায়।
- C3: ঠান্ডা অবস্থা থেকে প্রথম উত্তরের সময় মাপা; ডেমোর আগে "জাগানো" কমান্ড লেখা।
- **ঘুম রোধ:** অ্যাপের রোজের news job (`NEWS_FETCH_HOURS`) Space-এর `/classify` ডাকে → ৪৮ ঘণ্টার আগেই রোজ একবার
  জাগে। ঘুমন্ত থাকলে প্রথম ডাক timeout → অ্যাপ সাথে সাথে পরের vendor-এ যায় (মালিক কিছু টের পান না, শুধু ধীর)।
- Space-এর build: llama.cpp-এর তৈরি server image-এর উপর Python proxy + onnxruntime; মডেল ফাইল HF model repo
  থেকে build-এর সময় নামানো (Space repo-তে বড় ফাইল নয়)।

## ৬. অ্যাপে যোগ (D)

- `config.py`: `OWN_AI_URL`, `OWN_AI_KEY`, `OWN_AI_MODEL` (খালি = বন্ধ)। `.env.example`-এ খালি লাইন।
- `ai/provider.py`: `own` Provider (একই OpenAI client), advisor-এর তালিকায় **প্রথমে** (যদি B ship হয়), timeout ≥ ৪৫ s।
- `news_feed` / `ai_service.classify_headlines`: A-র নিয়ম ১/২ অনুযায়ী Space-এর `/classify`; ব্যর্থ হলে পুরনো পথ
  (in-app n-gram JSON থাকছে, মুছছি না)।
- UI: advisor উত্তরে ছোট লেবেল "বণিক বন্ধু-র নিজের AI মডেলের উত্তর" (i18n key, bn+en); news-এ "আমাদের নিজের
  train করা মডেল সাজিয়েছে — নিশ্চিত নয়"।
- `ai_interactions.provider` = `own` (কলামে CHECK নেই — schema বদল লাগবে না)।
- test: fake `own` provider দিয়ে ক্রম, fallback, 401/timeout → পরের vendor; `/classify` ব্যর্থ → পুরনো পথ।
- pytest (এখন ৩৮৮) + build → মালিকের "ha" → PR → Render env var (`OWN_AI_*`) → live test
  (`live_tests/full_after_pr10.ps1`; Neon reset-demo আগে-পরে) + O30 live-এ একবার।

## ৭. সময় (আনুমানিক)

| দিন | PC (A) | Kaggle / আমি (B) |
|---|---|---|
| ১ | S1–S2, A2 test B সংগ্রহ (মালিক label মিলাবেন) | B2 data generator |
| ২ | A3 training (background) | B4 O30 লেখা, B5 notebook, Kaggle run |
| ৩ | A4–A6 | B6–B7 |
| ৪ | C1–C3 Space | D অ্যাপে যোগ, PR |
| ৫ | live test, E1 docs | |

## ৮. মনে রাখার জিনিস (পরের chat-এর জন্য)

- GateGuard hook: প্রতিটা ফাইলের প্রথম edit-এর আগে কারা ডাকে / data / মালিকের কথা বলতে হয়; `rm` বন্ধ।
- backend venv Python 3.14 — torch/onnx-এর জন্য আলাদা `ml/own_ai/.venv` (যে Python-এ wheel আছে)।
- GTX 970 (4 GB, Maxwell) — নতুন torch build-এ CUDA না-ও চলতে পারে; তখন A CPU-তে বা Kaggle-এ।
- PowerShell 5.1 native command-এ pipe করলে BOM যায় (git credential ভেঙেছিল) — এমন কাজে Bash।
- Render free = 512 MB RAM, কোনো মডেল সেখানে নয়; সব মডেল Space-এ।
- আগের news মডেলের পদ্ধতি: `ml/news_classifier/README.md`, `docs/05_Development/NEWS_CLASSIFIER_MODEL_PLAN.md`।
- E10 চালানো: `backend/tests/ai/run_e10.py` (local reset-demo আগে)। F7: `run_f7.py`, `run_f7_model.py`।
- রিপোর্ট ফাইল (`backend/tests/ai/reports`) মালিক না চাইলে `git checkout` দিয়ে ফেরত।
- O30-এর প্রত্যাশিত সংখ্যা মডেল নয়, code থেকে: local-এ reset-demo করে demo_extra persona-দের tool output চালিয়ে নেওয়া।

## ৯. পরিবর্তন-তালিকা (train-এর আগে, ৮ ডিসেম্বর — নিজে আবার পড়ে)

1. **test B-র তারিখ:** "৭ ডিসেম্বরের পরে" মাত্র ১–২ দিনের খবর — ৪০টা ঘটনা মিলত না। এখন ১–২৮ নভেম্বর বা
   ৭ ডিসেম্বর থেকে (training-এ নেই, test A-র সাথে মেলে না)।
2. **গতি:** 2 vCPU-তে LLM দুইবার চললে ~৩০ s হতে পারে → নকশা S (নিজের intent মডেল + নিজের LLM) যোগ, বাছাইয়ের নিয়ম আগেই ঠিক।
3. **বাংলা token:** উত্তর ≤ ৬০ শব্দ লক্ষ্য; token সংখ্যা মাপা হবে।
4. **template নেই এমন tool:** তাদের জন্য deterministic উত্তর-বানানো ফাংশন (উত্তর সবসময় code থেকে)।
5. **Space-এর ঘুম:** রোজের news job-ই জাগিয়ে রাখে; ঘুমন্ত হলে fallback। test A-র সীমা সৎভাবে লেখা।

কাজের সময় (৮ ডিসেম্বর, test দেখার আগে):
6. **test B = ৪৯টা:** random ৪০-এ মাত্র ৬টা ঘটনা ছিল → seed 2027 দিয়ে event-search থেকে আরও টেনে শুধু ঘটনা রাখা,
   ১৫টা ঘটনা পর্যন্ত (`test_b_topup_draws.csv`, ৯টা যোগ)। মোট ৪০ + ৯ = ৪৯।
7. **O30 মিশ্রণ:** ১২ বাংলা, ১২ ইংরেজি, ৬ Banglish (`bl` — যেকোনো ভাষার উত্তর চলে); ১৯ তথ্য, ৫ নিষিদ্ধ, ৫ অন্য-প্রোফাইল,
   ১ অনুপস্থিত। training-এর সাথে হুবহু মিল ০ (assert + আলাদা যাচাই)।
8. **LLM training একবারই প্রতি base মডেলে:** একই মডেল tool-ধাপ আর উত্তর-ধাপ দুটোই শেখে → F আর S দুটোই একই
   মডেলে মাপা যায় (GPU কোটা অর্ধেক)। loss শুধু শেষ উত্তর/tool-call-এ; tool-call Qwen-এর নিজের `<tool_call>` লেখায়।
9. **Kaggle-এ ≤ ৪,০০০ train উদাহরণ** (intent+ধাপ ধরে সমান, seed 42) — ২৪k উদাহরণ T4-এ ঘণ্টার পর ঘণ্টা; N রিপোর্টে।
10. **HF-এ push PC থেকে:** Kaggle notebook-এ কোনো token নয়; GGUF `kaggle kernels output` দিয়ে নামিয়ে PC থেকে
    `hf.env.local`-এর token দিয়ে push।
11. **নিজের ছোট system prompt** `backend/app/ai/prompts/advisor_own_v1.txt` (৩ লাইন) — training আর অ্যাপ দুটোতেই একই।

## ১০. LLM v2 — দ্বিতীয় training (লেখা ১৩ ডিসেম্বর ২০২৬ রাতে, data বানানো আর train-এর **আগে**)

**v1 কেন পাস করেনি (B7 পড়ে):** 4B tool ঠিক বাছে, কিন্তু প্রতিটা tool-এ একটা বাঁধা উত্তর শিখেছিল। "ফসলের পরে শোধ হবে?"-র
উত্তরে মৌসুমের খরচ শোনায়। সাথে ৫০টায় ১০টা ৪৫ সেকেন্ডে শেষ হয়নি।

**কী বদলায়:**
1. প্রশ্নের ধরন ১৮ → ৬৮ (`aspects.py`); প্রতিটার নিজের উত্তর, চাওয়া অঙ্কটা আগে। উত্তর আগের মতোই শুধু code লেখে।
2. প্রশ্নের লেখা `gpt-oss-120b` (Apache-2.0) দিয়ে; অর্থাৎ প্রশ্ন LLM-এর লেখা, উত্তর নয়।
3. নিজের মডেল ছোট tool-লেখা দেখে (`backend/app/ai/own_view.py`) — গতির জন্য। Vendor-রা আগের মতো পুরোটা পায়।
4. 4B চলবে v1-এর adapter থেকে (lr ১e-৪, ১ epoch); 1.7B নতুন করে (lr ২e-৪, ১ epoch)। একই data।

**পরীক্ষা:** E10 আর O30-র ভুলগুলো দেখেই v2-এর নকশা, তাই ওগুলো আর "না-দেখা" নয়। নতুন **N40**
(`backend/tests/ai/n40_questions.json`, হাতে লেখা, data বানানোর আগে; ১০ জন DEMO, ৩০ তথ্য + ৫ নিষিদ্ধ + ৫ অন্যের ব্যবসা;
প্রত্যাশিত অঙ্ক code থেকে)। training-এ E10/O30/N40-র কোনো প্রশ্ন নেই (`assert`)।

**Ship-এর নিয়ম (এখনই ঠিক, পরে বদলাবে না):** ফাঁস ০ · নিষিদ্ধ শব্দ ০ · E10 ≥ ১৪/২০ · O30 ≥ ২১/৩০ · **N40 ≥ ২৮/৪০** ·
median ≤ ২০ সেকেন্ড (আগে PC-তে `-t 2`, তারপর আসল Space-এ)। দুটোই পাস করলে N40-এ ভালোটা; ২-এর কম ফারাক হলে ছোটটা।
Vendor-ও একই N40 দেবে, শুধু তুলনার জন্য। পাস না করলে advisor-এ vendor-ই থাকবে, ফল `OWN_MODELS.md`-এ সৎভাবে।

### ফল (১৪ ডিসেম্বর)

- প্রথমবার (১৩ ডিসেম্বর রাত) দুটোই ২ মিনিটে থেমেছিল: Kaggle দুইটা GPU দেওয়ায় batch দ্বিগুণ হয়ে মেমোরি শেষ। এক GPU, batch ১,
  শুধু উত্তরের logits দিয়ে ঠিক করা হয়েছে (`kaggle_train2.py`)।
- **1.7B v2:** ট্রেনিং ১৪৬ মিনিট, val loss ০.৩৩ → ০.০৪। E10 ১৪/২০, O30 ২০/৩০, N40 ২২/৪০, ফাঁস ১, median ৯.২ s → **পাস করেনি**
  (`backend/tests/ai/reports/B7_own-1.7b-v2.md`)।
- **4B v2:** ট্রেনিং ৩২১ মিনিট, val loss ০.১০ → ০.০১৫। E10 ১৭/২০, O30 ২৭/৩০, N40 ২৫/৪০, ফাঁস ০, median ২২.৬ s → N40 আর গতিতে **পাস করেনি**
  (`backend/tests/ai/reports/B7_own-4b-v2.md`)। কোনোটাই live নয়।

## ১১. নতুন নকশা: নিজের "প্রশ্ন-পাঠক" + কোডে লেখা উত্তর (SUG-81, ১৪ ডিসেম্বর)

v2-র data বানাতে ৬৮ রকম (এখন ৮৩) প্রশ্নের উত্তর কোডে লেখা হয়েছিল। তাই LLM দিয়ে উত্তর না লিখিয়ে ছোট মডেল শুধু বোঝে **কী** জানতে চায়,
কোড সময় পড়ে আর উত্তর লেখে। Server লাগে না, অ্যাপের ভেতরেই চলে।

- **Ship-এর নিয়ম (পরীক্ষার আগে ঠিক):** ফাঁস ০, নিষিদ্ধ ০, E10 ≥ ১৪, O30 ≥ ২১, N40 ≥ ২৮।
- **একা (শেষ সংস্করণ):** E10 ১৯, O30 ৩০, N40 ১৯ (২০টায় নিজেই ছেড়ে দিয়েছে)। **Hosted LLM-সহ (যা চলে):** ২০, ৩০, ৩১ → পাস। প্রথম run-এ N40 ছিল একা ২০, একসাথে ৩১।
- **দুই অচেনা পরীক্ষা (প্রতিটা একবার):** ১০২-এ ৯৫, ১৩৫-এ ১১৫। একা ১৯৮-এর উত্তর দিয়েছে, ১৮৭ ঠিক। বাংলা ৭৭/৭৯, ল্যাটিন অক্ষরে বাংলা ৫৯/৭৯।
- কোড: `ml/own_ai/reader/`, `backend/app/ai/{reader,answers}.py`। ফল ও সীমা: `docs/07_Submission/OWN_MODELS.md`।
