// Screen faults of the live test of 24 Dec 2026: a dropped line, a lost answer, a page that opened scrolled down,
// a loan and a harvest that could not be corrected, a talk that opened at its oldest message.
// Usage: node e2e/lost-and-found.mjs <baseUrl> <screenshotDir> [demoPassword | env DEMO_PASSWORD]   (reset-demo first)
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base = "http://localhost:8000", shots = "e2e-shots-lost", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const step = (msg) => console.log(`✓ ${msg}`);
const must = (ok, msg) => { if (!ok) throw new Error(msg); };
const day = (n) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);

const browser = await chromium.launch({ channel: "msedge" });
const ctx = await browser.newContext({ viewport: { width: 360, height: 760 } });
const page = await ctx.newPage();
page.setDefaultTimeout(15000);
const shot = (name, p = page) => p.screenshot({ path: join(shots, `${name}.png`) });
const seen = (loc) => loc.evaluate((el) => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; });
const call = (p, method, path, body) => p.evaluate(async ([m, u, b]) => {
  const r = await fetch(`/api/v1${u}`, { method: m, headers: { "X-BB-Client": "web", "Content-Type": "application/json" }, body: b ? JSON.stringify(b) : undefined });
  return { status: r.status, body: await r.json().catch(() => null) };
}, [method, path, body]);
const login = async (p, phone) => {
  await p.locator('input[type="tel"]').first().fill(phone);
  await p.locator('input[type="password"]').fill(demoPw);
  await p.locator('button[type="submit"]').click();
};

try {
  // 1 · a link opened while logged out is where the login ends
  await page.goto(`${base}/login`);
  await login(page, "01900000001");
  await page.waitForURL(/profiles/);
  await call(page, "PATCH", "/auth/me", { preferred_language: "en" });
  const mine = (await call(page, "GET", "/profiles")).body.items;
  const shop = mine.find((x) => x.activity_type === "shop").id, farm = mine.find((x) => x.activity_type === "crop_farm").id;
  await call(page, "POST", "/auth/logout");
  await page.goto(`${base}/p/${shop}/debts`);
  await page.waitForURL(/login/);
  await login(page, "01900000001");
  await page.waitForURL(new RegExp(`${shop}/debts`));
  step("login ends on the link that was opened");

  // 2 · a loan is updated; "fully repaid" asks first
  await page.getByRole("button", { name: "Add loan" }).click();
  await page.getByLabel("Name or note").fill("Samity 1");
  await page.getByLabel("Original loan amount (Tk)").fill("9000");
  await page.getByLabel("Still to repay (Tk)").fill("8000");
  await page.getByLabel("Installment (Tk)").fill("500");
  await page.getByLabel("Next installment date").fill(day(3));
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.getByRole("button", { name: "Update this loan" }).click();
  must(await page.getByLabel("Still to repay (Tk)").inputValue() === "8000", "the edit form is not filled in");
  await page.getByLabel("Still to repay (Tk)").fill("7000");
  await shot("01-loan-edit");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.getByText("Tk 7,000").waitFor();
  await page.getByRole("button", { name: "This loan is fully repaid" }).click();
  await page.getByText("Is it fully repaid?").waitFor();
  await page.getByRole("button", { name: "Cancel" }).click();
  must((await call(page, "GET", `/profiles/${shop}/debts`)).body.items[0].status === "active", "one tap closed the loan");
  step("loan updated to Tk 7,000; \"fully repaid\" asks first");

  // 3 · a new page opens at its top; Back returns to the old place
  await page.goto(`${base}/p/${shop}/entries`);
  await page.getByRole("button", { name: "New entry" }).waitFor();
  await page.evaluate(() => scrollTo(0, 900));
  const was = await page.evaluate(() => scrollY);
  must(was > 300, "the entries page is too short for this test");
  await page.getByRole("link", { name: "More" }).click();
  await page.getByRole("link", { name: "Suppliers" }).waitFor();
  must(await page.evaluate(() => scrollY) === 0, "a new page opened scrolled down");
  step("a new page opens at its top");

  // 4 · Save fails at the bottom of a long form: the message is on the screen
  await page.goto(`${base}/p/${shop}/entries/new?type=sale_cash`);
  await page.getByLabel("Amount (Tk)").fill("503");
  await ctx.setOffline(true);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  const net = page.getByText("Connection problem");
  await net.waitFor();
  await page.waitForTimeout(300);
  must(await seen(net), "the connection error is off the screen");
  await shot("02-offline-save");
  await ctx.setOffline(false);
  step("the error of a failed save is on the screen");

  // 5 · a dropped request at the start: a message and Try again, not the login page, not endless loading
  for (const [what, url] of [["/auth/me", "**/api/v1/auth/me"], ["the profile", `**/api/v1/profiles/${shop}`]]) {
    await page.route(url, (r) => r.abort());
    await page.goto(`${base}/p/${shop}/more`);
    await page.getByText("Connection problem").waitFor().catch(() => page.getByText("সংযোগ").first().waitFor());
    must(!page.url().includes("login"), `${what}: sent to the login page`);
    await page.unroute(url);
    await page.getByRole("button", { name: /Try again|আবার/ }).click();
    await page.getByRole("link", { name: "Suppliers" }).waitFor();
    step(`dropped ${what}: message, then Try again works`);
  }

  // 6 · wizard: a number typed just before leaving is kept
  const rid = (await call(page, "GET", `/profiles/${shop}/financing-requests`)).body.items[0].id;
  await page.goto(`${base}/p/${shop}/financing/${rid}/step/3`);
  await page.locator("input").first().fill("1234");
  await page.getByRole("link", { name: "Entries" }).first().click(); // sooner than the 0.6 s the form waits
  await page.waitForTimeout(800);
  must((await call(page, "GET", `/profiles/${shop}/financing-requests/${rid}`)).body.associated_expenses === "1234.00", "the number typed just before leaving is lost");
  step("wizard keeps a number typed just before leaving");

  // 7 · nothing harvested, then corrected
  const sid = (await call(page, "GET", `/profiles/${farm}/seasons`)).body.items[0].id;
  await call(page, "PATCH", `/profiles/${farm}/seasons/${sid}`, { sowing_date: day(-90) }); // the DEMO crop is sown later than today
  await page.goto(`${base}/p/${farm}/seasons/${sid}/harvest`);
  await page.locator('input[type="date"]').fill(day(0));
  await page.getByLabel(/output|Kilo|kg/i).first().fill("0");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.getByText(/saved/i).first().waitFor();
  const frid = (await call(page, "GET", `/profiles/${farm}/financing-requests`)).body.items[0].id;
  const a = (await call(page, "POST", `/profiles/${farm}/financing-requests/${frid}/assessments`)).body;
  must(a.status === "not_affordable_base_case", `0 kg gives ${a.status}`);
  await page.goto(`${base}/p/${farm}/assessment/${a.id}`);
  await page.getByText("no crop left to sell").first().waitFor();
  await shot("03-nothing-harvested");
  await page.goto(`${base}/p/${farm}/seasons/${sid}`);
  await page.getByRole("link", { name: "Correct the harvest" }).click();
  must(await page.getByLabel(/output|Kilo|kg/i).first().inputValue() === "0", "the correction form is not filled in");
  await page.getByLabel(/output|Kilo|kg/i).first().fill("2400");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.getByText(/saved/i).first().waitFor();
  must((await call(page, "GET", `/profiles/${farm}/seasons/${sid}`)).body.actual_output.startsWith("2400"), "the correction was not saved");
  step("0 kg harvest: not affordable, no price made up; corrected to 2,400 kg");

  // 8 · the talk opens at its newest message
  const desk = await browser.newContext({ viewport: { width: 1280, height: 860 } });
  const lender = await desk.newPage();
  lender.setDefaultTimeout(15000);
  await lender.goto(`${base}/lender/login`);
  await login(lender, "01900000101");
  await lender.waitForURL(/cases/);
  const code = mine.find((x) => x.id === shop).share_code;
  await call(lender, "POST", "/lender/access-requests", { share_code: code, requested_sections: ["profile_summary", "financing_request"] });
  await call(page, "POST", `/profiles/${shop}/financing-requests/${rid}/assessments`);
  const c = (await call(page, "GET", `/profiles/${shop}/consents`)).body.items.find((x) => x.status === "requested").id;
  const ok = await call(page, "POST", `/profiles/${shop}/consents/${c}/approve`, { approved_sections: ["profile_summary", "financing_request"], valid_days: 7, financing_request_id: rid });
  must(ok.status < 300, `approve ${ok.status} ${JSON.stringify(ok.body)}`);
  for (let i = 0; i < 12; i++) await call(lender, "POST", `/lender/cases/${c}/events`, { event_type: "info_request", body: `Question number ${i}` });
  await lender.goto(`${base}/lender/cases/${c}`);
  const last = lender.getByText("Question number 11", { exact: true }).last();
  await last.waitFor();
  const inBox = await last.evaluate((el) => { const b = el.closest("ol").getBoundingClientRect(), r = el.getBoundingClientRect(); return r.bottom <= b.bottom + 1 && r.top >= b.top - 1; });
  must(inBox, "the talk opens at the oldest message");
  await shot("04-talk", lender);
  step("the talk opens at the newest message");
  console.log("\nLOST AND FOUND: PASS");
} catch (err) {
  await shot("FAIL").catch(() => {});
  console.error("FAIL", err.message, page.url());
  process.exitCode = 1;
} finally {
  await browser.close();
}
