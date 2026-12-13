// The lender's own sign-in page: reached from the first screen, from the owner's login and from any closed lender page;
// wrong password, sign in, log out, an ended session that returns to the same case list, and an owner who signs in here.
// Usage: node e2e/lender-login.mjs <baseUrl> <screenshotDir> [demoPassword | env DEMO_PASSWORD]
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base = "http://localhost:8000", shots = "e2e-shots-lender-login", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: "msedge" });
const step = (m) => console.log(`✓ ${m}`);
const ctx = await browser.newContext({ viewport: { width: 1360, height: 850 } });
const page = await ctx.newPage();
page.setDefaultTimeout(45_000);
page.on("pageerror", (e) => { console.log("page error:", e.message); process.exitCode = 1; });
const login = async (phone, pw) => {
  await page.getByLabel("মোবাইল নম্বর").fill(phone);
  await page.getByLabel("পাসওয়ার্ড").fill(pw);
  await page.getByRole("button", { name: "লগইন করুন" }).click();
};
try {
  await page.goto(base);
  await page.getByRole("link", { name: "ঋণদাতার লগইন" }).click();
  await page.waitForURL(/\/lender\/login$/);
  await page.getByRole("heading", { name: "মালিক যা দেখাতে রাজি" }).waitFor();
  await page.screenshot({ path: join(shots, "01-desktop-bn.png") });
  await page.getByRole("link", { name: "দোকানদার বা কৃষক? এখানে লগইন করুন" }).click();
  await page.waitForURL(/\/login$/);
  await page.getByRole("link", { name: "ব্যাংক বা সমিতির অফিসার?" }).click();
  await page.waitForURL(/\/lender\/login$/);
  step("first screen → lender sign-in; owner and lender pages point to each other");

  await page.goto(`${base}/lender/cases`);
  await page.waitForURL(/\/lender\/login$/);
  await login("01900000101", "wrong-password-1");
  await page.getByText("INVALID_CREDENTIALS").waitFor();
  await login("01900000101", demoPw);
  await page.waitForURL(/\/lender\/cases$/);
  step("closed lender page → sign-in; wrong password refused; right one opens the desk");

  await page.goto(`${base}/lender/request`);
  await page.getByRole("button", { name: "অনুরোধ পাঠান" }).waitFor();
  await ctx.clearCookies();
  await page.getByRole("link", { name: "কেসের তালিকা" }).click();
  await page.waitForURL(/\/lender\/login$/);
  await page.getByText("সেশন শেষ").or(page.getByText(/আবার লগইন/)).first().waitFor();
  await login("01900000101", demoPw);
  await page.waitForURL(/\/lender\/cases$/);
  step("ended session → lender sign-in with the reason, then back to the desk");

  await page.getByRole("button", { name: "লগআউট" }).click();
  await page.waitForURL(/\/lender\/login$/);
  await login("01900000002", demoPw);
  await page.waitForURL(/\/(profiles|p\/)/);
  step("log out returns here; an owner who signs in here lands in the owner's app");

  for (const [w, h, name] of [[390, 844, "phone"], [1360, 850, "desktop"], [820, 1180, "tablet"]]) {
    const pg = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage();
    await pg.goto(`${base}/lender/login`);
    if (name !== "phone") await pg.getByRole("button", { name: /EN|English/ }).locator("visible=true").first().click();
    await pg.waitForTimeout(600);
    const wide = await pg.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (wide > 1) throw new Error(`${name} scrolls ${wide}px sideways`);
    await pg.screenshot({ path: join(shots, `02-${name}.png`), fullPage: name !== "desktop" });
  }
  step("phone, tablet and desktop: no sideways scroll");
  console.log("lender-login passed");
} catch (e) {
  await page.screenshot({ path: join(shots, "zz.png"), fullPage: true }).catch(() => {});
  console.log(String(e).slice(0, 600), page.url());
  process.exitCode = 1;
} finally {
  await browser.close();
}
