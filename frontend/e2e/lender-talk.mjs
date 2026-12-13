// SUG-75 in a real browser, both sides in Bangla: the bank asks → the owner answers → the bank records "proceed" and
// offers two times → the owner picks one → both see it → the owner stops sharing and the meeting is cancelled.
// Usage: node e2e/lender-talk.mjs <baseUrl> <screenshotDir> [demoPassword | env DEMO_PASSWORD]   (reset-demo first)
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base = "http://localhost:8000", shots = "e2e-shots-talk", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: "msedge" });
const step = (m) => console.log(`✓ ${m}`);
async function person(phone, width, height) {
  const page = await (await browser.newContext({ viewport: { width, height }, timezoneId: "Europe/London" })).newPage(); // not Dhaka on purpose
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
  return { page, api, shot: (n) => page.screenshot({ path: join(shots, `${n}.png`), fullPage: true }), see: (t) => page.getByText(t).first().waitFor() };
}
try {
  const bank = await person("01900000101", 1360, 900), own = await person("01900000001", 390, 844);
  const p = (await own.api("GET", "/profiles")).items.find((x) => x.display_name === "Rahim Store");
  await bank.api("POST", "/lender/access-requests", { share_code: p.share_code, requested_sections: ["profile_summary", "financing_request", "money_summary", "supplier_risk"] });
  const rid = (await own.api("GET", `/profiles/${p.id}/financing-requests`)).items[0].id;
  await own.api("POST", `/profiles/${p.id}/financing-requests/${rid}/assessments`);
  const cid = (await own.api("GET", `/profiles/${p.id}/consents`)).items.find((c) => c.status === "requested").id;
  await own.api("POST", `/profiles/${p.id}/consents/${cid}/approve`, { approved_sections: ["profile_summary", "financing_request", "money_summary", "supplier_risk"], financing_request_id: rid, valid_days: 14 });

  await bank.page.goto(`${base}/lender/cases`);
  await bank.page.getByRole("link", { name: "Rahim Store" }).click();
  await bank.page.getByLabel("মালিককে জিজ্ঞেস করুন").fill("দোকান ভাড়ার শেষ রসিদটা আছে?");
  await bank.page.getByRole("button", { name: "মালিককে পাঠান" }).click();
  await bank.see("তথ্য চাওয়া হয়েছে");
  step("bank asked");

  await own.page.goto(`${base}/p/${p.id}/home`);
  await own.see(/কিছু জানতে চেয়েছে/);
  await own.shot("00-owner-home");
  await own.page.getByRole("link", { name: /কিছু জানতে চেয়েছে/ }).click();
  await own.see("দোকান ভাড়ার শেষ রসিদটা আছে?");
  await own.page.getByLabel("ঋণদাতাকে লিখুন").fill("আছে। কাল দোকানে এলে দেখাতে পারব।");
  await own.page.getByRole("button", { name: "উত্তর পাঠান" }).click();
  await own.page.locator("li", { hasText: "আছে। কাল দোকানে এলে দেখাতে পারব।" }).waitFor();
  await own.shot("01-owner-talk");
  step("owner answered");

  await bank.page.goto(`${base}/lender/cases`);
  await bank.see("মালিক উত্তর দিয়েছেন");
  await bank.shot("02-desk-replied");
  await bank.page.getByRole("link", { name: "Rahim Store" }).click();
  await bank.see("আছে। কাল দোকানে এলে দেখাতে পারব।");
  await bank.page.getByRole("button", { name: "সিদ্ধান্ত", exact: true }).click();
  await bank.page.getByRole("button", { name: "এগিয়ে যান" }).click();
  await bank.page.getByLabel("কারণ (আবশ্যক)").fill("শাখায় কথা বলে কাগজ দেখব");
  await bank.page.getByRole("button", { name: "সিদ্ধান্ত লিখুন" }).click();
  await bank.page.getByLabel("শাখার ঠিকানা").fill("সাভার শাখা, দোতলা");
  await bank.page.getByRole("button", { name: "আরেকটা সময়" }).click();
  await bank.page.getByLabel(/কী আনতে হবে/).fill("ভাড়ার রসিদ আর ট্রেড লাইসেন্স");
  await bank.shot("03-bank-offer");
  await bank.page.getByRole("button", { name: "মালিককে সময় পাঠান" }).click();
  await bank.see("মালিকের উত্তরের অপেক্ষায়");
  step("bank recorded proceed and offered two times");

  await own.page.reload();
  await own.see("ঋণদাতা দেখা করতে চায়");
  const slots = own.page.getByRole("group", { name: "কোন সময় সুবিধা?" }).getByRole("button");
  const label = await slots.nth(1).innerText();
  if (!/১১:০০/.test(label)) throw new Error(`time is not Bangladesh time: ${label}`);
  await slots.nth(1).click();
  await own.shot("04-owner-picks");
  await own.page.getByRole("button", { name: "এই সময় ঠিক আছে" }).click();
  await own.see("সময় ঠিক হয়েছে");
  await own.shot("05-owner-fixed");
  step(`owner picked ${label} (the browser itself is on London time)`);

  await bank.page.goto(`${base}/lender/cases`);
  await bank.see(/মিটিং: /);
  await bank.shot("06-desk-meeting");
  await bank.page.getByRole("link", { name: "Rahim Store" }).click();
  await bank.see("সময় ঠিক হয়েছে");
  await bank.shot("07-bank-fixed");
  step("the desk and the case show the time");

  await own.page.getByRole("button", { name: /শেয়ার বন্ধ|বন্ধ করুন/ }).click();
  await own.see("বাতিল হয়েছে");
  await bank.page.reload();
  await bank.see("মালিক শেয়ার বন্ধ করেছেন");
  step("owner stopped sharing: meeting cancelled, bank blocked");
  console.log("lender-talk passed");
} catch (e) {
  for (const [n, pg] of browser.contexts().flatMap((c) => c.pages()).entries()) await pg.screenshot({ path: join(shots, `zz-${n}.png`), fullPage: true }).catch(() => {});
  console.log(String(e).slice(0, 700));
  process.exitCode = 1;
} finally {
  await browser.close();
}
