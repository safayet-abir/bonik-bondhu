// F6 Benchmark proof walkthrough on a local demo only (run `reset-demo` first). Credentials are
// injected by env, never embedded or printed. Env: DEMO_PASSWORD, DEMO_OWNER_PHONE, DEMO_LENDER_PHONE,
// DEMO_SHARE_CODE (D1), optional AXE_PATH. Usage: node e2e/f6-benchmark.mjs <base> [shots-dir]
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const base = process.argv[2] ?? "http://127.0.0.1:8000";
// Local demo, or the project's own live demo (run `reset-demo` on Neon before and after).
if (!/^(http:\/\/(127\.0\.0\.1|localhost):\d+|https:\/\/bonik-bondhu\.onrender\.com)$/.test(base)) throw new Error("Use a local or the project's live demo only");
const out = process.argv[3];
if (out) mkdirSync(out, { recursive: true });
for (const key of ["DEMO_PASSWORD", "DEMO_OWNER_PHONE", "DEMO_LENDER_PHONE", "DEMO_SHARE_CODE"])
  if (!process.env[key]) throw new Error(`Missing injected ${key}`);
const browser = await chromium.launch({ channel: "msedge", headless: true });
const ownerContext = await browser.newContext({ viewport: { width: 360, height: 900 }, bypassCSP: !!process.env.AXE_PATH });
const lenderContext = await browser.newContext({ viewport: { width: 1440, height: 1000 }, bypassCSP: !!process.env.AXE_PATH });
const A = await ownerContext.newPage(), B = await lenderContext.newPage();
const call = async (page, path, body, method = "POST") => page.evaluate(async ({ path, body, method }) => {
  const r = await fetch(`/api/v1${path}`, { method, credentials: "include",
    headers: { "Content-Type": "application/json", "X-BB-Client": "web" },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
  return { status: r.status, body: await r.json() };
}, { path, body, method });

async function english(page) {
  await page.locator("main").waitFor();
  const en = page.getByRole("button", { name: "EN", exact: true });
  if (await en.isVisible()) await en.click();
}
async function login(page, phone) {
  await page.goto(`${base}/login`);
  await english(page);
  await page.locator('input[type="tel"]').fill(phone);
  await page.locator('input[type="password"]').fill(process.env.DEMO_PASSWORD);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.waitForURL(/\/(profiles|p\/|lender\/)/);
}
async function accessibility(page, screen) {
  if (!process.env.AXE_PATH) return;
  for (const width of [360, 1440]) {
    await page.setViewportSize({ width, height: 1000 });
    await page.waitForTimeout(700);
    await page.addScriptTag({ path: process.env.AXE_PATH });
    const violations = await page.evaluate(async () => {
      const results = await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21aa"] });
      return results.violations.map((v) => ({ id: v.id, targets: v.nodes.map((n) => n.target) }));
    });
    assert.deepEqual(violations, [], `${screen} accessibility at ${width}px`);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${screen} reflow at ${width}px`);
  }
  console.log(`Accessibility PASS: ${screen}, 360 and 1440px`);
}

try {
  await login(A, process.env.DEMO_OWNER_PHONE);
  const pid = (await call(A, "/profiles", undefined, "GET")).body.items.find((p) => p.display_name === "Rahim Store").id;

  // Lender asks three yes/no questions (D1 golden weekly cash collections = 1,44,312.50).
  await login(B, process.env.DEMO_LENDER_PHONE);
  await B.goto(`${base}/lender/request`);
  await english(B);
  await B.getByLabel("Owner's share code", { exact: true }).fill(process.env.DEMO_SHARE_CODE);
  await B.getByLabel("Average weekly cash sales at least (Tk)", { exact: true }).fill("1,44,312.50");
  await B.getByLabel("Weeks recorded, at least (1 to 8)", { exact: true }).fill("8");
  await B.getByLabel("No overdue loan", { exact: true }).check();
  await accessibility(B, "lender RequestAccess");
  await B.getByRole("button", { name: "Send request", exact: true }).click();
  await B.getByText("If the code is valid, the owner will see your request.", { exact: true }).waitFor();

  // Owner sees the questions; the section is never preselected.
  const rid = (await call(A, `/profiles/${pid}/financing-requests`, undefined, "GET")).body.items[0].id;
  assert.equal((await call(A, `/profiles/${pid}/financing-requests/${rid}/assessments`, {})).status, 201);
  await A.goto(`${base}/p/${pid}/sharing`);
  await english(A);
  await A.getByText("The lender's yes/no questions", { exact: true }).waitFor();
  await A.getByRole("listitem").filter({ hasText: "No overdue loan" }).waitFor();
  await A.getByRole("button", { name: "Allow", exact: true }).click();
  const box = A.getByLabel("Yes/no answers", { exact: true });
  assert.equal(await box.isChecked(), false, "Benchmark section must not be preselected");
  await box.check();
  if (out) await A.screenshot({ path: join(out, "f6-01-owner-approve.png"), fullPage: true });
  await accessibility(A, "owner Sharing with questions");
  await A.getByRole("button", { name: "Approve", exact: true }).click();
  await box.waitFor({ state: "hidden" });

  // Lender sees yes/no + fingerprint, and no transaction list.
  const active = (await call(B, "/lender/cases?status=active", undefined, "GET")).body.items
    .find((c) => c.applicant?.display_name === "Rahim Store");
  assert.ok(active);
  const caseData = (await call(B, `/lender/cases/${active.consent_id}`, undefined, "GET")).body;
  const proofs = caseData.snapshot.sections.benchmark_proofs;
  assert.deepEqual(proofs.answers.map((a) => a.answer), ["yes", "yes", "yes"]);
  assert.equal(caseData.snapshot.sections.transaction_list, undefined);
  assert.equal(caseData.consent.hash_verified, true);
  await B.goto(`${base}/lender/cases/${active.consent_id}`);
  await english(B);
  await B.getByRole("heading", { name: "Yes/no answers", exact: true }).waitFor();
  await B.getByText(proofs.commitment.merkle_root.slice(0, 16) + "…", { exact: true }).waitFor();
  await B.getByText(/^Commitment, not zero-knowledge/).waitFor();
  if (out) await B.screenshot({ path: join(out, "f6-02-lender-answers.png"), fullPage: true });
  await accessibility(B, "lender CaseFile with answers");

  assert.equal((await call(A, `/profiles/${pid}/consents/${active.consent_id}/revoke`, {})).status, 200);
  assert.equal((await call(B, `/lender/cases/${active.consent_id}`, undefined, "GET")).status, 403);
  console.log("F6 browser PASS: lender questions, owner opt-in, yes/no answers + Merkle root, no ledger, revocation");
} finally {
  await browser.close();
}
