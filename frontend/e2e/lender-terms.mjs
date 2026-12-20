// SUG-76 in a real browser (Bangla): the lender tries its own terms on a shop and a farm, writes to the owner about
// them, and keeps its private checklist.
// Usage: node e2e/lender-terms.mjs <baseUrl> <screenshotDir> [demoPassword | env DEMO_PASSWORD]   (reset-demo first)
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base = "http://localhost:8000", shots = "e2e-shots-terms", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: "msedge" });
const step = (m) => console.log(`✓ ${m}`);
const must = (ok, m) => { if (!ok) throw new Error(m); };
async function person(phone) {
  const page = await (await browser.newContext({ viewport: { width: 1360, height: 900 } })).newPage();
  page.setDefaultTimeout(45_000);
  page.on("pageerror", (e) => { console.log("page error:", e.message); process.exitCode = 1; });
  await page.goto(`${base}/login`);
  await page.getByLabel("মোবাইল নম্বর").fill(phone);
  await page.getByLabel("পাসওয়ার্ড").fill(demoPw);
  await page.getByRole("button", { name: "লগইন করুন" }).click();
  await page.waitForURL(/\/(profiles|p\/|lender\/)/);
  const api = async (method, path, data) => {
    const r = await page.request.fetch(`${base}/api/v1${path}`, { method, data, headers: { "X-BB-Client": "web" } });
    if (!r.ok()) throw new Error(`${method} ${path} → ${r.status()} ${await r.text()}`);
    return r.json();
  };
  return { page, api };
}
try {
  const bank = await person("01900000101"), own = await person("01900000001"), ids = {};
  for (const name of ["Rahim Store", "Rahim Rice Farm"]) {
    const p = (await own.api("GET", "/profiles")).items.find((x) => x.display_name === name);
    const approved_sections = ["profile_summary", "financing_request", "money_summary", "obligations"];
    await bank.api("POST", "/lender/access-requests", { share_code: p.share_code, requested_sections: approved_sections });
    const rid = (await own.api("GET", `/profiles/${p.id}/financing-requests`)).items[0].id;
    await own.api("POST", `/profiles/${p.id}/financing-requests/${rid}/assessments`);
    const cid = (await own.api("GET", `/profiles/${p.id}/consents`)).items.find((c) => c.status === "requested").id;
    await own.api("POST", `/profiles/${p.id}/consents/${cid}/approve`, { approved_sections, financing_request_id: rid, valid_days: 14 });
    ids[name] = { cid, pid: p.id };
  }
  const b = bank.page, card = b.locator("#terms"), see = (t) => card.getByText(t).first().waitFor();
  await b.goto(`${base}/lender/cases/${ids["Rahim Store"].cid}`);
  await see(/সবচেয়ে কম হাতে Tk ২১,৬২৬.২২/);
  step("starts on the owner's terms: lowest Tk 21,626.22, as in the owner's check");

  const slider = card.locator("input[type=range]");
  await slider.focus();
  for (let i = 0; i < 8; i++) await b.keyboard.press("ArrowLeft"); // 12 → 4, by keyboard
  await see(/৪টি সাপ্তাহিক কিস্তি, প্রতিটি Tk ৫৪,০০০/);
  await see(/তারিখে Tk .* কম পড়ে/);
  await card.screenshot({ path: join(shots, "01-four-installments.png") });
  step("4 installments of 54,000 → short, with the day and the amount");

  await card.getByRole("button", { name: "এটা নিয়ে মালিককে লিখি" }).click();
  const box = b.getByLabel("মালিককে জিজ্ঞেস করুন");
  must(/৫৪,০০০/.test(await box.inputValue()) && /অফার নয়/.test(await box.inputValue()), "message is not filled in");
  await b.getByRole("button", { name: "মালিককে পাঠান" }).click();
  await b.locator("#review li", { hasText: "অফার নয়" }).waitFor();
  step("the terms went into a message that says it is not an offer");

  await b.getByRole("button", { name: "সিদ্ধান্ত", exact: true }).click();
  await b.getByRole("button", { name: "CIB এখনো দেখা হয়নি" }).click();
  const row = (t) => b.locator("#review li", { hasText: t });
  let slow = 0; // a slow phone line: the note's answer comes back after the next tap's
  await b.route("**/checks/*", async (r) => { await new Promise((ok) => setTimeout(ok, 400)); await r.continue(); });
  await b.route("**/checks/cib", async (r) => { const res = await r.fetch(); if (slow++ === 1) await new Promise((ok) => setTimeout(ok, 1500)); await r.fulfill({ response: res }); });
  await row("CIB রিপোর্ট দেখেছি").getByRole("button", { name: "সমস্যা" }).click();
  await row("CIB রিপোর্ট দেখেছি").getByRole("textbox").fill("একটা পুরনো ঋণ আছে");
  await row("দোকান বা জমি দেখেছি").getByRole("button", { name: "ঠিক আছে" }).click();
  await b.getByText("২/৬ দেখা হয়েছে").waitFor();
  await b.waitForTimeout(2000);
  must(await b.getByText("২/৬ দেখা হয়েছে").isVisible(), "a late answer undid the second tick");
  await row("দোকান বা জমি দেখেছি").getByRole("textbox").fill("দোকান খোলা ছিল"); // then a tap in the same row
  await row("দোকান বা জমি দেখেছি").getByRole("button", { name: "সমস্যা" }).click();
  await row("দোকান বা জমি দেখেছি").locator("button[aria-pressed=true]", { hasText: "সমস্যা" }).waitFor();
  must((await row("দোকান বা জমি দেখেছি").getByRole("textbox").inputValue()) === "দোকান খোলা ছিল", "the second note was lost");
  await b.screenshot({ path: join(shots, "02-checklist.png") });
  await b.reload();
  await b.getByRole("button", { name: "যাচাই", exact: true }).click();
  await b.getByText("২/৬ দেখা হয়েছে").waitFor();
  must((await row("CIB রিপোর্ট দেখেছি").getByRole("textbox").inputValue()) === "একটা পুরনো ঋণ আছে", "note was not kept");
  step("checklist kept after a reload: 2 of 6, with the note");
  await b.goto(`${base}/lender/cases`);
  await b.getByText("যাচাই ২/৬").waitFor();
  const mine = await (await own.page.request.get(`${base}/api/v1/profiles/${ids["Rahim Store"].pid}/consents/${ids["Rahim Store"].cid}/activity`)).text();
  must(!mine.includes("পুরনো ঋণ") && mine.includes("৫৪,০০০"), "the owner must see the message and never the checklist");
  step("desk shows 2/6; the owner sees the message, not the checklist");

  await b.goto(`${base}/lender/cases/${ids["Rahim Rice Farm"].cid}`);
  await see(/শোধ করেও Tk ২২,২০০ থাকে/);
  await card.getByLabel("কত টাকা").fill("৬০০০০");
  await card.getByLabel("মোট সুদ ও ফি").fill("6000");
  await see(/Tk ১,৪০০ কম পড়ে/);
  await see(/আপনার শর্তে Tk ২৮.৫২/);
  await card.screenshot({ path: join(shots, "03-farm.png") });
  step("farm: 60,000 + 6,000 → short Tk 1,400; needs Tk 28.52 a kg");
  console.log("lender-terms passed");
} catch (e) {
  for (const [n, pg] of browser.contexts().flatMap((c) => c.pages()).entries()) await pg.screenshot({ path: join(shots, `zz-${n}.png`), fullPage: true }).catch(() => {});
  console.log(String(e).slice(0, 700));
  process.exitCode = 1;
} finally {
  await browser.close();
}
