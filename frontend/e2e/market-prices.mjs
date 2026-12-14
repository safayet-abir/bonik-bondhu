// Government market prices (SUG-77) with the REAL government site: farm (own crop next to own plan), shop, search, another
// district, country average, English, wide screen. Needs internet; run reset-demo first.
// Usage: node e2e/market-prices.mjs <baseUrl> <screenshotDir> [demoPassword | env DEMO_PASSWORD]
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base = "http://localhost:8000", shots = "e2e-shots-market", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: "msedge" });
const step = (m) => console.log(`✓ ${m}`);
const check = (ok, m) => { if (!ok) throw new Error(m); step(m); };
const page = await (await browser.newContext({ viewport: { width: 360, height: 740 } })).newPage();
page.setDefaultTimeout(45_000);
page.on("pageerror", (e) => { console.log("page error:", e.message); process.exitCode = 1; });
const shot = (n, fullPage = false) => page.screenshot({ path: join(shots, `${n}.png`), fullPage });
const noSideScroll = async (m) => check(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), m);
try {
  await page.goto(`${base}/login`);
  await page.getByLabel("মোবাইল নম্বর").fill("01900000001");
  await page.getByLabel("পাসওয়ার্ড").fill(demoPw);
  await page.getByRole("button", { name: "লগইন করুন" }).click();
  await page.waitForURL(/\/profiles$/);
  const api = (path) => page.evaluate(async (u) => (await fetch(u)).json(), `/api/v1${path}`);
  const list = (await api("/profiles")).items;
  const farm = list.find((x) => x.activity_type === "crop_farm").id, shop = list.find((x) => x.activity_type === "shop").id;

  await page.goto(`${base}/p/${farm}/home`);
  await page.getByRole("button", { name: "বিক্রির আগে বাজারদর দেখুন" }).click();
  await page.getByRole("heading", { name: "সরকারি বাজারদর" }).waitFor();
  await page.getByRole("heading", { name: /^আমার ফসল:/ }).waitFor();
  const body = await api(`/profiles/${farm}/market-prices`);
  check(body.items.length > 20 && body.price_date <= new Date(Date.now() + 864e5).toISOString().slice(0, 10), `farm: ${body.items.length} goods, list of ${body.price_date} (${body.scope})`);
  check(body.crops[0].items.length > 0 && body.crops[0].plan, `own crop found, plan is ${body.crops[0].plan?.position} (${body.crops[0].plan?.market_low}-${body.crops[0].plan?.market_high})`);
  await page.getByText(/^আপনার ধরা দাম এখনকার পাইকারি দামের/).waitFor();
  await noSideScroll("360 px: no side scroll");
  await shot("01-farm-360"); await shot("02-farm-360-full", true);

  await page.getByLabel("পণ্যের নাম লিখে খুঁজুন").fill("আলু");
  check(await page.getByRole("listitem").filter({ hasText: "আলু" }).count() > 0, "search finds আলু");
  await page.getByLabel("পণ্যের নাম লিখে খুঁজুন").fill("xyz");
  await page.getByText("এই নামে বা ধরনে কিছু পাওয়া যায়নি।").waitFor();
  await page.getByLabel("পণ্যের নাম লিখে খুঁজুন").fill("");
  await page.getByLabel("জেলা", { exact: true }).selectOption(String(body.districts.find((d) => d.name_en === "Bogura").id));
  await page.getByText(/তারিখের দাম · বগু/).waitFor();
  step("another district: Bogura");
  await page.getByLabel("জেলা", { exact: true }).selectOption("0");
  await page.getByText(/তারিখের দাম · সারা দেশের গড়/).waitFor();
  step("country average");

  await page.goto(`${base}/p/${shop}/more`);
  await page.getByRole("link", { name: "সরকারি বাজারদর" }).click();
  await page.getByText(/তারিখের দাম ·/).waitFor();
  check(await page.getByRole("heading", { name: /^আমার ফসল:/ }).count() === 0, "shop has no crop box");
  await page.setViewportSize({ width: 1360, height: 850 });
  await shot("03-shop-desktop");
  await page.getByRole("button", { name: "EN", exact: true }).first().click();
  await page.getByRole("heading", { name: "Government market prices" }).waitFor();
  await shot("04-shop-english");
  const saved = page.waitForResponse((r) => r.url().endsWith("/auth/me") && r.request().method() === "PATCH");
  await page.getByRole("button", { name: /^বাং/ }).first().click();
  await page.getByRole("heading", { name: "সরকারি বাজারদর" }).waitFor();
  await saved; // else the next page load still finds English on the account
  step("English and back");
  const health = await page.evaluate(async () => (await fetch("/api/v1/health")).json());
  if (health.llm === "configured") { // the question box is hidden while AI is off
    await page.setViewportSize({ width: 360, height: 740 });
    for (const [pid, q, want, shotName] of [[shop, "আজ আলুর দাম কত?", /আলু.*পাইকারি কেজি Tk/, "05-ask-potato"],
      [farm, "এখন ধান বেচব নাকি অপেক্ষা করব?", /কখন বেচবেন সেটা আপনার সিদ্ধান্ত/, "06-ask-sell"]]) {
      await page.goto(`${base}/p/${pid}/advisor`);
      await page.getByLabel("আপনার প্রশ্ন").fill(q);
      await page.getByRole("button", { name: "জিজ্ঞেস করুন" }).click();
      await page.getByText(want).waitFor();
      await page.getByText("সরকারি তালিকা থেকে সরাসরি, AI কোনো সংখ্যা লেখেনি").waitFor();
      await shot(shotName, true);
      step(`advisor: ${q}`);
    }
  }
  console.log("MARKET PASS");
} catch (e) { console.error("FAIL", e.message); await shot("fail", true); process.exitCode = 1; } finally { await browser.close(); }
