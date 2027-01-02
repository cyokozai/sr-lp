// public/ 直下の *.html を幅 320・375・768・1280 で全体撮影し、screenshots/ へ出す。
import { readdirSync, mkdirSync } from "node:fs";
import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://caddy";
const WIDTHS = [320, 375, 768, 1280];
const pages = readdirSync("public").filter((f) => f.endsWith(".html"));
mkdirSync("screenshots", { recursive: true });

const browser = await chromium.launch();
for (const file of pages) {
  for (const width of WIDTHS) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    await page.goto(`${BASE_URL}/${file === "index.html" ? "" : file}`, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    const out = `screenshots/${file.replace(/\.html$/, "")}-${width}.png`;
    await page.screenshot({ path: out, fullPage: true });
    console.log(`撮影: ${out}`);
    await page.close();
  }
}
await browser.close();
