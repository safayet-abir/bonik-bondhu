// Records the short silent how-to clips shown at the bottom of the owner pages (SUG-85): the real app at phone
// size, with a pointer and one line of Bangla at the spot where the owner has to tap or type. At most 15 seconds:
// only the steps that matter are shown, the rest is filled in a cut, and the clip ends on the result.
// Needs a LOCAL server on the built app with AI on, after `python -m app.cli reset-demo`, and ffmpeg on PATH.
// It registers sample owners (e2e.*@example.com): remove them with `python -m app.cli delete-test-owners --yes`.
//
// Usage: DEMO_PASSWORD=… node e2e/make-howto.mjs <baseUrl> <workDir> <receipt.jpg> <its total> [clip clip …]
// Output: public/howto/<clip>.mp4 + .webp (its picture before play)
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const [base, work, receipt, total, ...only] = process.argv.slice(2);
const demoPw = process.env.DEMO_PASSWORD;
if (!work || !receipt || !(Number(total) > 0) || !demoPw) throw new Error("usage: DEMO_PASSWORD=… make-howto.mjs <base> <workDir> <receipt.jpg> <its total> [clips]");
if (!/localhost|127\.0\.0\.1/.test(base)) throw new Error("local server only: this writes sample data");
const out = fileURLToPath(new URL("../public/howto/", import.meta.url));
mkdirSync(out, { recursive: true });

const day = (n) => new Date(Date.now() + 6 * 3600e3 + n * 86400e3).toISOString().slice(0, 10); // Asia/Dhaka
const browser = await chromium.launch({ channel: "msedge" });
const newPage = async () => (await browser.newContext({
  viewport: { width: 360, height: 640 }, deviceScaleFactor: 2, locale: "bn-BD", hasTouch: true,
})).newPage();

// ------------------------------------------------------------------ sample owners, filled through the app's own API
const call = (page) => async (method, path, data) => {
  const r = await page.request.fetch(`${base}/api/v1${path}`, { method, data, headers: { "X-BB-Client": "web" }, timeout: 90_000 });
  if (!r.ok()) throw new Error(`${method} ${path} → ${r.status()} ${(await r.text()).slice(0, 300)}`);
  return r.status() === 204 ? null : r.json();
};
async function owner(profile) {
  const page = await newPage();
  const api = call(page);
  const phone = `018${String(Math.floor(Math.random() * 1e8)).padStart(8, "0")}`;
  const password = `Bazar-${Math.random().toString(36).slice(2, 10)}`;
  await api("POST", "/auth/register", { full_name: "নমুনা মালিক", phone, email: `e2e.${phone}@example.com`, password });
  await api("POST", "/auth/login", { phone, password });
  const p = await api("POST", "/profiles", { district: "ঢাকা", upazila: "সাভার", household_withdrawal_monthly: "9000", ...profile });
  return { page, api: (m, path, d) => api(m, `/profiles/${p.id}${path}`, d), pid: p.id, code: p.share_code };
}

const shop = await owner({ display_name: "নমুনা মুদি দোকান", activity_type: "shop", business_category: "মুদি দোকান" });
const s1 = (await shop.api("POST", "/suppliers", { display_name: "করিম হোলসেল", goods_supplied: "চাল, ডাল", district: "গাজীপুর", upazila: "কালিয়াকৈর" })).id;
for (let k = 0; k <= 8; k++) {
  const d = day(-7 * k - 1);
  for (const [txn_type, amount, more] of [["sale_cash", 50000 + k * 700], ["sale_credit", 4000], ["purchase_cash", 31000, { supplier_id: s1 }],
                                          ["operating_expense", 2500, { category: "rent" }]])
    await shop.api("POST", "/transactions", { txn_type, amount: String(amount), value_date: d, ...more });
}
const farm = await owner({ display_name: "নমুনা ধান ক্ষেত", activity_type: "crop_farm", business_category: "ধান চাষ" });
const season = (await farm.api("POST", "/seasons", {
  crop_name: "ধান", season_name: "aman", season_label: "২০২৬", area_value: "150", area_unit: "decimal",
  sowing_date: day(-60), expected_harvest_date: day(50),
  expected_output_low: "2700", expected_output_expected: "3300", expected_output_high: "3750",
  expected_price_low: "28", expected_price_expected: "32", expected_price_high: "35",
})).id;
for (const [category, item_name, quantity, unit, unit_cost] of [["seed", "বীজ", "1", "থোক", "4500"], ["fertilizer", "ইউরিয়া", "10", "বস্তা", "1350"], ["irrigation", "সেচ", "1", "থোক", "9000"]])
  await farm.api("POST", `/seasons/${season}/cost-items`, { category, item_name, quantity, unit, unit_cost });

// ------------------------------------------------------------------ the camera
/** Films `page`; time spent inside cut() is left out of the clip. */
async function film(page, name, run) {
  const dir = join(work, name);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const frames = []; // [file, clip time in s]
  let on = false, start = 0, clock = 0;
  const add = (data, at) => {
    if (!data) return;
    const file = `${String(frames.length).padStart(4, "0")}.jpg`;
    writeFileSync(join(dir, file), data);
    frames.push([file, Math.max(at, frames.at(-1)?.[1] ?? 0)]);
  };
  let shot = null, scrolling = false;
  const shoot = () => (shot = page.screenshot({ type: "jpeg", quality: 92 }).catch(() => null)); // a page change can spoil one
  const roll = async () => {
    add(await shoot(), clock); // the first picture after a cut
    start = Date.now() / 1000;
    on = true;
  };
  let filming = true;
  const camera = (async () => {
    while (filming) {
      if (!on || scrolling) { await new Promise((r) => setTimeout(r, 20)); continue; }
      const t = clock + Date.now() / 1000 - start;
      const data = await shoot();
      if (on) add(data, t);
    }
  })();
  const cut = async (fn) => { // leave fn() out of the clip
    clock += Date.now() / 1000 - start;
    on = false;
    await fn();
    await page.waitForTimeout(350);
    await roll();
  };
  /** Pointer + one line at `target`; then tap it, or type into it. */
  const at = async (target, text, { type, tap = !type, read = 1200, after = 400 } = {}) => {
    const el = target.first();
    await el.waitFor();
    // scroll between pictures: one taken while the page is moving comes out torn
    const [from, to] = await el.evaluate((n) => {
      const r = n.getBoundingClientRect();
      const want = scrollY + r.top + Math.min(r.height, 200) / 2 - innerHeight * 0.5;
      return [scrollY, Math.max(0, Math.min(want, document.documentElement.scrollHeight - innerHeight))];
    });
    if (Math.abs(to - from) > 4) {
      scrolling = true;
      await shot;
      for (let k = 1; k <= 8; k++) {
        await page.evaluate((y) => scrollTo(0, y), from + (to - from) * (k / 8) * (2 - k / 8));
        const t = clock + Date.now() / 1000 - start;
        add(await shoot(), t);
      }
      scrolling = false;
    }
    const b = await el.boundingBox();
    await page.evaluate(draw, { b, text, field: await el.evaluate((n) => /^(INPUT|SELECT)$/.test(n.tagName) && n.type !== "checkbox") });
    await page.waitForTimeout(380 + read);
    await page.evaluate(() => document.getElementById("howto-hand")?.style.setProperty("transform", "scale(.8)"));
    await page.waitForTimeout(160);
    if (type) { await el.click(); await el.fill(""); await el.pressSequentially(type, { delay: 60 }); await page.waitForTimeout(250); }
    await page.evaluate(() => {
      document.getElementById("howto-hand")?.style.setProperty("transform", "none");
      for (const id of ["howto-say", "howto-ring"]) document.getElementById(id)?.style.setProperty("opacity", "0");
    });
    if (tap) await el.click(); // the line is gone before the next page opens
    await page.waitForTimeout(after);
  };
  await roll();
  await page.waitForTimeout(150); // straight to the point
  try {
    await run({ page, at, cut, hold: (ms) => page.waitForTimeout(ms) });
  } finally {
    on = filming = false;
    await camera;
  }
  const end = frames.at(-1)[1] + 0.1;
  if (end > 15) throw new Error(`${end.toFixed(1)} s is too long: people skip it`);
  const list = frames.map(([f, t], i) => `file '${f}'\nduration ${Math.max(0.001, (frames[i + 1]?.[1] ?? end) - t).toFixed(4)}`);
  writeFileSync(join(dir, "list.txt"), `${list.join("\n")}\nfile '${frames.at(-1)[0]}'\n`);
  const mp4 = join(out, `${name}.mp4`);
  const ff = (args) => execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...args], { cwd: dir });
  ff(["-f", "concat", "-i", "list.txt", "-vf", "scale=720:1280,fps=20", "-an", "-c:v", "libx264", "-preset", "veryslow",
      "-crf", "29", "-tune", "animation", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4]);
  ff(["-ss", "1.6", "-i", mp4, "-frames:v", "1", "-vf", "scale=360:-1", "-c:v", "libwebp", "-quality", "70", join(out, `${name}.webp`)]);
  console.log(`✓ ${name}: ${end.toFixed(1)} s, ${Math.round(statSync(mp4).size / 1024)} KB, ${frames.length} pictures`);
}

/** Runs in the page: ring around the target, hand on it, the line right above or below it. */
function draw({ b, text, field }) {
  const make = (id, css) => {
    let n = document.getElementById(id);
    if (!n) { n = document.createElement("div"); n.id = id; n.style.cssText = `position:fixed;pointer-events:none;z-index:99999;${css}`; document.documentElement.append(n); }
    return n;
  };
  const ring = make("howto-ring", "border:4px solid #e2b54f;border-radius:14px");
  const hand = make("howto-hand", "left:300px;top:560px;width:46px;height:46px;transform-origin:30% 10%;transition:left .38s ease-out,top .38s ease-out,transform .14s;filter:drop-shadow(0 2px 3px #0008)");
  hand.innerHTML = '<svg viewBox="0 0 24 24" width="46" height="46" fill="#fff" stroke="#14201d" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"><path d="M8 13.500V4.500a1.500 1.500 0 0 1 3 0V11v-1.500a1.500 1.500 0 0 1 3 0V11.500v-1a1.500 1.500 0 0 1 3 0V12.500v-1a1.500 1.500 0 0 1 3 0V16a6 6 0 0 1-6 6h-2c-2.100 0-3-.6-4.300-2.200L4.300 14.700a1.500 1.500 0 0 1 2.300-1.900z"/></svg>';
  const say = make("howto-say", "left:12px;right:12px;width:max-content;max-width:336px;margin:0 auto;padding:10px 16px;border-radius:14px;background:#14201d;color:#fff;font:600 20px/1.4 'Noto Sans Bengali',sans-serif;text-align:center;border:3px solid #e2b54f");
  Object.assign(ring.style, { left: `${b.x - 6}px`, top: `${b.y - 6}px`, width: `${b.width + 12}px`, height: `${b.height + 12}px`, opacity: 1 });
  void hand.offsetWidth; // first time: start from the corner, then glide
  hand.style.left = `${Math.min(b.x + b.width * 0.6, 310)}px`;
  hand.style.top = `${b.y + Math.min(b.height / 2, 120) - 4}px`;
  say.textContent = text;
  const h = say.offsetHeight;
  const above = b.y - h - (field ? 44 : 18); // leave the name of the field readable
  say.style.top = `${above > 60 ? above : Math.min(b.y + b.height + 50, innerHeight - h - 12)}px`; // clear of the hand
  say.style.opacity = 1;
}

// ------------------------------------------------------------------ the clips
const btn = (c, name) => c.page.getByRole("button", { name, exact: true });
const label = (c, name) => c.page.getByLabel(name);
const text = (c, s) => c.page.getByText(s).first();
const SAVE = "সংরক্ষণ করুন";
const zeros = async (c) => {
  for (const l of [/অন্যান্য প্রয়োজনীয় খরচ/, "জরুরি প্রয়োজনে বাড়তি টাকা", /এই কেনায় নিজের/, "আগে থেকেই ব্যবস্থা করা অন্য উৎসের টাকা"]) await label(c, l).fill("0");
};
const toStep5 = async (c) => { // from step 3: the old-loans step, then the plan
  await btn(c, "পরের ধাপ").click();
  await c.page.waitForURL(/step\/4$/);
  const none = btn(c, "আমার এখন কোনো ঋণ নেই");
  await none.or(c.page.locator("main button:enabled", { hasText: "পরের ধাপ" })).first().waitFor(); // "next" opens when loans are known
  if (await none.count()) await none.click();
  await btn(c, "পরের ধাপ").click();
  await c.page.waitForURL(/step\/5$/);
};
/** One finished loan check for the shop, used by `result` and `share`. */
async function shopCheck() {
  if ((await shop.api("GET", "/financing-requests")).items.some((r) => r.latest_assessment && !r.latest_assessment.is_stale)) return;
  const r = await shop.api("POST", "/financing-requests", {
    requested_amount: "60000", purpose_text: "ঈদের আগে চাল আর ডাল কিনব", purpose_category: "inventory",
  });
  await shop.api("POST", `/financing-requests/${r.id}/items`, { item_name: "চালের বস্তা", quantity: "20", unit: "বস্তা", unit_price: "3000", price_source_type: "supplier_quote" });
  await shop.api("PATCH", `/financing-requests/${r.id}`, {
    associated_expenses: "0", liquidity_buffer: "0", cash_safely_available: "0", committed_financing: "0", current_cash_balance: "15000",
    schedule_type: "equal_installments", installment_count: 8, installment_frequency: "weekly", first_due_date: day(8),
    interest_fees_total: "4000", minimum_cash_reserve: "5000",
  });
  if (!(await shop.api("GET", "/debts")).items.length) await shop.api("POST", "/debts/declare-none");
  await shop.api("POST", `/financing-requests/${r.id}/assessments`);
}

const CLIPS = {
  // guest
  start: { path: "/register", run: async (c) => {
    const phone = `019${String(Math.floor(Math.random() * 1e8)).padStart(8, "0")}`;
    const pw = `Bazar-${Math.random().toString(36).slice(2, 6)}`;
    await c.at(label(c, "পুরো নাম"), "আপনার নাম লিখুন", { type: "নমুনা মালিক", read: 900 });
    await c.at(label(c, "মোবাইল নম্বর"), "মোবাইল নম্বর ও ইমেইল দিন", { tap: false, read: 1100, after: 200 });
    await c.cut(async () => { await label(c, "মোবাইল নম্বর").fill(phone); await label(c, "ইমেইল").fill(`e2e.${phone}@example.com`); });
    await c.at(label(c, "পাসওয়ার্ড"), "একটা পাসওয়ার্ড বানান", { type: pw, read: 900 });
    await c.at(btn(c, "অ্যাকাউন্ট খুলুন"), "এখানে চাপুন", { read: 700, after: 200 });
    await c.cut(async () => {
      await text(c, "অ্যাকাউন্ট খোলা হয়েছে").waitFor();
      await label(c, "পাসওয়ার্ড").fill(pw);
    });
    await c.at(btn(c, "লগইন করুন"), "পাসওয়ার্ড দিয়ে লগইন করুন", { read: 1000, after: 900 });
  } },
  profile: { who: shop, path: "/profiles/new", run: async (c) => {
    await c.at(label(c, "ব্যবসার নাম"), "ব্যবসার নাম লিখুন", { type: "নমুনা স্টোর" });
    await c.at(btn(c, "দোকান"), "দোকান না খামার, বেছে নিন");
    await c.at(btn(c, SAVE), "এখানে চাপুন", { after: 1500 });
  } },
  // shop
  sale: { who: shop, path: "home", run: async (c) => {
    await c.at(btn(c, "নগদ বিক্রি"), "নগদ বিক্রি হলে এখানে চাপুন");
    await c.at(label(c, "পরিমাণ (টাকা)"), "কত টাকা বিক্রি, লিখুন", { type: "৮৫০০" });
    await c.at(btn(c, SAVE), "এখানে চাপুন", { read: 900 });
    await c.at(text(c, "সংরক্ষণ হয়েছে"), "হয়ে গেছে!", { tap: false, after: 300 });
  } },
  baki: { who: shop, path: "home", run: async (c) => {
    await c.at(btn(c, "বাকিতে বিক্রি"), "বাকিতে দিলে এখানে চাপুন");
    await c.at(label(c, "পরিমাণ (টাকা)"), "কত টাকা বাকি, লিখুন", { type: "১২০০", read: 900 });
    await c.at(label(c, "নোট (ইচ্ছা হলে)"), "কে নিল, নোটে লিখুন", { type: "রহিম ভাই", read: 900 });
    await c.at(btn(c, SAVE), "এখানে চাপুন", { read: 600, after: 200 });
    await c.cut(() => go(c.page, shop, "entries/new"));
    await c.at(btn(c, "বাকি আদায়"), "পরে টাকা পেলে এখানে চাপুন", { after: 900 });
  } },
  summary: { who: shop, path: "more", run: async (c) => {
    await c.at(c.page.getByRole("link", { name: "টাকার সারাংশ" }), "এখানে চাপুন");
    await c.at(btn(c, "এই মাস"), "কত দিনের হিসাব, বেছে নিন");
    await c.at(c.page.locator("main .tabular"), "কত এল, কত গেল, এখানে দেখুন", { tap: false, read: 2200 });
  } },
  supplier: { who: shop, path: "suppliers", run: async (c) => {
    await c.at(btn(c, "সরবরাহকারী যোগ করুন"), "এখানে চাপুন", { read: 1000 });
    await c.at(label(c, "সরবরাহকারীর নাম"), "যার কাছ থেকে মাল কেনেন", { type: "সাভার তেল ঘর" });
    await c.at(label(c, "কী মাল দেন?"), "কী মাল দেন, লিখুন", { type: "তেল", read: 1000 });
    await c.cut(() => label(c, "জেলা").first().fill("ঢাকা"));
    await c.at(btn(c, SAVE), "এখানে চাপুন", { read: 700 });
    await c.at(text(c, "সাভার তেল ঘর"), "হয়ে গেছে!", { tap: false, read: 1100, after: 200 });
  } },
  debt: { who: shop, path: "debts", run: async (c) => {
    await c.at(btn(c, "ঋণ যোগ করুন"), "ঋণ থাকলে এখানে চাপুন", { read: 1100 });
    await c.cut(async () => { await label(c, "নাম বা নোট").fill("সমিতির ঋণ"); await label(c, "শুরুতে কত ঋণ নিয়েছিলেন (Tk)").fill("20000"); });
    await c.at(label(c, "এখনও শোধ বাকি (Tk)"), "আর কত শোধ বাকি", { type: "৮০০০", read: 1000 });
    await c.at(label(c, "কিস্তি (Tk)"), "প্রতি কিস্তি কত টাকা", { type: "১০০০", read: 1000 });
    await c.cut(() => label(c, "পরের কিস্তির তারিখ").fill(day(6)));
    await c.at(label(c, "পরের কিস্তির তারিখ"), "পরের কিস্তি কবে", { tap: false, read: 900, after: 200 });
    await c.at(btn(c, SAVE), "এখানে চাপুন", { read: 700 });
    await c.at(text(c, "সমিতির ঋণ"), "হয়ে গেছে!", { tap: false, read: 1100, after: 200 });
  } },
  forecast: { who: shop, path: "more", run: async (c) => {
    await c.at(c.page.getByRole("link", { name: /পূর্বাভাস/ }), "এখানে চাপুন");
    await c.at(c.page.locator("main table"), "সামনে কত টাকা থাকতে পারে", { tap: false, read: 2300 });
    await c.at(btn(c, "কীভাবে হিসাব হলো?"), "কীভাবে হিসাব হলো, দেখুন", { after: 1500 });
  } },
  loan: { who: shop, path: "financing/new", run: async (c) => {
    await c.at(label(c, "কত টাকা চান?"), "কত টাকা দরকার", { type: "৬০০০০", read: 900 });
    await c.cut(async () => {
      await label(c, "কী কাজে লাগবে?").fill("চাল-ডাল কিনব");
      await btn(c, "পরের ধাপ").click();
      await label(c, "জিনিসের নাম").fill("চালের বস্তা");
      await label(c, "পরিমাণ").first().fill("20");
      await c.page.getByLabel("একক", { exact: true }).fill("বস্তা");
    });
    await c.at(label(c, "প্রতি এককের দাম (টাকা)"), "কী কিনবেন আর দাম লিখুন", { type: "৩০০০", read: 1100 });
    await c.cut(async () => {
      await btn(c, "জিনিস যোগ করুন").last().click();
      await c.page.waitForTimeout(800);
      await btn(c, "পরের ধাপ").click();
      await c.page.waitForURL(/step\/3$/);
      await zeros(c);
      await label(c, /এখন হাতে কত টাকা আছে/).fill("15000");
      await toStep5(c);
      await label(c, "প্রথম কিস্তির তারিখ").fill(day(8));
      await label(c, "মোট সুদ + ফি (টাকা)").fill("4000");
      await label(c, /সবসময় হাতে রাখতে হবে/).fill("5000");
    });
    await c.at(label(c, "কিস্তির সংখ্যা"), "কয় কিস্তিতে শোধ করবেন", { type: "৮", read: 1000 });
    await c.at(btn(c, "যাচাই করুন"), "এখানে চাপুন", { read: 800, after: 0 });
    await c.cut(() => text(c, "এটি ঋণ অনুমোদন নয়").waitFor()); // no blank page while it loads
    await c.at(text(c, "এটি ঋণ অনুমোদন নয়"), "ফল দেখুন। সিদ্ধান্ত ঋণদাতার", { tap: false, read: 1900 });
  } },
  result: { who: shop, path: async () => { await shopCheck(); return "financing"; }, run: async (c) => {
    await c.at(c.page.locator("main ul a"), "আপনার যাচাইয়ে চাপুন");
    await c.at(text(c, "এটি ঋণ অনুমোদন নয়"), "কিস্তি দিতে পারবেন কি না, দেখুন", { tap: false, read: 1800 });
    await c.at(tab(c, /^ঝুঁকি/), "কী সমস্যা হতে পারে, দেখুন", { after: 1200 });
    await c.at(tab(c, /^খবর/), "আপনার এলাকার খবর দেখুন", { after: 1200 });
  } },
  share: { who: shop, path: async () => {
    await shopCheck();
    const L = await newPage();
    const api = call(L);
    await api("POST", "/auth/login", { phone: "01900000101", password: demoPw });
    await api("POST", "/lender/access-requests", {
      share_code: shop.code, message: null, benchmarks: [], requested_sections: ["profile_summary", "financing_request", "money_summary", "forecast"],
    });
    await L.context().close();
    return "sharing";
  }, run: async (c) => {
    await c.at(btn(c, "কোড কপি"), "এই কোড ঋণদাতাকে দিন");
    await c.at(btn(c, "অনুমতি দিন"), "অনুরোধ এলে এখানে চাপুন");
    await c.at(btn(c, /^(৭|7) দিন$/), "কত দিন দেখবে, বেছে নিন", { read: 1000 });
    await c.at(btn(c, "অনুমতি দিন").last(), "রাজি থাকলে এখানে চাপুন", { read: 900, after: 700 });
    await c.at(btn(c, "শেয়ার বন্ধ করুন"), "যেকোনো সময় বন্ধ করতে পারবেন", { tap: false, read: 1500 });
  } },
  ask: { who: shop, path: "advisor", run: (c) => ask(c, "এই মাসে কত বিক্রি হলো?") },
  // both
  photo: { who: shop, path: "photo", run: async (c) => {
    await c.at(text(c, "ছবি তুলুন বা বেছে নিন"), "রসিদের ছবি তুলুন", { tap: false });
    await c.cut(() => c.page.locator("input[type=file]").setInputFiles({ name: "receipt.jpg", mimeType: "image/jpeg", buffer: readFileSync(receipt) }));
    await c.hold(500);
    await c.at(c.page.getByRole("checkbox"), "AI-কে পড়তে অনুমতি দিন", { read: 1000 });
    await c.at(btn(c, "AI দিয়ে পড়ুন"), "এখানে চাপুন", { read: 900, after: 200 });
    await c.cut(() => c.page.waitForURL(/draft=/, { timeout: 90_000 }));
    const read = Number(await label(c, "পরিমাণ (টাকা)").inputValue());
    if (read !== Number(total)) throw new Error(`AI read ${read}, the receipt says ${total}: do not teach that`);
    await c.at(label(c, "পরিমাণ (টাকা)"), "টাকা ঠিক আছে কি না, মিলিয়ে নিন", { tap: false, read: 1700 });
    await c.at(btn(c, SAVE), "ঠিক থাকলে এখানে চাপুন", { read: 900, after: 1100 });
  } },
  fix: { who: shop, path: "entries", run: async (c) => {
    await c.at(c.page.locator("main ul a"), "ভুল এন্ট্রিতে চাপুন", { read: 1000 });
    await c.at(btn(c, "ভুল হয়েছে? বাতিল করুন"), "এখানে চাপুন", { read: 700 });
    await c.at(label(c, "কেন বাতিল করছেন?"), "কারণ লিখুন", { type: "ভুল টাকা লিখেছি", read: 900 });
    await c.at(btn(c, "এন্ট্রি বাতিল করুন"), "এখানে চাপুন", { read: 700 });
    await c.at(text(c, "কারণ: ভুল টাকা লিখেছি"), "বাতিল! এবার ঠিকটা লিখুন", { tap: false, read: 1300, after: 200 });
  } },
  // farm
  market: { who: farm, path: "home", run: async (c) => {
    await c.at(btn(c, "বিক্রির আগে বাজারদর দেখুন"), "এখানে চাপুন", { after: 200 });
    await c.cut(() => label(c, "পণ্যের নাম লিখে খুঁজুন").waitFor({ timeout: 60_000 }));
    await c.at(label(c, "জেলা"), "আপনার জেলা বেছে নিন", { tap: false });
    await c.at(label(c, "পণ্যের নাম লিখে খুঁজুন"), "ফসলের নাম লিখুন", { type: "আলু" });
    await c.at(c.page.locator("main section").last().locator("li"), "পাইকারি আর খুচরা দাম দেখুন", { tap: false, read: 2000 });
  } },
  season: { who: farm, path: "home", run: async (c) => {
    await c.at(btn(c, "নতুন মৌসুম"), "এখানে চাপুন", { read: 900 });
    await c.at(c.page.getByLabel("ফসল", { exact: true }), "কী চাষ করবেন", { type: "আলু", read: 1000 });
    await c.cut(async () => { await btn(c, "শীতের সবজি").click(); await c.page.getByLabel("একক", { exact: true }).selectOption("decimal"); });
    await c.at(label(c, "জমির পরিমাণ"), "কতটুকু জমি", { type: "৫০", read: 900 });
    await c.cut(async () => {
      await label(c, "বপনের তারিখ").fill(day(2));
      await label(c, "ফসল তোলার তারিখ").fill(day(92));
      for (const [i, v] of ["3500", "4200", "5000", "18", "22", "26"].entries()) await c.page.getByLabel(/^(কম|সম্ভাব্য|বেশি)$/).nth(i).fill(v);
    });
    await c.at(c.page.getByLabel("কম", { exact: true }), "কত কেজি হতে পারে", { tap: false, read: 1100 });
    await c.at(btn(c, SAVE), "এখানে চাপুন", { read: 800, after: 1300 });
  } },
  cost: { who: farm, path: `seasons/${season}`, run: async (c) => {
    await c.at(btn(c, "দিলাম ✓"), "খরচ দিলে এখানে চাপুন");
    await c.at(label(c, "পরিমাণ (টাকা)"), "কত টাকা দিলেন, মিলিয়ে নিন", { tap: false, read: 1500 });
    await c.at(btn(c, SAVE), "এখানে চাপুন", { after: 700 });
    await c.at(text(c, "দেওয়া হয়েছে"), "হয়ে গেছে!", { tap: false, read: 1200 });
  } },
  loan_farm: { who: farm, path: "financing/new", run: async (c) => {
    await c.at(label(c, "কত টাকা চান?"), "কত টাকা দরকার", { type: "১৮০০০", read: 900 });
    await c.cut(async () => {
      await label(c, "কী কাজে লাগবে?").fill("সার আর সেচ");
      await label(c, "মৌসুম").selectOption(season);
      await btn(c, "পরের ধাপ").click();
      await btn(c, "যোগ").first().waitFor();
    });
    await c.at(btn(c, "যোগ"), "যা কিনবেন, ‘যোগ’ চাপুন", { read: 1100 });
    await c.cut(async () => {
      await c.page.waitForTimeout(800);
      if (await btn(c, "যোগ").count()) { await btn(c, "যোগ").first().click(); await c.page.waitForTimeout(800); }
      await btn(c, "পরের ধাপ").click();
      await c.page.waitForURL(/step\/3$/);
      await zeros(c);
      await label(c, /এখন হাতে কত টাকা আছে/).fill("25000");
      await toStep5(c);
      await btn(c, "এককালীন").click();
      await label(c, "মোট সুদ + ফি (টাকা)").fill("1500");
      await label(c, /সবসময় হাতে রাখতে হবে/).fill("2000");
      await label(c, "শোধের তারিখ").fill(day(70));
    });
    await c.at(label(c, "শোধের তারিখ"), "ফসল বেচে কবে শোধ করবেন", { tap: false, read: 1200 });
    await c.at(btn(c, "যাচাই করুন"), "এখানে চাপুন", { read: 800, after: 0 });
    await c.cut(() => text(c, "এটি ঋণ অনুমোদন নয়").waitFor()); // no blank page while it loads
    await c.at(text(c, "এটি ঋণ অনুমোদন নয়"), "ফল দেখুন। সিদ্ধান্ত ঋণদাতার", { tap: false, read: 1900 });
  } },
  ask_farm: { who: farm, path: "advisor", run: (c) => ask(c, "ধানে এ পর্যন্ত কত টাকা খরচ করেছি?") },
  harvest: { who: farm, path: `seasons/${season}`, run: async (c) => {
    await c.at(btn(c, "ফসল তোলা লিখুন"), "ফসল তুলে এখানে চাপুন");
    await c.at(label(c, "আসল ফলন (কেজি)"), "কত কেজি পেলেন, লিখুন", { type: "৩১০০", read: 1000 });
    await c.cut(async () => { await btn(c, SAVE).click(); await btn(c, "বিক্রি লিখুন").first().waitFor(); });
    await c.at(btn(c, "বিক্রি লিখুন"), "বেচলে এখানে চাপুন", { read: 1100 });
    await c.at(label(c, "পরিমাণ (টাকা)"), "কত টাকায় বেচলেন", { type: "৯৯২০০", read: 1000 });
    await c.at(btn(c, SAVE), "এখানে চাপুন", { read: 800, after: 1300 });
  } },
};

function tab(c, name) { return c.page.getByRole("button", { name }).or(c.page.getByRole("tab", { name })); }
async function ask(c, question) {
  await c.at(label(c, "আপনার প্রশ্ন"), "নিজের ভাষায় প্রশ্ন লিখুন", { type: question });
  await c.at(btn(c, "জিজ্ঞেস করুন"), "এখানে চাপুন", { after: 200 });
  const answer = c.page.locator("main ol[aria-live] li").nth(1);
  await c.cut(() => answer.locator("p").first().waitFor({ timeout: 60_000 }));
  await c.at(answer, "উত্তর আসবে আপনার হিসাব থেকে", { tap: false, read: 2300 });
}
async function go(page, who, path) {
  await page.goto(path.startsWith("/") ? base + path : `${base}/p/${who.pid}/${path}`);
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.fonts.ready);
}

let failed = 0;
for (const [name, { who, path, run }] of Object.entries(CLIPS)) {
  if (only.length && !only.includes(name)) continue;
  const page = who?.page ?? await newPage();
  page.setDefaultTimeout(15_000);
  try {
    await go(page, who, typeof path === "function" ? await path() : path);
    await film(page, name, run);
  } catch (err) {
    failed++;
    await page.screenshot({ path: join(work, `fail-${name}.png`) }).catch(() => {});
    console.log(`✗ ${name}: ${String(err).slice(0, 500)}`);
  }
}
await browser.close();
process.exitCode = failed ? 1 : 0;
