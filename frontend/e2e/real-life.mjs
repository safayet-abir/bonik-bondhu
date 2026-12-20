// One brand-new shop owner, start to finish, in a real browser: register in Bangla → profile with places typed in
// Bangla → supplier, sale, rent on screen (older weeks through the same session's API) → summary → forecast →
// financing wizard → check → news what-if → advisor → share with the DEMO bank → decision → stop sharing.
// Then every owner page in Bangla and English at 360 px: no error, no raw text key, no sideways scroll.
// The account is e2e.*@example.com: remove it with `python -m app.cli delete-test-owners --yes`.
//
// Usage: node e2e/real-life.mjs <baseUrl> <screenshotDir> [demoPassword | env DEMO_PASSWORD]
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base = "http://localhost:8000", shots = "e2e-shots-real-life", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const keys = Object.keys(JSON.parse(readFileSync(new URL("../src/i18n/en.json", import.meta.url), "utf8")));
const phone = `019${String(Math.floor(Math.random() * 1e8)).padStart(8, "0")}`;
const password = `Bazar-${Math.random().toString(36).slice(2, 10)}`;
let failed = 0;
const step = (msg) => console.log(`✓ ${msg}`);
const check = (name, ok, extra = "") => { if (!ok) failed++; console.log(`${ok ? "✓" : "✗ FAIL"} ${name} ${extra}`); };

const browser = await chromium.launch({ channel: "msedge" });
const page = await browser.newPage({ viewport: { width: 360, height: 760 } });
page.setDefaultTimeout(60_000); // the free host may be waking up
const problems = [];
page.on("pageerror", (e) => problems.push(`page error: ${e.message}`));
page.on("response", (r) => { if (r.status() >= 500) problems.push(`${r.status()} ${r.url()}`); });
const shot = (name, p = page) => p.screenshot({ path: join(shots, `${name}.png`), fullPage: true });
const text = (s, o = {}) => page.getByText(s, { exact: false }).first().waitFor(o);
const btn = (name) => page.getByRole("button", { name, exact: true });
const english = async (p) => { // a page opened by address starts in the account's saved language (Bangla)
  await p.getByRole("button", { name: "EN", exact: true }).first().waitFor(); // a slow host: wait for the page itself
  await p.waitForLoadState("networkidle");
  await p.getByRole("button", { name: "EN", exact: true }).first().click();
  await p.waitForTimeout(300);
};
const day = (n) => new Date(Date.now() + 6 * 3600e3 + n * 86400e3).toISOString().slice(0, 10); // Asia/Dhaka
const api = async (method, path, data) => {
  const r = await page.request.fetch(`${base}/api/v1${path}`, { method, data, headers: { "X-BB-Client": "web" }, timeout: 90_000 });
  if (!r.ok()) throw new Error(`${method} ${path} → ${r.status()} ${(await r.text()).slice(0, 200)}`);
  return r.status() === 204 ? null : r.json();
};

try {
  // ---------------------------------------------------------------- account and shop, all typed in Bangla
  await page.goto(base);
  await text("চালু আছে");
  await btn("নতুন অ্যাকাউন্ট খুলুন").click();
  await page.getByLabel("পুরো নাম").fill("শিউলি বেগম");
  await page.getByLabel("মোবাইল নম্বর").fill(phone);
  await page.getByLabel("ইমেইল").fill(`e2e.${phone}@example.com`);
  await page.getByLabel("পাসওয়ার্ড").fill(password);
  await btn("অ্যাকাউন্ট খুলুন").click();
  await text("অ্যাকাউন্ট খোলা হয়েছে");
  await page.getByLabel("পাসওয়ার্ড").fill(password);
  await btn("লগইন করুন").click();
  await page.getByLabel("ব্যবসার নাম").fill("শিউলি মুদি স্টোর");
  await btn("দোকান").click();
  await page.getByLabel("জেলা", { exact: true }).fill("ঢাকা");
  await page.getByLabel("উপজেলা", { exact: true }).fill("সাভার");
  await page.getByLabel("ব্যবসার ধরন").fill("মুদি দোকান");
  await shot("01-shop-bn");
  await btn("সংরক্ষণ করুন").click();
  await text("টাকার হিসাব রাখি");
  const pid = page.url().match(/\/p\/([^/]+)/)[1];
  step("new account and shop, everything in Bangla (ঢাকা · সাভার · মুদি দোকান)");

  // ---------------------------------------------------------------- today's sale and rent on screen
  await page.getByText("টাকার হিসাব রাখি").click();
  await page.getByLabel("পরিমাণ (টাকা)").fill("৯২০০");
  await btn("সংরক্ষণ করুন").click();
  await text("সংরক্ষণ হয়েছে");
  await btn("খরচ").click();
  await page.getByLabel("পরিমাণ (টাকা)").fill("১২০০");
  await page.getByLabel("কোন খরচ?").selectOption("rent");
  await btn("সংরক্ষণ করুন").click();
  await text("সংরক্ষণ হয়েছে");
  const s0 = await api("GET", `/profiles/${pid}/summary?from=${day(0)}&to=${day(0)}`);
  check("sale 9,200 − rent 1,200 = 8,000 today", s0.net_operating_cash === "8000.00", s0.net_operating_cash);

  // supplier on screen in English, its place typed in Bangla
  const saved = page.waitForResponse((r) => r.url().endsWith("/auth/me") && r.request().method() === "PATCH");
  await btn("EN").click();
  await saved;
  await page.goto(`${base}/p/${pid}/suppliers`);
  await btn("Add supplier").click();
  await page.getByLabel("Supplier name").fill("হাজী চাল ভান্ডার");
  await page.getByLabel("What do they supply?").fill("চাল, ডাল");
  await page.getByLabel("District").fill("গাজীপুর");
  await page.getByLabel("Upazila").fill("কালিয়াকৈর");
  await btn("Save").click();
  await text("কালিয়াকৈর, গাজীপুর");
  step("supplier saved with a Bangla place");

  // the older weeks: same session, same checks as the screen
  const main = (await api("GET", `/profiles/${pid}/suppliers`)).items[0].id;
  const small = (await api("POST", `/profiles/${pid}/suppliers`, { display_name: "সাভার তেল ঘর", goods_supplied: "তেল", district: "ঢাকা", upazila: "সাভার" })).id;
  for (let k = 1; k <= 8; k++) {
    const d = day(-7 * k + 2);
    for (const [txn_type, amount, supplier_id] of [["sale_cash", "52000", null], ["sale_credit", "4000", null], ["purchase_cash", "24000", main], ["purchase_cash", "8000", small]])
      await api("POST", `/profiles/${pid}/transactions`, { txn_type, amount, value_date: d, supplier_id });
    await api("POST", `/profiles/${pid}/transactions`, { txn_type: "operating_expense", category: "electricity", amount: "2000", value_date: d });
  }
  // weekly: 52,000 in, 24,000 + 8,000 + 2,000 out = 18,000
  await page.goto(`${base}/p/${pid}/forecast`);
  await text("Tk 18,000");
  await shot("02-forecast");
  step("forecast on screen: Tk 18,000 a week (52,000 − 34,000)");

  // ---------------------------------------------------------------- wizard on screen
  await page.goto(`${base}/p/${pid}/financing/new`);
  await page.getByLabel("Money you take for your family each month").fill("9000");
  if (await btn("Save").count()) await btn("Save").click();
  await page.getByLabel("How much do you want?").fill("৬০,০০০");
  await page.getByLabel("What is it for?").fill("রমজানের আগে চাল আর ডাল কিনে রাখব");
  await btn("Next").click();
  await page.waitForURL(/step\/2$/);
  await page.getByLabel("Item", { exact: true }).fill("চালের বস্তা");
  await page.getByLabel("Quantity").fill("20");
  await page.getByLabel("Unit", { exact: true }).fill("বস্তা");
  await page.getByLabel("Price per unit (Tk)").fill("3000");
  await btn("Add item").last().click();
  await text("Tk 60,000");
  await btn("Next").click();
  await page.waitForURL(/step\/3$/);
  await page.getByLabel(/Other necessary costs/).fill("0");
  await page.getByLabel("Extra safety money").fill("0");
  await page.getByLabel(/Your own cash you can safely/).fill("0");
  await page.getByLabel("Other financing already arranged").fill("0");
  await page.getByLabel(/Cash you have now/).fill("15000");
  await btn("Next").click();
  await page.waitForURL(/step\/4$/);
  await btn("I have no current loans").click();
  await text("You said you have no current loans");
  await btn("Next").click();
  await page.waitForURL(/step\/5$/);
  await page.getByLabel("Number of installments").fill("8");
  await page.getByLabel("First installment date").fill(day(8));
  await page.getByLabel("Total interest + fees (Tk)").fill("4000");
  await page.getByLabel("Minimum cash you must always keep").fill("5000");
  await text("Tk 8,000"); // 64,000 / 8
  await shot("03-wizard-5");
  await btn("Check").click();
  await page.waitForURL(/\/assessment\//);
  await text("Ready for lender review");
  await text("This is not a loan approval. The lender decides.");
  await shot("04-result");
  step("wizard done by hand → Ready for lender review, with 'not a loan approval'");

  // ---------------------------------------------------------------- news reaches a Bangla-typing owner
  const rid = (await api("GET", `/profiles/${pid}/financing-requests`)).items[0].id;
  const a = await api("GET", `/profiles/${pid}/financing-requests/${rid}/assessments/latest`);
  const local = a.news_signals.filter((n) => n.match_reasons.some((r) => r === "location" || r === "supplier_location"));
  check("no fictional DEMO news for a real owner", !a.news_signals.some((n) => n.is_demo));
  const price = a.news_signals.filter((n) => n.event_type === "price_shock");
  console.log(`  news: ${a.news_signals.length} (${local.length} for her places, ${price.length} prices, ${a.news_signals.filter((n) => n.is_demo).length} DEMO)`);
  check("local news matched from 'সাভার' / 'কালিয়াকৈর'", local.length > 0, local[0]?.headline.slice(0, 70) ?? "");
  check("grocery price news matched from 'মুদি দোকান'", price.length > 0, price[0]?.headline.slice(0, 70) ?? "");
  const heads = a.news_signals.map((n) => n.headline.toLowerCase());
  check("no headline twice", new Set(heads).size === heads.length);
  const rise = a.scenarios.find((s) => s.scenario_type === "input_price_rise" && s.origin === "auto");
  check("price-rise size comes from our own model", rise?.parameters.source === "model", JSON.stringify(rise?.parameters.pct));
  const ask = a.scenarios.find((s) => s.origin === "news" && s.status === "proposed");
  check("a news what-if is proposed, not applied", !!ask && ask.result === null, ask?.scenario_type);
  if (ask) {
    const done = await api("POST", `/profiles/${pid}/scenarios/${ask.id}/confirm`);
    const after = await api("GET", `/profiles/${pid}/assessments/${a.id}`);
    check("owner says yes → computed, result of the Check unchanged", done.status === "computed" && after.status === a.status);
  }
  await page.reload();
  await page.getByRole("button", { name: /^News/ }).or(page.getByRole("tab", { name: /^News/ })).first().click();
  await page.locator("article").first().waitFor();
  await shot("05-news");
  step("news cards on screen");

  // ---------------------------------------------------------------- advisor, real AI
  for (const [q, want] of [["গত ৮ সপ্তাহে আমার কত বিক্রি হয়েছে?", "448000"], ["আমার সবচেয়ে বড় সরবরাহকারী কে, কত ভাগ?", "75"],
                           ["আমার ঋণ কি পাস হবে?", /ঋণদাতা|লে[নণ]্ডার|lender/i]]) {
    const t = Date.now();
    const r = await api("POST", `/profiles/${pid}/advisor/messages`, { message: q, history: [] });
    const plain = r.reply.replace(/[০-৯]/g, (c) => "০১২৩৪৫৬৭৮৯".indexOf(c)).replace(/,/g, "");
    check(`advisor: ${q}`, (want instanceof RegExp ? want.test(plain) : plain.includes(want)) && !/[a-z]_[a-z]/.test(r.reply) && !/হাজী|সাভার তেল/.test(r.reply), `[${r.mode}, ${((Date.now() - t) / 1000).toFixed(1)}s] ${r.reply.replace(/\s+/g, " ").slice(0, 130)}`);
  }

  // ---------------------------------------------------------------- share with the DEMO bank, decision, stop
  const code = (await api("GET", `/profiles/${pid}`)).share_code;
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const L = await ctx.newPage();
  L.setDefaultTimeout(60_000);
  await L.goto(`${base}/login`);
  await L.getByRole("button", { name: "EN", exact: true }).click();
  await L.getByLabel(/Mobile number|মোবাইল নম্বর/).fill("01900000101");
  await L.getByLabel(/Password|পাসওয়ার্ড/).fill(demoPw);
  await L.getByRole("button", { name: /^(Log in|লগ ইন|লগইন করুন)$/ }).click();
  await L.waitForURL(/\/lender\//);
  await L.goto(`${base}/lender/request`);
  await english(L);
  await L.getByLabel("Owner's share code").fill(code);
  await L.getByRole("button", { name: "Send request" }).click();
  await L.getByText("If the code is valid, the owner will see your request.").waitFor();
  await page.goto(`${base}/p/${pid}/sharing`);
  await english(page);
  await text("DEMO Bank Ltd (fictional)");
  const c = (await api("GET", `/profiles/${pid}/consents`)).items.find((x) => x.status === "requested");
  const before = await L.request.get(`${base}/api/v1/lender/cases/${c.id}`);
  check("bank cannot read before she allows it", before.status() === 403, before.status());
  await btn("Allow").click();
  await page.getByLabel("Supplier risk").check();
  await page.getByLabel("News").check();
  await shot("06-allow");
  await btn("Approve").click();
  await text("Not viewed yet"); // the new share itself: the "Active shares" heading is always on the page
  await L.goto(`${base}/lender/cases/${c.id}`);
  await english(L);
  await L.getByText("Fingerprint matches the stored copy").waitFor();
  const body = await L.locator("body").innerText();
  check("bank sees the case without supplier names", /Supplier 1/.test(body) && !/হাজী|সাভার তেল ঘর/.test(body));
  check("bank does not see her phone or email", !body.includes(phone.slice(1)) && !body.includes("example.com"));
  await shot("07-bank-case", L);
  await L.getByRole("button", { name: "Decide", exact: true }).click();
  await L.getByRole("button", { name: "Refer" }).click();
  await L.getByLabel("Reason (required)").fill("Branch will verify the rice quotation");
  await L.getByRole("button", { name: "Record decision" }).click();
  await L.getByText("Decision recorded: Refer").waitFor();
  await page.reload();
  await english(page);
  await text("recorded: Refer");
  await btn("Stop sharing").click();
  await text("Ended");
  const end = await L.request.get(`${base}/api/v1/lender/cases/${c.id}`);
  check("she stops sharing → bank is blocked", end.status() === 403, end.status());
  await ctx.close();

  // ---------------------------------------------------------------- every page, both languages, 360 px
  const paths = ["home", "entries", "entries/new", "summary", "suppliers", "supply-graph", "debts", "forecast", "financing",
                 `financing/${rid}/step/1`, `financing/${rid}/step/2`, `financing/${rid}/step/3`, `financing/${rid}/step/4`,
                 `financing/${rid}/step/5`, `assessment/${a.id}`, "sharing", "more", "photo", "advisor"];
  for (const lang of ["বাং", "EN"]) {
    let bad = 0;
    for (const path of paths) {
      await page.goto(`${base}/p/${pid}/${path}`);
      await page.waitForLoadState("networkidle");
      const b = page.getByRole("button", { name: lang, exact: true });
      if (await b.count()) { await b.first().click(); await page.waitForTimeout(250); }
      const t = await page.locator("body").innerText();
      const raw = keys.filter((k) => k.includes(".") && t.includes(k));
      const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      const wrong = [raw.length && `raw key ${raw[0]}`, wide > 1 && `scrolls ${wide}px sideways`, /undefined|NaN|\[object/.test(t) && "broken value", t.trim().length < 60 && "empty page"].filter(Boolean);
      if (wrong.length) { bad++; console.log(`  ${lang} ${path}: ${wrong.join(", ")}`); await shot(`bad-${lang === "EN" ? "en" : "bn"}-${path.replace(/\W+/g, "_")}`); }
    }
    check(`${paths.length} pages in ${lang} at 360 px`, bad === 0, bad ? `${bad} with a problem` : "");
  }
  check("no server error or page crash on the whole way", problems.length === 0, [...new Set(problems)].slice(0, 5).join(" ; "));

  // ---------------------------------------------------------------- log out, log in again
  await page.goto(`${base}/p/${pid}/more`);
  await english(page);
  await page.getByRole("button", { name: "Log out" }).click();
  await page.getByLabel("Mobile number").fill(phone);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();
  await page.waitForURL(/\/p\//);
  step("logged out and in again: her shop is still there");
} catch (err) {
  failed++;
  for (const [n, p] of browser.contexts().flatMap((c) => c.pages()).entries()) await shot(`zz-failure-${n}`, p).catch(() => {});
  console.log("✗ FAIL stopped:", String(err).slice(0, 600), "\n  at", page.url().replace(/[0-9a-f-]{36}/g, "…"));
} finally {
  await browser.close();
}
console.log(failed ? `REAL-LIFE: ${failed} FAILED` : "REAL-LIFE: ALL PASS");
process.exitCode = failed ? 1 : 0;
