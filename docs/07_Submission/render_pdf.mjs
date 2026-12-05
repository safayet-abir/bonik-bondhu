// Render the one-page summary to PDF (A4) + a PNG preview, with the app's own fonts and logo.
// Usage (from the repo root): node docs/07_Submission/render_pdf.mjs
import { fileURLToPath, pathToFileURL } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const { chromium } = await import(pathToFileURL(join(here, "../../frontend/node_modules/playwright/index.mjs")).href);
const browser = await chromium.launch({ channel: "msedge" });
const page = await browser.newPage({ viewport: { width: 794, height: 1123 }, deviceScaleFactor: 2 });
await page.goto(pathToFileURL(join(here, "one_page_summary.html")).href);
await page.evaluate(() => document.fonts.ready);
await page.pdf({ path: join(here, "Bonik_Bondhu_One_Page_Summary.pdf"), format: "A4", printBackground: true,
                 preferCSSPageSize: true, pageRanges: "1" });
await page.screenshot({ path: join(here, "one_page_summary_preview.png") });
await browser.close();
console.log("PDF + preview written to", here);
