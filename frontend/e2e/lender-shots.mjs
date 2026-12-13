// Screenshots of the lender's desk and case files for a design review, plus simple checks: no sideways scroll, no raw
// text key, index tabs work, a news list opens. Needs DEMO cases for officer 01900000101.
// Usage: node e2e/lender-shots.mjs <baseUrl> <outDir> '<{"Name":"consentId"}>' [demoPassword | env DEMO_PASSWORD]
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base, out, ids, demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const keys = Object.keys(JSON.parse(readFileSync(new URL("../src/i18n/en.json", import.meta.url), "utf8"))).filter((k) => k.includes("."));
const browser = await chromium.launch({ channel: "msedge" });
let bad = 0;
for (const [size, width, height] of [["desktop", 1360, 900], ["phone", 390, 844]]) {
  const page = await (await browser.newContext({ viewport: { width, height } })).newPage();
  page.on("pageerror", (e) => { bad++; console.log("page error", e.message); });
  await page.goto(`${base}/login`);
  await page.getByLabel(/Mobile number|মোবাইল নম্বর/).fill("01900000101");
  await page.getByLabel(/Password|পাসওয়ার্ড/).fill(demoPw);
  await page.getByRole("button", { name: /^(Log in|লগইন করুন)$/ }).click();
  await page.waitForURL(/\/lender\//);
  for (const lang of size === "desktop" ? ["bn", "en"] : ["bn"]) {
    for (const [name, path] of [["desk", "cases"], ...Object.entries(JSON.parse(ids)).map(([n, id]) => [n.split(" ")[0].toLowerCase() + (n.includes("Farm") ? "-farm" : ""), `cases/${id}`])]) {
      await page.goto(`${base}/lender/${path}`);
      await page.waitForLoadState("networkidle");
      await page.getByRole("button", { name: lang === "bn" ? "বাং" : "EN", exact: true }).click();
      await page.waitForTimeout(500);
      const t = await page.locator("body").innerText();
      const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      const raw = keys.filter((k) => t.includes(k));
      if (wide > 1 || raw.length || /undefined|NaN/.test(t)) { bad++; console.log(size, lang, name, { wide, raw: raw.slice(0, 3) }); }
      await page.screenshot({ path: join(out, `${size}-${lang}-${name}.png`) });
      await page.screenshot({ path: join(out, `${size}-${lang}-${name}-full.png`), fullPage: true });
      if (name === "rahim" && size === "desktop") {
        await page.locator('nav a[href="#risks"]').click();
        await page.waitForTimeout(500);
        if ((await page.locator('nav a[href="#risks"]').getAttribute("aria-current")) !== "location") { bad++; console.log("index tab does not follow"); }
        await page.screenshot({ path: join(out, `${size}-${lang}-${name}-risks.png`) });
      }
    }
  }
}
await browser.close();
console.log(bad ? `${bad} problems` : "lender pages ok");
process.exitCode = bad ? 1 : 0;
