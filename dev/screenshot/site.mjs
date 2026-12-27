// 芝山旅客鉄道 LP の機能の検査。1 件ずつ PASS／FAIL を出し、1 件でも FAIL なら終了コード 1。
// 各検査は (browser, prepare) を受け取る。prepare はページを開く前に壊す細工を入れる口で、
// 末尾の「対照」がこれを使い、わざと壊したときに検査が FAIL になることを確かめる。
import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://caddy";
const WIDTHS = [375, 768, 1280];
const SHU = [200, 16, 46]; // 朱 #C8102E
const ASAHI = [242, 201, 76]; // 朝日の黄 #F2C94C
const FICTION_NOTE = "芝山旅客鉄道は架空の鉄道会社です。実在の団体・路線とは関係ありません。";

const noop = async () => {};

async function open(browser, { width = 1280, js = true, scale = 1, prepare = noop } = {}) {
  const context = await browser.newContext({
    viewport: { width, height: 900 },
    javaScriptEnabled: js,
    deviceScaleFactor: scale,
  });
  context.setDefaultTimeout(5000);
  const page = await context.newPage();
  const problems = [];
  page.on("console", (m) => m.type() === "error" && problems.push(`console: ${m.text()}`));
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("response", (r) => r.status() >= 400 && problems.push(`${r.status()} ${r.url()}`));
  await prepare(page);
  const response = await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  return { context, page, response, problems };
}

function assert(cond, message) {
  if (!cond) throw new Error(message);
}

// 要素を撮り、指定の色に近い画素の数を数える（ブラウザの canvas で PNG を読む）。
async function countColor(page, locator, [r, g, b], tol = 40) {
  const png = (await locator.screenshot()).toString("base64");
  return page.evaluate(
    async ({ png, r, g, b, tol }) => {
      const img = new Image();
      img.src = `data:image/png;base64,${png}`;
      await img.decode();
      const c = document.createElement("canvas");
      c.width = img.naturalWidth;
      c.height = img.naturalHeight;
      const ctx = c.getContext("2d");
      ctx.drawImage(img, 0, 0);
      const d = ctx.getImageData(0, 0, c.width, c.height).data;
      let n = 0;
      for (let i = 0; i < d.length; i += 4) {
        if (Math.abs(d[i] - r) < tol && Math.abs(d[i + 1] - g) < tol && Math.abs(d[i + 2] - b) < tol) n++;
      }
      return n;
    },
    { png, r, g, b, tol },
  );
}

const checks = {
  async headings(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    const levels = await page.$$eval("h1, h2, h3, h4, h5, h6", (hs) => hs.map((h) => Number(h.tagName[1])));
    await context.close();
    assert(levels.filter((l) => l === 1).length === 1, `h1 の数が 1 ではない: ${levels.join(",")}`);
    assert(levels[0] === 1, "最初の見出しが h1 ではない");
    for (let i = 1; i < levels.length; i++) {
      assert(levels[i] <= levels[i - 1] + 1, `見出しのレベルが飛んでいる: h${levels[i - 1]} の次に h${levels[i]}`);
    }
  },

  async noHorizontalScroll(browser, prepare) {
    for (const width of WIDTHS) {
      const { context, page } = await open(browser, { width, prepare });
      const [sw, iw] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
      await context.close();
      assert(sw <= iw, `幅 ${width}: scrollWidth ${sw} > innerWidth ${iw}`);
    }
  },

  async menuToggle(browser, prepare) {
    const { context, page } = await open(browser, { width: 375, prepare });
    const toggle = page.getByRole("button", { name: /メニューを(開く|閉じる)/ });
    const nav = page.getByRole("navigation", { name: "グローバルナビゲーション" });
    assert((await toggle.getAttribute("aria-expanded")) === "false", "初期の aria-expanded が false ではない");
    assert((await toggle.getAttribute("aria-label")) === "メニューを開く", "初期の aria-label が「メニューを開く」ではない");
    const firstLink = nav.getByRole("link").first();
    assert(!(await firstLink.isVisible()), "閉じているのにナビのリンクが見えている");
    await toggle.click();
    assert((await toggle.getAttribute("aria-expanded")) === "true", "開いても aria-expanded が true にならない");
    assert((await toggle.getAttribute("aria-label")) === "メニューを閉じる", "開いても aria-label が「メニューを閉じる」にならない");
    assert(await firstLink.isVisible(), "開いてもナビのリンクが見えない");
    await page.keyboard.press("Escape");
    assert((await toggle.getAttribute("aria-expanded")) === "false", "Esc で閉じない");
    assert(await toggle.evaluate((el) => el === document.activeElement), "Esc で閉じたあとフォーカスがボタンに戻らない");
    await toggle.click();
    await firstLink.click();
    assert((await toggle.getAttribute("aria-expanded")) === "false", "ナビのリンクを押しても閉じない");
    await context.close();

    const wide = await open(browser, { width: 1280, prepare });
    const wideToggle = wide.page.locator("[data-nav-toggle]");
    const wideLink = wide.page.getByRole("navigation", { name: "グローバルナビゲーション" }).getByRole("link").first();
    assert(!(await wideToggle.isVisible()), "幅 1280 でメニューのボタンが見えている");
    assert(await wideLink.isVisible(), "幅 1280 でナビのリンクが見えない");
    await wide.context.close();
  },

  async worksWithoutJs(browser, prepare) {
    for (const width of [375, 1280]) {
      const { context, page } = await open(browser, { width, js: false, prepare });
      const navLinks = page.getByRole("navigation", { name: "グローバルナビゲーション" }).getByRole("link");
      const n = await navLinks.count();
      assert(n >= 5, `JS なし・幅 ${width}: ナビのリンクが ${n} 本しかない`);
      for (let i = 0; i < n; i++) {
        const link = navLinks.nth(i);
        assert(await link.isVisible(), `JS なし・幅 ${width}: ナビのリンク ${i + 1} 本目が見えない`);
        const href = await link.getAttribute("href");
        assert(href?.startsWith("#") && (await page.locator(href).count()) === 1, `JS なし: リンク先 ${href} が無い`);
      }
      assert(!(await page.locator("[data-nav-toggle]").isVisible()), `JS なし・幅 ${width}: 使えないメニューのボタンが見えている`);
      const hidden = await page.$$eval("main section", (ss) => ss.filter((s) => s.offsetHeight === 0).map((s) => s.id));
      assert(hidden.length === 0, `JS なしで見えない節がある: ${hidden.join(",")}`);
      await context.close();
    }
  },

  async noErrors(browser, prepare) {
    for (const width of WIDTHS) {
      const { context, page, problems } = await open(browser, { width, prepare });
      await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
      await page.waitForLoadState("networkidle");
      await context.close();
      assert(problems.length === 0, `幅 ${width}: ${problems.join(" / ")}`);
    }
  },

  async imagesLoad(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    await page.evaluate(async () => {
      window.scrollTo(0, document.body.scrollHeight);
      await Promise.all([...document.images].map((i) => i.decode().catch(() => {})));
    });
    const broken = await page.$$eval("img", (imgs) => imgs.filter((i) => !(i.complete && i.naturalWidth > 0)).map((i) => i.getAttribute("src")));
    const count = await page.locator("img").count();
    await context.close();
    assert(count > 0, "img が 1 枚も無い");
    assert(broken.length === 0, `読めない img: ${broken.join(", ")}`);
  },

  async logoRisingSun(browser, prepare) {
    const { context, page } = await open(browser, { width: 1280, scale: 2, prepare });
    const logo = page.getByRole("banner").getByRole("link", { name: "芝山旅客鉄道", exact: true });
    const crestRed = await countColor(page, logo.locator(".logo-crest"), SHU);
    const nameRed = await countColor(page, logo.locator(".logo-name"), SHU);
    const footer = page.getByRole("contentinfo");
    const footCrest = await countColor(page, footer.locator(".logo-crest"), ASAHI);
    const footName = await countColor(page, footer.locator(".logo-name"), ASAHI);
    await context.close();
    assert(crestRed >= 20, `ヘッダーの紋章に朱の丸が見えない（朱の画素 ${crestRed}）`);
    assert(nameRed >= 8, `ヘッダーの社名「山」に朱の丸が見えない（朱の画素 ${nameRed}）`);
    assert(footCrest >= 20, `フッター（反転）の紋章に黄の丸が見えない（黄の画素 ${footCrest}）`);
    assert(footName >= 8, `フッター（反転）の社名に黄の丸が見えない（黄の画素 ${footName}）`);
  },

  async fictionNote(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    const text = await page.getByRole("contentinfo").innerText();
    await context.close();
    assert(text.replace(/\s+/g, "").includes(FICTION_NOTE.replace(/\s+/g, "")), "フッターに架空である旨の文が無い");
  },

  async skipLink(browser, prepare) {
    const { context, page } = await open(browser, { width: 375, prepare });
    await page.keyboard.press("Tab");
    const first = await page.evaluate(() => [document.activeElement?.textContent?.trim(), document.activeElement?.getAttribute("href")]);
    assert(first[0] === "本文へスキップ" && first[1] === "#main-content", `最初の Tab がスキップリンクではない: ${first}`);
    const skip = page.getByRole("link", { name: "本文へスキップ" });
    assert(await skip.isVisible(), "フォーカスしたスキップリンクが見えない");
    await page.keyboard.press("Enter");
    const focused = await page.evaluate(() => document.activeElement?.id);
    await context.close();
    assert(focused === "main-content", `スキップ後のフォーカスが main ではない: ${focused}`);
  },

  async securityHeaders(browser, prepare) {
    const { context, response } = await open(browser, { prepare });
    const h = response.headers();
    await context.close();
    assert(h["x-content-type-options"] === "nosniff", "X-Content-Type-Options が無い");
    assert(h["referrer-policy"] === "strict-origin-when-cross-origin", "Referrer-Policy が無い");
    assert(h["x-frame-options"] === "SAMEORIGIN", "X-Frame-Options が無い");
  },
};

// 対照: わざと壊したページで、その検査が FAIL になることを確かめる。
const controls = [
  {
    name: "対照: 「山」の朱の丸を CSS で消すと logoRisingSun が落ちる",
    check: "logoRisingSun",
    expect: /朱の丸が見えない/,
    prepare: (page) =>
      page.route("**/style.css", async (route) => {
        const res = await route.fetch();
        const body = (await res.text()) + "\n.logo-yama { background: none !important; }";
        await route.fulfill({ response: res, body });
      }),
  },
  {
    name: "対照: 紋章を 404 にすると imagesLoad が落ちる",
    check: "imagesLoad",
    expect: /読めない img: crest\.svg/,
    prepare: (page) => page.route("**/crest.svg", (route) => route.fulfill({ status: 404, body: "" })),
  },
];

const browser = await chromium.launch();
let failed = 0;
for (const [name, run] of Object.entries(checks)) {
  try {
    await run(browser, noop);
    console.log(`PASS ${name}`);
  } catch (e) {
    failed++;
    console.log(`FAIL ${name}: ${e.message.split("\n")[0]}`);
  }
}
for (const c of controls) {
  try {
    await checks[c.check](browser, c.prepare);
    failed++;
    console.log(`FAIL ${c.name}: 壊したのに通った（検査が効いていない）`);
  } catch (e) {
    const msg = e.message.split("\n")[0];
    if (c.expect.test(msg)) {
      console.log(`PASS ${c.name}（${msg}）`);
    } else {
      failed++;
      console.log(`FAIL ${c.name}: 狙いと違う理由で落ちた（${msg}）`);
    }
  }
}
await browser.close();
console.log(failed === 0 ? "ALL PASS" : `${failed} FAIL`);
process.exit(failed === 0 ? 0 : 1);
