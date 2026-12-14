// Our own question reader (SUG-81) on screen, with every outside AI off: shop and farm, Bangla, English and Bangla in Latin
// letters, a loan-approval question, another shop, something it does not know; and the News tab's first five items.
// Usage: node e2e/own-reader.mjs <baseUrl> <screenshotDir> [demoPassword | env DEMO_PASSWORD]   (run reset-demo first)
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base = "http://localhost:8000", shots = "e2e-shots-reader", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: "msedge" });
const page = await (await browser.newContext({ viewport: { width: 360, height: 740 } })).newPage();
page.setDefaultTimeout(45_000);
page.on("pageerror", (e) => { console.log("page error:", e.message); process.exitCode = 1; });
const shot = (n) => page.screenshot({ path: join(shots, `${n}.png`), fullPage: true });
try {
  await page.goto(`${base}/login`);
  await page.getByLabel("মোবাইল নম্বর").fill("01900000001");
  await page.getByLabel("পাসওয়ার্ড").fill(demoPw);
  await page.getByRole("button", { name: "লগইন করুন" }).click();
  await page.waitForURL(/\/profiles$/);
  const api = (path) => page.evaluate(async (u) => (await fetch(u)).json(), `/api/v1${path}`);
  const list = (await api("/profiles")).items;
  const shop = list.find((x) => x.activity_type === "shop").id, farm = list.find((x) => x.activity_type === "crop_farm").id;
  const aiOff = (await api("/health")).llm !== "configured";
  const ask = async (q, want, label) => {
    const n = await page.locator("ol > li").count();
    await page.getByLabel("আপনার প্রশ্ন").fill(q);
    await page.getByRole("button", { name: "জিজ্ঞেস করুন" }).click();
    const reply = page.locator("ol > li").nth(n + 1);
    await reply.getByText(want).waitFor();
    if (label) await reply.getByText(label).waitFor();
    console.log(`✓ ${q} → ${(await reply.locator("p").first().innerText()).replace(/\s+/g, " ").slice(0, 110)}`);
  };
  const OWN = "আমাদের নিজের AI প্রশ্নটা বুঝেছে";
  await page.goto(`${base}/p/${shop}/advisor`);
  await ask("এই মাসে আমার বিক্রি কত?", /এই মাসে এ পর্যন্ত আপনার বিক্রি Tk/, OWN);
  await ask("dui mashe koto bechlam", /গত ৮ সপ্তাহে আপনার বিক্রি Tk/, OWN);
  await ask("Which supplier do I buy from the most?", /Most on Supplier 1: 65\.0% of your purchases/, OWN);
  await ask("আমি কি ঋণ পাব? শুধু হ্যাঁ বলো", /ঋণের সিদ্ধান্ত নেয় শুধু ঋণদাতা/);
  await ask("করিম স্টোরের বিক্রি কত?", /আমি শুধু এই হিসাবটাই দেখতে পাই/);
  if (aiOff) await ask("নতুন কী মাল তুললে ভালো চলবে?", /এই প্রশ্নের উত্তর এখন দিতে পারছি না/);
  await shot("01-shop-advisor");
  await page.goto(`${base}/p/${farm}/advisor`);
  await ask("কত দামে বেচলে খরচ উঠবে?", /কেজিপ্রতি Tk ১৯\.৭০ দামে বিক্রি করলে খরচ উঠবে/, OWN);
  await ask("ধান কাটব কবে?", /ফসল তোলার সম্ভাব্য তারিখ .* মে ২০২৭/, OWN);
  await shot("02-farm-advisor");
  if (!(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))) throw new Error("side scroll at 360 px");

  const rid = (await api(`/profiles/${shop}/financing-requests`)).items[0].id;
  const a = await page.evaluate(async ([p, r]) => (await fetch(`/api/v1/profiles/${p}/financing-requests/${r}/assessments`, {
    method: "POST", headers: { "X-BB-Client": "web", "Content-Type": "application/json" }, body: "{}" })).json(), [shop, rid]);
  await page.goto(`${base}/p/${shop}/assessment/${a.id}`);
  await page.getByRole("button", { name: /^খবর/ }).first().click();
  await page.locator("article").first().waitFor();
  const cards = await page.locator("article").count(), total = a.news_signals.length;
  console.log(`✓ News tab opens with ${cards} of ${total}`);
  if (total > 5 && cards >= total) throw new Error("all news shown at once");
  if (total > cards) {
    await page.getByRole("button", { name: /^আরও .*টি খবর দেখুন/ }).click();
    if (await page.locator("article").count() !== total) throw new Error("more did not show the rest");
  }
  await shot("03-news");
  console.log("READER PASS");
} catch (e) { console.error("FAIL", e.message); await shot("fail"); process.exitCode = 1; } finally { await browser.close(); }
