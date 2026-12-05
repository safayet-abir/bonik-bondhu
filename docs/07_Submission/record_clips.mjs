// Silent screen recordings for the 3-minute video, one clip per scene of VIDEO_SCRIPT_3MIN.txt (1280x720 .webm).
// Usage (repo root, after `python -m app.cli reset-demo`):
//   DEMO_PASSWORD=... node docs/07_Submission/record_clips.mjs <baseUrl> [receipt.jpg]
// Output: docs/07_Submission/video_clips/<scene>.webm. Every step is best-effort so one missed click never
// loses the whole clip; a missed step is printed.
import { mkdirSync, readFileSync, renameSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const { chromium } = await import(pathToFileURL(join(here, "../../frontend/node_modules/playwright/index.mjs")).href);
const [base = "http://localhost:8000", receipt] = process.argv.slice(2);
const pw = process.env.DEMO_PASSWORD;
if (!pw) throw new Error("set DEMO_PASSWORD");
const out = join(here, "video_clips");
const tmp = join(out, "_tmp");
mkdirSync(tmp, { recursive: true });
const size = { width: 1280, height: 720 };
const browser = await chromium.launch({ channel: "msedge" });
const H = { "X-BB-Client": "web" };

async function clip(name, phone, fn) {
  const ctx = await browser.newContext({ viewport: size, recordVideo: { dir: tmp, size } });
  const page = await ctx.newPage();
  const api = async (path, method = "GET") => (await page.request.fetch(`${base}/api/v1${path}`, { method, headers: H })).json();
  if (phone) {
    const r = await page.request.post(`${base}/api/v1/auth/login`, { headers: H, data: { phone, password: pw } });
    if (!r.ok()) throw new Error(`login ${phone}: ${r.status()}`);
  }
  const step = async (label, f) => { try { await f(); } catch (e) { console.log(`  · ${name}: skipped "${label}" (${e.message.split("\n")[0]})`); } };
  const wait = (ms) => page.waitForTimeout(ms);
  const scroll = async (times, dy = 260, ms = 700) => { for (let i = 0; i < times; i++) { await page.mouse.wheel(0, dy); await wait(ms); } };
  await fn({ page, api, step, wait, scroll });
  const video = page.video();
  await ctx.close();
  const p = await video.path();
  rmSync(join(out, `${name}.webm`), { force: true });
  renameSync(p, join(out, `${name}.webm`));
  console.log(`✓ ${name}.webm`);
}

const profileId = async (api, name) => (await api("/profiles")).items.find((x) => x.display_name === name).id;
const latestAssessment = async (api, pid) => {
  const rid = (await api(`/profiles/${pid}/financing-requests`)).items[0].id;
  return { rid, aid: (await api(`/profiles/${pid}/financing-requests/${rid}/assessments/latest`)).id };
};

// 0:00–0:30 problem: the landing balance tips as the loan grows; who it is for
await clip("seg1_problem_landing", null, async ({ page, step, wait, scroll }) => {
  await page.goto(base); await wait(4500);
  await step("slider", async () => {
    await page.locator("input[type=range]").focus();
    for (let i = 0; i < 18; i++) { await page.keyboard.press("ArrowRight"); await wait(260); }
  });
  await wait(3500); await scroll(7, 230, 900); await wait(4000);
});

// 0:30–1:00 solution: how it works, the promise, sign in as Nasima (Bangla)
await clip("seg2_solution_login", null, async ({ page, step, wait, scroll }) => {
  await page.goto(base); await wait(1500);
  await step("how it works", async () => { await page.locator("section").nth(2).scrollIntoViewIfNeeded(); });
  await wait(6000); await scroll(4, 300, 900); await wait(3000);
  await page.goto(`${base}/login`); await wait(2500);
  await step("type login", async () => {
    await page.getByLabel(/মোবাইল নম্বর|Mobile number/).pressSequentially("01900000202", { delay: 90 });
    await page.getByLabel(/পাসওয়ার্ড|Password/).fill(pw);
    await page.locator("form").getByRole("button").last().click();
    await page.waitForURL(/\/p\/[^/]+\/home/, { timeout: 30000 });
  });
  await wait(5000);
});

// 1:00–1:25 Nasima: Eid loan → ready → dates → risks
await clip("seg3a_demo_shop_nasima", "01900000202", async ({ page, api, step, wait, scroll }) => {
  const pid = await profileId(api, "Nasima Bostro Bitan");
  const { aid } = await latestAssessment(api, pid);
  await page.goto(`${base}/p/${pid}/financing`); await wait(3500);
  await page.goto(`${base}/p/${pid}/assessment/${aid}`); await wait(4000);
  await scroll(5, 260, 1100);
  await step("risks tab", async () => { await page.mouse.wheel(0, -3000); await wait(800); await page.locator("button[aria-pressed]").nth(1).click(); });
  await wait(3500); await scroll(4, 260, 1100); await wait(2000);
});

// 1:25–1:40 Rokeya: season costs paid vs left → harvest check
await clip("seg3b_demo_farm_rokeya", "01900000204", async ({ page, api, step, wait, scroll }) => {
  const pid = await profileId(api, "Rokeya Sobji Khet");
  const { aid } = await latestAssessment(api, pid);
  await page.goto(`${base}/p/${pid}/home`); await wait(3000);
  await step("season", async () => { await page.locator(`a[href*="/p/${pid}/seasons/"]`).first().click(); });
  await wait(3000); await scroll(3, 260, 900);
  await page.goto(`${base}/p/${pid}/assessment/${aid}`); await wait(3500); await scroll(4, 260, 1000);
});

// 1:40–2:00 Shirin, bank officer: cases → Nasima's fingerprinted case
await clip("seg3c_demo_lender_shirin", "01900000112", async ({ page, step, wait, scroll }) => {
  await page.goto(`${base}/lender/cases`); await wait(1500);
  await step("EN", async () => { await page.getByRole("button", { name: "EN", exact: true }).first().click(); });
  await wait(3000);
  await step("open case", async () => { await page.getByRole("link", { name: "Nasima Bostro Bitan" }).click(); });
  await wait(3500); await scroll(12, 280, 900); await wait(1500);
});

// 2:00–2:12 AI receipt → draft (owner confirms)
await clip("seg4a_ai_receipt", "01900000202", async ({ page, api, step, wait }) => {
  const pid = await profileId(api, "Nasima Bostro Bitan");
  await page.goto(`${base}/p/${pid}/entries`); await wait(1200);
  await step("EN", async () => { await page.getByRole("button", { name: "EN", exact: true }).first().click(); });
  await wait(1500);
  if (receipt) {
    await step("receipt → draft", async () => {
      await page.getByRole("button", { name: "Entry from a receipt photo" }).click(); await wait(1500);
      await page.locator("input[type=file]").setInputFiles({ name: "receipt.jpg", mimeType: "image/jpeg", buffer: readFileSync(receipt) });
      await wait(1200); await page.getByRole("checkbox").check(); await wait(800);
      await page.getByRole("button", { name: "Read with AI" }).click();
      await page.getByText("Check and correct what AI read").first().waitFor({ timeout: 60000 });
    });
  }
  await wait(5000); await page.mouse.wheel(0, 400); await wait(3000);
});

// 2:12–2:22 Advisor answers in Bangla from the owner's records
await clip("seg4b_ai_advisor_bangla", "01900000202", async ({ page, api, step, wait }) => {
  const pid = await profileId(api, "Nasima Bostro Bitan");
  await page.goto(`${base}/p/${pid}/advisor`); await wait(2500);
  await step("ask", async () => {
    await page.getByLabel(/আপনার প্রশ্ন|Your question/).pressSequentially("এই মাসে আমার বিক্রি কত?", { delay: 60 });
    const n = await page.locator("ol > li").count();
    await page.getByRole("button", { name: /^(জিজ্ঞেস করুন|Ask)$/ }).click();
    await page.locator("ol > li").nth(n + 1).waitFor({ timeout: 60000 });
    await page.getByText(/আপনার হিসাব দেখছি|Looking at your records/).waitFor({ state: "detached", timeout: 60000 });
  });
  await wait(6000);
});

// 2:22–2:30 Supply graph what-if (Rahim, golden D1)
await clip("seg4c_supply_graph_whatif", "01900000001", async ({ page, api, step, wait }) => {
  const pid = await profileId(api, "Rahim Store");
  const rid = (await api(`/profiles/${pid}/financing-requests`)).items[0].id;
  await api(`/profiles/${pid}/financing-requests/${rid}/assessments`, "POST");
  await page.goto(`${base}/p/${pid}/supply-graph`); await wait(1200);
  await step("EN", async () => { await page.getByRole("button", { name: "EN", exact: true }).first().click(); });
  await wait(2500);
  await step("Kaliakair", async () => { await page.getByRole("button", { name: /^Kaliakair, Gazipur/ }).click(); });
  await wait(2000);
  await step("7 days", async () => { await page.getByRole("button", { name: "Stops 7 days" }).click(); });
  await wait(5000);
});

// 2:30–3:00 impact: owner keeps control (Sharing) + the promise
await clip("seg5_impact_close", "01900000202", async ({ page, api, wait, scroll }) => {
  const pid = await profileId(api, "Nasima Bostro Bitan");
  await page.goto(`${base}/p/${pid}/sharing`); await wait(4000); await scroll(5, 260, 1100);
  await page.goto(base); await wait(1500);
  await page.mouse.wheel(0, 6000); await wait(9000);
});

await browser.close();
rmSync(tmp, { recursive: true, force: true });
