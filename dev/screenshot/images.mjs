// 画像づくり。コンテナの中で実行する（docker compose --profile screenshot run --rm --build images）。
// 1. brand/svg/ から public/ へ、ページが <img> で使う SVG だけを写す。
//    外から読むのは書体だけ（制約 4 節）なので、SVG の中の @import を取り除く。
// 2. dev/placeholders/*.svg（差し替え用の絵）を 192×108 の PNG にして public/slides/ へ出す。
import { readFileSync, writeFileSync, readdirSync, mkdirSync } from "node:fs";
import { chromium } from "playwright";

const FILES = ["crest.svg", "crest-reverse.svg", "train-car-en.svg", "train-car-hs.svg"];

for (const name of FILES) {
  const src = readFileSync(`brand/svg/${name}`, "utf8");
  const out = src.replace(/<style>\s*@import[^<]*<\/style>/g, "");
  if (/@import/.test(out)) throw new Error(`${name}: @import が残った`);
  writeFileSync(`public/${name}`, out);
  console.log(`書き出し: public/${name}`);
}

mkdirSync("public/slides", { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 192, height: 108 } });
for (const name of readdirSync("dev/placeholders").filter((f) => f.endsWith(".svg"))) {
  const svg = readFileSync(`dev/placeholders/${name}`, "utf8");
  await page.setContent(`<style>html,body{margin:0}svg{display:block}</style>${svg}`);
  const out = `public/slides/${name.replace(/\.svg$/, ".png")}`;
  await page.screenshot({ path: out, clip: { x: 0, y: 0, width: 192, height: 108 } });
  console.log(`書き出し: ${out}`);
}
await browser.close();
