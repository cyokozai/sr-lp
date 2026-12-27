// brand/svg/ から public/ へ、ページが <img> で使う SVG だけを写す。
// 外から読むのは書体だけ（制約 4 節）なので、SVG の中の @import を取り除く。
// 文字を含むロゴ・駅名標・種別は index.html にインラインで入れているので、ここでは扱わない。
import { readFileSync, writeFileSync } from "node:fs";

const FILES = ["crest.svg", "crest-reverse.svg", "train-car-en.svg", "train-car-hs.svg"];

for (const name of FILES) {
  const src = readFileSync(`brand/svg/${name}`, "utf8");
  const out = src.replace(/<style>\s*@import[^<]*<\/style>/g, "");
  if (/@import/.test(out)) throw new Error(`${name}: @import が残った`);
  writeFileSync(`public/${name}`, out);
  console.log(`書き出し: public/${name}`);
}
