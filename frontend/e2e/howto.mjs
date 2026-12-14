// How-to clips (SUG-85): every clip named on a page has a real mp4 + picture, it opens and plays after one tap,
// nothing is downloaded before that, and the page never scrolls sideways at 360 px.
// Usage: node e2e/howto.mjs <baseUrl> [demoPassword | env DEMO_PASSWORD]
import { chromium } from "playwright";

const [base = "http://localhost:8000", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
let failed = 0;
const check = (name, ok, extra = "") => { if (!ok) failed++; console.log(`${ok ? "✓" : "✗ FAIL"} ${name} ${extra}`); };
const browser = await chromium.launch({ channel: "msedge" });
const page = await browser.newPage({ viewport: { width: 360, height: 740 } });
page.setDefaultTimeout(60_000);
const asked = [];
page.on("request", (r) => { if (r.url().includes("/howto/")) asked.push(r.url()); });
const seen = new Set();

/** Open every clip of the page that is on screen now. */
async function clips(where, atLeast) {
  const list = page.locator("section[aria-labelledby=howto-title]");
  await list.waitFor();
  const before = asked.length;
  const rows = list.locator("li > button");
  const n = await rows.count();
  let ok = n >= atLeast && before === 0;
  for (let i = 0; i < n; i++) {
    await rows.nth(i).click();
    const v = list.locator("video");
    const src = await v.getAttribute("src");
    seen.add(src);
    await v.evaluate((el) => new Promise((done, fail) => {
      el.ontimeupdate = () => { if (el.currentTime > 0.2) done(); };
      el.onerror = () => fail(new Error(`cannot play ${el.src}`));
      setTimeout(() => fail(new Error(`does not start: ${el.src}`)), 20_000);
    })).catch((e) => { ok = false; console.log("  ", String(e).slice(0, 200)); });
    const pic = await page.request.get(base + src.replace(".mp4", ".webp"));
    if (!pic.headers()["content-type"]?.startsWith("image/")) { ok = false; console.log(`   no picture for ${src}`); }
    await rows.nth(i).click();
  }
  const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(`${where}: ${n} clips`, ok && wide <= 1, before ? `(${before} files loaded before a tap)` : "");
  asked.length = 0;
}

try {
  await page.goto(`${base}/register`);
  await clips("register", 1);
  await page.goto(`${base}/login`);
  await page.getByLabel(/Mobile number|মোবাইল নম্বর/).fill("01900000001");
  await page.getByLabel(/Password|পাসওয়ার্ড/).fill(demoPw);
  await page.getByRole("button", { name: /^(Log in|লগইন করুন)$/ }).click();
  await page.waitForURL(/\/(profiles|p\/)/);
  await page.goto(`${base}/profiles/new`);
  await clips("new business", 1);
  const { items } = await (await page.request.get(`${base}/api/v1/profiles`)).json();
  for (const p of items) {
    for (const [path, n] of [["home", 3], ["entries", 4], ["financing", 2], ["advisor", 1], ["sharing", 1], ["more", 12]]) {
      await page.goto(`${base}/p/${p.id}/${path}`);
      await clips(`${p.activity_type} ${path}`, n);
    }
  }
  const r = await page.request.get(`${base}/howto/sale.mp4`, { headers: { Range: "bytes=0-99" } });
  check("a part of a clip can be asked for (iPhone needs this)", r.status() === 206, r.status());
  check("all 20 clips seen", seen.size === 20, seen.size);
} catch (err) {
  failed++;
  console.log("✗ FAIL stopped:", String(err).slice(0, 400), page.url());
}
await browser.close();
console.log(failed ? `HOW-TO: ${failed} FAILED` : "HOW-TO: ALL PASS");
process.exitCode = failed ? 1 : 0;
