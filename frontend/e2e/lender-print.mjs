// The lender's committee page: one A4 sheet with the approved copy only, fresh checks, nothing after the owner stops sharing;
// and the owner is told about printing before agreeing.
// Usage: node e2e/lender-print.mjs <baseUrl> <screenshotDir> [demoPassword | env DEMO_PASSWORD]   (reset-demo first)
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const [base = "http://localhost:8000", shots = "e2e-shots-print", demoPw = process.env.DEMO_PASSWORD] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: "msedge" });
const must = (ok, m) => { if (!ok) throw new Error(m); console.log(`✓ ${m}`); };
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
  const bank = await person("01900000101"), own = await person("01900000001"), b = bank.page;
  await b.addInitScript(() => { window.print = () => { window.printed = document.getElementById("print-sheet")?.textContent; }; });
  for (const name of ["Rahim Store", "Rahim Rice Farm"]) {
    const p = (await own.api("GET", "/profiles")).items.find((x) => x.display_name === name);
    const approved_sections = ["profile_summary", "financing_request", "money_summary"];
    await bank.api("POST", "/lender/access-requests", { share_code: p.share_code, requested_sections: approved_sections });
    const rid = (await own.api("GET", `/profiles/${p.id}/financing-requests`)).items[0].id;
    await own.api("POST", `/profiles/${p.id}/financing-requests/${rid}/assessments`);
    const cid = (await own.api("GET", `/profiles/${p.id}/consents`)).items.find((c) => c.status === "requested").id;
    if (name === "Rahim Store") {
      await own.page.goto(`${base}/p/${p.id}/sharing`);
      await own.page.getByRole("button", { name: /দেখে ঠিক করি|অনুমতি|অনুরোধ/ }).first().click().catch(() => {});
      await own.page.getByText(/ঋণদাতা এই তথ্যের এক পাতা ছাপতে পারবেন/).waitFor();
      console.log("✓ the owner reads about printing before agreeing");
    }
    await own.api("POST", `/profiles/${p.id}/consents/${cid}/approve`, { approved_sections, financing_request_id: rid, valid_days: 14 });
    await b.goto(`${base}/lender/cases/${cid}`);
    const button = b.getByRole("button", { name: "কমিটির জন্য ছাপুন" });
    await button.waitFor();
    await bank.api("PUT", `/lender/cases/${cid}/checks/cib`, { state: "problem", note: "পুরনো ঋণ" }); // another tab: the paper must be fresh
    await button.click();
    await b.waitForFunction(() => window.printed);
    const text = await b.evaluate(() => window.printed);
    must(text.includes(name) && text.includes("পুরনো ঋণ") && text.includes("এই কাগজ নষ্ট করে ফেলুন") && text.includes("এটি ঋণ অনুমোদন নয়") && /SHA-256 [0-9a-f]{64}/.test(text), `${name}: name, fresh check, rule and fingerprint are on the page`);
    must(!/Supplier [A-C] \(DEMO/.test(text), "no supplier name on the page");
    must(!(await b.locator("#print-sheet").isVisible()), "the sheet is never on screen");
    await b.emulateMedia({ media: "print" });
    await b.setViewportSize({ width: 794, height: 1123 });
    await b.screenshot({ path: join(shots, `${name.split(" ").pop()}.png`), fullPage: true });
    await b.emulateMedia({ media: null });
    await b.setViewportSize({ width: 1360, height: 900 });
    await b.screenshot({ path: join(shots, `${name.split(" ").pop()}-screen.png`) });
    const pdf = await b.pdf({ preferCSSPageSize: true, printBackground: true });
    writeFileSync(join(shots, `${name.split(" ").pop()}.pdf`), pdf);
    const pages = (pdf.toString("latin1").match(/\/Type\s*\/Page[^s]/g) ?? []).length;
    must(pages === 1, `one A4 page (${pages})`);
    await b.evaluate(() => { window.printed = undefined; });
    await own.api("POST", `/profiles/${p.id}/consents/${cid}/revoke`);
    await b.getByRole("button", { name: "কমিটির জন্য ছাপুন" }).click();
    await b.getByRole("status").filter({ hasText: /বন্ধ|প্রত্যাহার|শেষ/ }).first().waitFor();
    must(!(await b.evaluate(() => window.printed)) && !(await b.locator("#print-sheet").count()), "stopped sharing: nothing is printed and the case closes");
  }
  console.log("PRINT PASS");
} catch (e) { console.error("FAIL", e.message); process.exitCode = 1; } finally { await browser.close(); }
