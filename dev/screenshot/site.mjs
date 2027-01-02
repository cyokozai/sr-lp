// 芝山旅客鉄道 LP の機能の検査。1 件ずつ PASS／FAIL を出し、1 件でも FAIL なら終了コード 1。
// 各検査は (browser, prepare) を受け取る。prepare はページを開く前に壊す細工を入れる口で、
// 末尾の「対照」がこれを使い、わざと壊したときに検査が FAIL になることを確かめる。
import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://caddy";
const WIDTHS = [320, 375, 768, 1280];
const SHU = [200, 16, 46]; // 朱 #C8102E
const ASAHI = [242, 201, 76]; // 朝日の黄 #F2C94C
const FICTION_NOTE = "芝山旅客鉄道は架空の鉄道会社です。実在の団体・路線とは関係ありません。";
const OPERATION_TEXT = "現在、遠新線・博新線は、平常どおり運転しております。";
const PLACEHOLDER_ALT = "差し替え用の仮の絵";
const COPYRIGHT = "© 2026 SHIBAYAMA RAILWAY";
// 作り手側の言葉。実在の鉄道会社のサイトには出ない
const MAKER_WORDS = ["ブランドガイド", "見本", "色覚", "紋章は", "駅名標は", "細帯を重ね"];
const NAV_ITEMS = ["電車と駅のご案内", "沿線情報", "会社情報", "お問い合わせ"];
// リンク先が無いので href を持たせず「準備中」と書く項目
const PENDING_ITEMS = ["列車走行位置", "遅延証明書", "採用情報", "時刻表", "運賃", "路線図", "きっぷ", "ご利用案内", "個人情報保護方針", "ご利用にあたって", "サイトマップ"];
const STATIONS = ["芝山", "芝山口", "中遠", "遠野", "博多新", "芝山東"];
// 動画へのリンク。持ち主の指定で 3 つとも同じ URL。埋め込みはしない
const VIDEO_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ";
const VIDEO_TITLES = ["会社紹介動画", "事業紹介動画", "採用情報紹介動画"];
const VIDEO_NOTE = "YouTube・新しいタブで開きます";
const SLIDE_COUNT = 3;
const INTERVAL = 8000;

const noop = async () => {};

async function open(browser, { width = 1280, js = true, scale = 1, reducedMotion = "no-preference", clock = false, prepare = noop } = {}) {
  const context = await browser.newContext({
    viewport: { width, height: 900 },
    javaScriptEnabled: js,
    deviceScaleFactor: scale,
    reducedMotion,
  });
  context.setDefaultTimeout(5000);
  const page = await context.newPage();
  const problems = [];
  page.on("console", (m) => m.type() === "error" && problems.push(`console: ${m.text()}`));
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("response", (r) => r.status() >= 400 && problems.push(`${r.status()} ${r.url()}`));
  if (clock) await page.clock.install({ time: new Date("2026-12-28T09:00:00") });
  await prepare(page);
  const response = await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  if (clock) {
    // 読み込みの間は時間を流し、ここで止める。読み込みにかかった時間は 8 秒より短い
    const now = await page.evaluate(() => Date.now());
    await page.clock.pauseAt(now + 500); // 1ms 先だと pauseAt が届く前に時計が追い越すことがある
  }
  return { context, page, response, problems };
}

function assert(cond, message) {
  if (!cond) throw new Error(message);
}

// 要素を撮り、指定の色に近い画素の数と重心（要素の幅・高さに対する割合）を返す。
async function colorStats(page, locator, [r, g, b], tol = 40) {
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
      let n = 0, sx = 0, sy = 0;
      for (let i = 0; i < d.length; i += 4) {
        if (Math.abs(d[i] - r) < tol && Math.abs(d[i + 1] - g) < tol && Math.abs(d[i + 2] - b) < tol) {
          n++;
          const p = i / 4;
          sx += p % c.width;
          sy += Math.floor(p / c.width);
        }
      }
      return { n, x: n ? sx / n / c.width : NaN, y: n ? sy / n / c.height : NaN };
    },
    { png, r, g, b, tol },
  );
}

// カルーセルの部品
const carousel = (page) => page.locator('[aria-roledescription="carousel"]');
const slides = (page) => carousel(page).locator('[aria-roledescription="slide"]');
async function currentSlide(page) {
  const states = await slides(page).evaluateAll((ss) => ss.map((s) => s.getAttribute("aria-hidden") !== "true" && !s.inert));
  const shown = states.flatMap((on, i) => (on ? [i + 1] : []));
  assert(shown.length === 1, `見えているスライドが 1 枚ではない: ${shown.join(",") || "なし"}`);
  // 属性は JS が書くので、それだけでは送ったことにならない。表示域に実際に出ている 1 枚と合っているかを見る。
  // 送りのアニメーションは偽の時計の外で動くので、終わるのを待つ
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => {}))));
  const view = await carousel(page).locator("[data-carousel-viewport]").boundingBox();
  const n = await slides(page).count();
  const onScreen = [];
  for (let i = 0; i < n; i++) {
    const b = await slides(page).nth(i).boundingBox();
    const overlap = b ? Math.min(b.x + b.width, view.x + view.width) - Math.max(b.x, view.x) : 0;
    if (overlap > view.width / 2) onScreen.push(i + 1);
  }
  assert(onScreen.length === 1 && onScreen[0] === shown[0], `見えている位置のスライド（${onScreen.join(",") || "なし"}）が aria の示す ${shown[0]} 枚目と違う`);
  return shown[0];
}
const liveValue = (page) => carousel(page).locator("[aria-live]").first().getAttribute("aria-live");
// 押したあとはマウスとフォーカスをカルーセルの外へ出し、止める条件を外す
async function leaveCarousel(page) {
  await page.mouse.move(1, 1);
  await page.evaluate(() => document.activeElement?.blur());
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

  async operationBand(browser, prepare) {
    for (const width of [375, 1280]) {
      const { context, page } = await open(browser, { width, prepare });
      const band = page.getByRole("region", { name: "運行情報" });
      assert((await band.count()) === 1, `幅 ${width}: 「運行情報」の領域が無い`);
      const text = (await band.innerText()).replace(/\s+/g, "");
      assert(text.includes(OPERATION_TEXT.replace(/\s+/g, "")), `幅 ${width}: 運行情報の文が無い`);
      assert(await band.getByText(OPERATION_TEXT).isVisible(), `幅 ${width}: 運行情報の文が見えない`);
      // ヘッダーの社名の行のすぐ下にあり、主ナビより上にある
      const [logoBottom, bandTop, bandBottom, navTop] = await page.evaluate(() => {
        const logo = document.querySelector("header h1").getBoundingClientRect();
        const band = document.querySelector('[aria-labelledby="operation-heading"]').getBoundingClientRect();
        const nav = document.querySelector('nav[aria-label="グローバルナビゲーション"]').getBoundingClientRect();
        return [logo.bottom, band.top, band.bottom, nav.top];
      });
      await context.close();
      assert(bandTop >= logoBottom && bandTop - logoBottom < 40, `幅 ${width}: 運行情報の帯が社名の行の直後にない（社名の下端 ${logoBottom}、帯の上端 ${bandTop}）`);
      assert(navTop >= bandBottom - 1, `幅 ${width}: 主ナビが運行情報の帯より上にある`);
    }
  },

  async mainNav(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    const links = page.getByRole("navigation", { name: "グローバルナビゲーション" }).getByRole("link");
    const names = (await links.allInnerTexts()).map((t) => t.replace(/\s+/g, ""));
    for (const item of NAV_ITEMS) assert(names.includes(item), `主ナビに「${item}」が無い: ${names.join("・")}`);
    assert(names.length === NAV_ITEMS.length, `主ナビの項目が ${names.length} 個（4 個のはず）: ${names.join("・")}`);
    for (let i = 0; i < names.length; i++) {
      const href = await links.nth(i).getAttribute("href");
      assert(href?.startsWith("#") && (await page.locator(href).count()) === 1, `主ナビのリンク先 ${href} が無い`);
    }
    // 準備中だけが並ぶ近道ではなく、中身のある駅情報へ向ける
    const guideHref = await links.filter({ hasText: "電車と駅のご案内" }).getAttribute("href");
    assert(guideHref === "#stations", `「電車と駅のご案内」の行き先が駅情報ではない: ${guideHref}`);
    await context.close();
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

    for (const width of [768, 1280]) {
      const wide = await open(browser, { width, prepare });
      const wideToggle = wide.page.getByRole("button", { name: /メニューを(開く|閉じる)/ });
      const wideLink = wide.page.getByRole("navigation", { name: "グローバルナビゲーション" }).getByRole("link").first();
      assert(!(await wideToggle.isVisible()), `幅 ${width} でメニューのボタンが見えている`);
      assert(await wideLink.isVisible(), `幅 ${width} でナビのリンクが見えない`);
      await wide.context.close();
    }
  },

  async carouselStructure(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    assert((await carousel(page).count()) === 1, "aria-roledescription=carousel の要素が無い");
    assert((await page.getByRole("region", { name: "ピックアップ" }).and(carousel(page)).count()) === 1, "カルーセルの根元の role が region ではない（aria-roledescription を付けられない）");
    // 一覧の役割を持つ要素は、子に listitem を持つ（li に role=group を付けると一覧が空になる）
    const lists = carousel(page).getByRole("list");
    for (let i = 0; i < (await lists.count()); i++) {
      assert((await lists.nth(i).getByRole("listitem").count()) > 0, "カルーセルの中に listitem を持たない一覧がある");
    }
    const n = await slides(page).count();
    assert(n === SLIDE_COUNT, `スライドが ${n} 枚（${SLIDE_COUNT} 枚のはず）`);
    for (let i = 0; i < n; i++) {
      const s = slides(page).nth(i);
      assert((await s.getAttribute("role")) === "group", `${i + 1} 枚目の role が group ではない`);
      const label = (await s.getAttribute("aria-label")) ?? "";
      assert(label.startsWith(`${n} 枚中 ${i + 1} 枚目: `) && label.length > `${n} 枚中 ${i + 1} 枚目: `.length, `${i + 1} 枚目の aria-label が「${n} 枚中 ${i + 1} 枚目: …」ではない: ${label}`);
      const hidden = await s.evaluate((el) => [el.inert, el.getAttribute("aria-hidden")]);
      if (i === 0) assert(!hidden[0] && hidden[1] !== "true", "1 枚目が inert か aria-hidden になっている");
      else assert(hidden[0] && hidden[1] === "true", `${i + 1} 枚目が inert と aria-hidden="true" になっていない`);
    }
    await context.close();
  },

  async carouselPlaceholders(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    const n = await slides(page).count();
    for (let i = 0; i < n; i++) {
      const s = slides(page).nth(i);
      const img = s.locator("img");
      const info = await img.evaluate(async (el) => {
        await el.decode().catch(() => {});
        return { cls: el.classList.contains("is-placeholder"), rendering: getComputedStyle(el).imageRendering, w: el.naturalWidth, h: el.naturalHeight, src: el.getAttribute("src") };
      });
      assert(info.cls, `${i + 1} 枚目の絵に is-placeholder が無い`);
      assert(info.rendering === "pixelated", `${i + 1} 枚目の絵が pixelated ではない: ${info.rendering}`);
      assert(info.w === 192 && info.h === 108, `${i + 1} 枚目の絵が 192×108 ではない: ${info.w}×${info.h}（${info.src}）`);
      assert((await s.getByText("写真準備中").count()) === 1, `${i + 1} 枚目に「写真準備中」の札が無い`);
      // 仮の絵に、ガイドに無い沿線の性格を書かない
      const alt = await img.getAttribute("alt");
      assert(alt === PLACEHOLDER_ALT, `${i + 1} 枚目の絵の alt が「${PLACEHOLDER_ALT}」ではない: ${alt}`);
    }
    assert(await slides(page).first().getByText("写真準備中").isVisible(), "1 枚目の「写真準備中」の札が見えない");
    await context.close();
  },

  async carouselAutoplay(browser, prepare) {
    const { context, page } = await open(browser, { clock: true, prepare });
    assert((await currentSlide(page)) === 1, "最初に 1 枚目が出ていない");
    assert((await liveValue(page)) === "off", `自動送りの間の aria-live が off ではない: ${await liveValue(page)}`);
    // 最初の 8 秒に送られた回数を 1 秒ずつ数える。open() は読み込みの間も時間を流すので、
    // 送られる時刻ではなく回数で見る（間隔が短ければ 2 回以上になる）
    let moves = 0;
    for (let t = 0, last = 1; t < INTERVAL; t += 1000) {
      await page.clock.runFor(1000);
      const now = await currentSlide(page);
      if (now !== last) moves++;
      last = now;
    }
    assert(moves <= 1, `最初の 8 秒の間に ${moves} 回送られた（送りの間隔が短い）`);
    assert((await currentSlide(page)) === 2, "8 秒たっても 2 枚目に送られない");
    // 手で送ると 8 秒を数え直し、aria-live は polite になる
    await page.clock.runFor(INTERVAL - 2000);
    // 読み上げは aria-live の値が先に polite になっていないと届かない。属性の書き換えの順を記録する
    await carousel(page).evaluate((root) => {
      window.__mutations = [];
      new MutationObserver((ms) => ms.forEach((m) => window.__mutations.push(m.attributeName))).observe(root, { attributes: true, subtree: true, attributeFilter: ["aria-live", "aria-hidden", "inert"] });
    });
    // フォーカスやマウスの乗りで先に polite になるのを避けるため、フォーカスを伴わない click() で送る
    // （音声操作などの支援技術はフォーカスを動かさずに押すことがある）
    await carousel(page).getByRole("button", { name: "次のスライド" }).evaluate((btn) => btn.click());
    const order = await page.evaluate(() => window.__mutations);
    const liveAt = order.indexOf("aria-live");
    const slideAt = order.findIndex((a) => a !== "aria-live");
    assert(liveAt !== -1 && liveAt < slideAt, `手で送ったとき aria-live がスライドより後に書き換わる: ${order.join(",")}`);
    await leaveCarousel(page);
    assert((await currentSlide(page)) === 3, "次へで 3 枚目に送られない");
    assert((await liveValue(page)) === "polite", `手で送ったあとの aria-live が polite ではない: ${await liveValue(page)}`);
    await page.clock.runFor(INTERVAL - 100);
    assert((await currentSlide(page)) === 3, "手で送ったあと 8 秒より前に送られた（数え直していない）");
    await page.clock.runFor(100);
    assert((await currentSlide(page)) === 1, "最後の次に 1 枚目へ戻らない");
    assert((await liveValue(page)) === "off", "自動で送ったあとの aria-live が off に戻らない");
    await context.close();
  },

  async carouselControls(browser, prepare) {
    const { context, page } = await open(browser, { width: 375, clock: true, prepare });
    const c = carousel(page);
    await c.getByRole("button", { name: "前のスライド" }).click();
    assert((await currentSlide(page)) === 3, "1 枚目で前へを押しても 3 枚目にならない");
    await c.getByRole("button", { name: "次のスライド" }).click();
    assert((await currentSlide(page)) === 1, "3 枚目で次へを押しても 1 枚目にならない");
    await c.getByRole("button", { name: "2 枚目のスライドを表示" }).click();
    assert((await currentSlide(page)) === 2, "印の 2 を押しても 2 枚目にならない");
    const dot = c.getByRole("button", { name: "2 枚目のスライドを表示" });
    assert((await dot.getAttribute("aria-current")) === "true", "今の印に aria-current が無い");
    await page.keyboard.press("ArrowRight");
    assert((await currentSlide(page)) === 3, "右キーで送られない");
    await page.keyboard.press("ArrowLeft");
    assert((await currentSlide(page)) === 2, "左キーで戻らない");
    // スワイプ: 横に 40px 以上かつ縦より大きいときだけ送る
    const box = await c.locator("[data-carousel-viewport]").boundingBox(); // 1 枚目の絵は送ったあと表示域の外にある
    const y = box.y + box.height / 2;
    const drag = async (dx, dy) => {
      await page.mouse.move(box.x + box.width / 2, y);
      await page.mouse.down();
      await page.mouse.move(box.x + box.width / 2 + dx, y + dy, { steps: 4 });
      await page.mouse.up();
    };
    await drag(-80, 0);
    assert((await currentSlide(page)) === 3, "左へスワイプしても次へ送られない");
    await drag(80, 0);
    assert((await currentSlide(page)) === 2, "右へスワイプしても前へ戻らない");
    await drag(-30, 0);
    assert((await currentSlide(page)) === 2, "30px のスワイプで送られた");
    await drag(-50, 70);
    assert((await currentSlide(page)) === 2, "縦に大きい動きで送られた");
    await context.close();
  },

  async carouselPause(browser, prepare) {
    const { context, page } = await open(browser, { clock: true, prepare });
    const c = carousel(page);
    await c.getByRole("button", { name: "自動再生を止める" }).click();
    await leaveCarousel(page);
    assert((await c.getByRole("button", { name: "自動再生を始める" }).count()) === 1, "止めてもボタンの名前が「自動再生を始める」にならない");
    assert((await liveValue(page)) === "polite", "止めている間の aria-live が polite ではない");
    await page.clock.runFor(INTERVAL * 2);
    assert((await currentSlide(page)) === 1, "一時停止しても送られた");
    await c.getByRole("button", { name: "自動再生を始める" }).click();
    await leaveCarousel(page);
    await page.clock.runFor(INTERVAL);
    assert((await currentSlide(page)) === 2, "再生に戻しても送られない");
    await context.close();
  },

  async carouselReducedMotion(browser, prepare) {
    const { context, page } = await open(browser, { reducedMotion: "reduce", clock: true, prepare });
    await page.clock.runFor(INTERVAL * 2);
    assert((await currentSlide(page)) === 1, "動きを減らす設定でも自動で送られた");
    assert((await carousel(page).getByRole("button", { name: "自動再生を始める" }).count()) === 1, "動きを減らす設定で、ボタンが止まっている状態を示していない");
    assert((await liveValue(page)) === "polite", "動きを減らす設定で aria-live が polite ではない");
    await context.close();
  },

  async carouselStopsWhenAttending(browser, prepare) {
    const { context, page } = await open(browser, { clock: true, prepare });
    const c = carousel(page);
    // マウスを乗せている間は止まり、離すと 8 秒後に送る
    await c.locator("img").first().hover();
    await page.clock.runFor(INTERVAL * 2);
    assert((await currentSlide(page)) === 1, "マウスを乗せている間に送られた");
    await page.mouse.move(1, 1);
    await page.clock.runFor(INTERVAL);
    assert((await currentSlide(page)) === 2, "マウスを離しても送られない");
    // フォーカスがある間は止まる
    await c.getByRole("button", { name: "次のスライド" }).focus();
    await page.clock.runFor(INTERVAL * 2);
    assert((await currentSlide(page)) === 2, "フォーカスがある間に送られた");
    await leaveCarousel(page);
    await page.clock.runFor(INTERVAL);
    assert((await currentSlide(page)) === 3, "フォーカスを外しても送られない");
    // タブが隠れている間は止まる
    await page.evaluate(() => {
      Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "hidden" });
      Object.defineProperty(document, "hidden", { configurable: true, get: () => true });
      document.dispatchEvent(new Event("visibilitychange"));
    });
    await page.clock.runFor(INTERVAL * 2);
    assert((await currentSlide(page)) === 3, "タブが隠れている間に送られた");
    await context.close();
  },

  async carouselWithoutJs(browser, prepare) {
    const { context, page } = await open(browser, { js: false, prepare });
    const visible = await slides(page).evaluateAll((ss) => ss.map((s) => s.getBoundingClientRect().height > 0 && getComputedStyle(s).visibility !== "hidden"));
    assert(visible[0], "JS なしで 1 枚目が見えない");
    assert(visible.slice(1).every((v) => !v), "JS なしで 2 枚目以降が見えている");
    const controls = await carousel(page).getByRole("button").evaluateAll((bs) => bs.filter((b) => b.getBoundingClientRect().height > 0).length);
    assert(controls === 0, `JS なしで使えないボタンが ${controls} 個見えている`);
    await context.close();
  },

  async pendingHasNoHref(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    for (const name of PENDING_ITEMS) {
      const found = await page.evaluate((name) => {
        const els = [...document.querySelectorAll("body *")].filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim() === name));
        return els.map((el) => ({ link: !!el.closest("a[href]"), pending: (el.parentElement?.textContent ?? "").includes("準備中") }));
      }, name);
      assert(found.length > 0, `「${name}」が無い`);
      assert(found.every((f) => !f.link), `「${name}」がリンクになっている（href がある）`);
      assert(found.every((f) => f.pending), `「${name}」に「準備中」と書いていない`);
    }
    // 準備中の近道・チップは押せるように見せない（影や上の色線を付けない）
    const pressable = await page.evaluate((names) => {
      const out = [];
      for (const el of document.querySelectorAll("body *")) {
        const name = [...el.childNodes].find((n) => n.nodeType === 3 && names.includes(n.textContent.trim()))?.textContent.trim();
        const box = name && el.closest(".chip, li");
        if (!box) continue;
        const s = getComputedStyle(box);
        if (s.boxShadow !== "none" || s.borderTopWidth !== s.borderBottomWidth || s.borderTopColor !== s.borderBottomColor || s.cursor === "pointer") out.push(name);
      }
      return out;
    }, PENDING_ITEMS);
    assert(pressable.length === 0, `準備中なのに押せるように見える: ${pressable.join("・")}`);
    // リンクはページ内の #id とトップへの ./ と動画の URL だけ。行き先の無い外のリンクを作らない
    const hrefs = await page.$$eval("a[href]", (as) => as.map((a) => a.getAttribute("href")));
    const bad = hrefs.filter((h) => !(h === "./" || h === VIDEO_URL || (h.startsWith("#") && h.length > 1)));
    assert(bad.length === 0, `行き先の無いリンクがある: ${bad.join(", ")}`);
    await context.close();
  },

  async noHorizontalScroll(browser, prepare) {
    for (const width of WIDTHS) {
      const { context, page } = await open(browser, { width, prepare });
      const [sw, iw] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
      // overflow: hidden の親の中で、子の右端が親の右端を越えていない（見えないスライドは除く）
      const clipped = await page.evaluate(() => {
        const out = [];
        for (const parent of document.querySelectorAll("body *")) {
          const s = getComputedStyle(parent);
          if (!/hidden|clip/.test(s.overflowX)) continue;
          const pr = parent.getBoundingClientRect();
          if (pr.width < 2 || pr.height < 2) continue;
          for (const child of parent.querySelectorAll("*")) {
            if (child.closest("[inert]")) continue;
            const r = child.getBoundingClientRect();
            if (r.width === 0 || r.height === 0) continue;
            if (r.right > pr.right + 1) out.push(`${child.tagName.toLowerCase()}.${child.className} が ${parent.tagName.toLowerCase()}.${parent.className} を ${Math.round(r.right - pr.right)}px はみ出し`);
          }
        }
        return out;
      });
      await context.close();
      assert(sw <= iw, `幅 ${width}: scrollWidth ${sw} > innerWidth ${iw}`);
      assert(clipped.length === 0, `幅 ${width}: ${clipped.slice(0, 3).join(" / ")}`);
    }
  },

  async minFontSize(browser, prepare) {
    for (const width of WIDTHS) {
      const { context, page } = await open(browser, { width, prepare });
      const small = await page.evaluate(() => {
        const out = [];
        for (const el of document.querySelectorAll("body *")) {
          if (el.closest("[inert]") || el.closest(".skip-link")) continue;
          const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
          if (!hasText) continue;
          const r = el.getBoundingClientRect();
          if (r.width === 0 || r.height === 0) continue;
          let px = parseFloat(getComputedStyle(el).fontSize);
          const svg = el.closest("svg");
          if (svg) {
            const vb = svg.viewBox.baseVal;
            if (vb && vb.width) px *= svg.getBoundingClientRect().width / vb.width;
          }
          if (px < 11.95) out.push(`「${el.textContent.trim().slice(0, 12)}」${px.toFixed(1)}px`);
        }
        return out;
      });
      await context.close();
      assert(small.length === 0, `幅 ${width}: 12px 未満の文字 ${small.slice(0, 4).join(" / ")}`);
    }
  },

  async worksWithoutJs(browser, prepare) {
    for (const width of [375, 1280]) {
      const { context, page } = await open(browser, { width, js: false, prepare });
      const navLinks = page.getByRole("navigation", { name: "グローバルナビゲーション" }).getByRole("link");
      const n = await navLinks.count();
      assert(n === NAV_ITEMS.length, `JS なし・幅 ${width}: ナビのリンクが ${n} 本`);
      for (let i = 0; i < n; i++) assert(await navLinks.nth(i).isVisible(), `JS なし・幅 ${width}: ナビのリンク ${i + 1} 本目が見えない`);
      assert(!(await page.getByRole("button", { name: /メニューを/ }).isVisible()), `JS なし・幅 ${width}: 使えないメニューのボタンが見えている`);
      // 文字を持つ要素がすべて見えている（JS なしで隠すと決めた 2 枚目以降のスライド、画面外のスキップリンク、
      // JS が無いと使えないので hidden のままにした部品（制約 4 節）は除く）
      const hidden = await page.evaluate(() => {
        const slides = [...document.querySelectorAll('[aria-roledescription="slide"]')].slice(1);
        return [...document.querySelectorAll("body *")]
          .filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()))
          .filter((el) => !el.closest(".skip-link") && !el.closest("[hidden]") && !slides.some((s) => s.contains(el)) && !el.closest("svg title"))
          .filter((el) => {
            const r = el.getBoundingClientRect();
            return r.width === 0 || r.height === 0 || getComputedStyle(el).visibility === "hidden";
          })
          .map((el) => el.textContent.trim().slice(0, 16));
      });
      await context.close();
      assert(hidden.length === 0, `JS なし・幅 ${width}: 見えない文字がある: ${hidden.slice(0, 4).join(" / ")}`);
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
    const crestRed = await colorStats(page, logo.locator(".logo-crest"), SHU);
    const nameRed = await colorStats(page, logo.locator(".logo-name"), SHU);
    const footer = page.getByRole("contentinfo");
    const footCrest = await colorStats(page, footer.locator(".logo-crest"), ASAHI);
    const footName = await colorStats(page, footer.locator(".logo-name"), ASAHI);
    await context.close();
    assert(crestRed.n >= 20, `ヘッダーの紋章に朱の丸が見えない（朱の画素 ${crestRed.n}）`);
    assert(nameRed.n >= 8, `ヘッダーの社名「山」に朱の丸が見えない（朱の画素 ${nameRed.n}）`);
    assert(footCrest.n >= 20, `フッター（反転）の紋章に黄の丸が見えない（黄の画素 ${footCrest.n}）`);
    assert(footName.n >= 8, `フッター（反転）の社名に黄の丸が見えない（黄の画素 ${footName.n}）`);
  },

  async yamaDotPosition(browser, prepare) {
    for (const width of [375, 1280]) {
      const { context, page } = await open(browser, { width, scale: 2, prepare });
      const yama = page.getByRole("banner").locator(".logo-yama");
      const s = await colorStats(page, yama, SHU);
      await context.close();
      assert(s.n >= 8, `幅 ${width}: 「山」に朱の丸が見えない（朱の画素 ${s.n}）`);
      assert(s.x > 0.6 && s.y < 0.5, `幅 ${width}: 朱の丸が「山」の右上にない（重心 x ${s.x.toFixed(2)}、y ${s.y.toFixed(2)}）`);
    }
  },

  async yamaDotPrints(browser, prepare) {
    // 丸は背景で描くので、印刷の既定（背景を省く）では消える。両方のロゴで exact にする
    const { context, page } = await open(browser, { prepare });
    await page.emulateMedia({ media: "print" });
    const values = await page.$$eval(".logo-yama", (els) => els.map((el) => {
      const s = getComputedStyle(el);
      return s.printColorAdjust || s.webkitPrintColorAdjust;
    }));
    await context.close();
    assert(values.length === 2 && values.every((v) => v === "exact"), `「山」の丸が印刷で消える（print-color-adjust: ${values.join(",")}）`);
  },

  async shuOnlyInLogo(browser, prepare) {
    // 朱は紋章と「山」の丸だけ。画面全体を撮り、朱の画素がロゴの絵と「山」の箱の外に無いことを見る
    for (const width of [375, 1280]) {
      const { context, page } = await open(browser, { width, prepare });
      const allowed = await page.$$eval(".logo-crest, .logo-yama", (els) => els.map((el) => {
        const r = el.getBoundingClientRect();
        return { x0: r.left + scrollX - 2, y0: r.top + scrollY - 2, x1: r.right + scrollX + 2, y1: r.bottom + scrollY + 2 };
      }));
      const png = (await page.screenshot({ fullPage: true })).toString("base64");
      const [r, g, b] = SHU;
      const stray = await page.evaluate(async ({ png, allowed, r, g, b }) => {
        const img = new Image();
        img.src = `data:image/png;base64,${png}`;
        await img.decode();
        const c = document.createElement("canvas");
        c.width = img.naturalWidth;
        c.height = img.naturalHeight;
        const ctx = c.getContext("2d");
        ctx.drawImage(img, 0, 0);
        const d = ctx.getImageData(0, 0, c.width, c.height).data;
        const out = [];
        for (let i = 0; i < d.length; i += 4) {
          if (Math.abs(d[i] - r) < 40 && Math.abs(d[i + 1] - g) < 40 && Math.abs(d[i + 2] - b) < 40) {
            const x = (i / 4) % c.width, y = Math.floor(i / 4 / c.width);
            if (!allowed.some((a) => x >= a.x0 && x <= a.x1 && y >= a.y0 && y <= a.y1)) out.push([x, y]);
          }
        }
        return { n: out.length, first: out[0] };
      }, { png, allowed, r, g, b });
      await context.close();
      assert(stray.n === 0, `幅 ${width}: ロゴの外に朱の画素が ${stray.n} 個ある（最初は x ${stray.first?.[0]}、y ${stray.first?.[1]}）`);
    }
  },

  async stationFacts(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    const section = page.getByRole("region", { name: /駅情報/ });
    const text = await section.innerText();
    // 「芝山」は「芝山口」「芝山東」に含まれるので、駅名の要素を取り出して完全一致で数える
    const names = (await section.locator(".station__kanji").allInnerTexts()).map((t) => t.trim());
    for (const st of STATIONS) assert(names.filter((n) => n === st).length === 1, `駅情報の駅名に「${st}」がちょうど 1 つない: ${names.join("・")}`);
    assert(names.length === STATIONS.length, `駅名が ${names.length} 個（${STATIONS.length} 個のはず）: ${names.join("・")}`);
    assert(/仮/.test(text), "駅情報に「仮」である旨が無い");
    // 駅ナンバーは芝山の EN01・HS05 だけ。ページの中でほかの番号を出さない
    const all = await page.evaluate(() => {
      const parts = [document.body.innerText];
      for (const el of document.querySelectorAll("[aria-label], title")) parts.push(el.getAttribute("aria-label") ?? el.textContent);
      return parts.join(" ");
    });
    const numbers = [...new Set(all.match(/\b(EN|HS)\s?\d{2}\b/g)?.map((m) => m.replace(/\s/g, "")) ?? [])];
    assert(numbers.every((n) => n === "EN01" || n === "HS05"), `ガイドに無い駅ナンバーがある: ${numbers.join(",")}`);
    const badges = await section.getByRole("img", { name: /駅ナンバー/ }).allTextContents();
    // インラインの SVG に色を直書きしない（制約 5 節）。色は :root の変数から CSS で塗る
    const literal = await page.$$eval("svg [fill], svg [stroke]", (els) => els.filter((el) => /#|rgb/i.test(`${el.getAttribute("fill") ?? ""}${el.getAttribute("stroke") ?? ""}`)).length);
    assert(literal === 0, `インラインの SVG に色の直書きが ${literal} 個ある`);
    const fills = await section.getByRole("img", { name: /駅ナンバー/ }).evaluateAll((svgs) => svgs.map((svg) => [...svg.querySelectorAll("rect, path, text")].map((el) => {
      const s = getComputedStyle(el);
      return `${s.fill}/${s.stroke}`;
    })));
    const AI = "rgb(44, 90, 160)", KAKI = "rgb(217, 108, 30)", W = "rgb(255, 255, 255)";
    // 地の色・上半分の白・縁・記号の文字・番号の文字（白）の順
    const expectFor = (c) => [`${c}/none`, `${W}/none`, `none/${c}`, `${c}/none`, `${W}/none`];
    for (const [i, c] of [AI, KAKI].entries()) {
      const got = fills[i]?.filter((p) => p !== "rgb(0, 0, 0)/none"); // clipPath の形は塗らない
      assert(JSON.stringify(got) === JSON.stringify(expectFor(c)), `駅ナンバーの絵 ${i + 1} 個目の色が変わった: ${got?.join(" ")}`);
    }
    await context.close();
    assert(badges.length === 2, `駅ナンバーの絵が ${badges.length} 個（芝山の EN01・HS05 の 2 個のはず）`);
  },

  async noFaresOrGuideExplainers(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    const text = await page.locator("body").innerText();
    const attrs = await page.$$eval("[alt], [aria-label], title", (els) => els.map((el) => el.getAttribute("alt") ?? el.getAttribute("aria-label") ?? el.textContent).join(" "));
    await context.close();
    assert(!/\d[\d,]*\s?円/.test(text), "運賃・値段の数字がある");
    assert(!/\b\d{1,2}:\d{2}\b/.test(text), "時刻の数字がある");
    for (const w of MAKER_WORDS) assert(!`${text} ${attrs}`.includes(w), `作り手側の言葉が残っている: 「${w}」`);
  },

  async fictionNote(browser, prepare) {
    const { context, page } = await open(browser, { prepare });
    const text = await page.getByRole("contentinfo").innerText();
    await context.close();
    assert(text.replace(/\s+/g, "").includes(FICTION_NOTE.replace(/\s+/g, "")), "フッターに架空である旨の文が無い");
    assert(text.includes(COPYRIGHT), `フッターに「${COPYRIGHT}」が無い`);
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

  async videoLinks(browser, prepare) {
    for (const width of [320, 1280]) {
      const { context, page } = await open(browser, { width, prepare });
      const section = page.locator("section", { has: page.getByRole("heading", { name: /動画で見る/ }) });
      assert((await section.count()) === 1, `幅 ${width}: 動画の節が無い`);
      // 節の名前は見出しから取る。置き場所は車両紹介とフッターの間
      const { labelled, order } = await section.evaluate((sec) => {
        const id = sec.getAttribute("aria-labelledby");
        const h = id && document.getElementById(id);
        const cars = document.getElementById("cars");
        const footer = document.querySelector("footer");
        return {
          labelled: !!h && sec.contains(h) && /^H[2-6]$/.test(h.tagName),
          order: !!cars && !!footer && !!(cars.compareDocumentPosition(sec) & Node.DOCUMENT_POSITION_FOLLOWING) && !!(sec.compareDocumentPosition(footer) & Node.DOCUMENT_POSITION_FOLLOWING),
        };
      });
      assert(labelled, `幅 ${width}: 動画の節の aria-labelledby が節の中の見出しを指していない`);
      assert(order, `幅 ${width}: 動画の節が車両紹介とフッターの間にない`);
      // 3 つのリンクの名前と行き先が指定どおり。名前に外部サイトと新しいタブで開くことを含める
      for (const title of VIDEO_TITLES) {
        const link = section.getByRole("link", { name: new RegExp(`^${title}\\s*${VIDEO_NOTE}$`) });
        assert((await link.count()) === 1, `幅 ${width}: 「${title}」のリンクが 1 つない（名前は「${title} ${VIDEO_NOTE}」）`);
        const href = await link.getAttribute("href");
        assert(href === VIDEO_URL, `幅 ${width}: 「${title}」の href が違う: ${href}`);
        const box = await link.boundingBox();
        assert(box && box.width >= 44 && box.height >= 44, `幅 ${width}: 「${title}」の押せる大きさが 44px 未満: ${box && `${Math.round(box.width)}×${Math.round(box.height)}`}`);
      }
      const external = await page.$$eval("a[href^='http']", (as) => as.length);
      assert(external === VIDEO_TITLES.length, `幅 ${width}: 外へのリンクが ${external} 本（${VIDEO_TITLES.length} 本のはず）`);
      // 埋め込みはしない。外の絵（サムネイル）も読み込まない
      const embeds = await page.$$eval("iframe, embed, object, video", (els) => els.map((el) => el.tagName.toLowerCase()));
      assert(embeds.length === 0, `幅 ${width}: 埋め込みがある: ${embeds.join(",")}`);
      const remoteImgs = await page.$$eval("img", (imgs) => imgs.filter((i) => /^https?:/.test(i.getAttribute("src") ?? "")).length);
      assert(remoteImgs === 0, `幅 ${width}: 外の画像を読み込んでいる: ${remoteImgs} 枚`);
      // 新しいタブで開くリンクはすべて rel に noopener と noreferrer
      const unsafe = await page.$$eval("a[target='_blank']", (as) => as.filter((a) => !(a.relList.contains("noopener") && a.relList.contains("noreferrer"))).map((a) => a.textContent.trim().slice(0, 12)));
      assert(unsafe.length === 0, `幅 ${width}: rel に noopener と noreferrer が無い新しいタブのリンク: ${unsafe.join("・")}`);
      const blank = await section.locator("a[target='_blank']").count();
      assert(blank === VIDEO_TITLES.length, `幅 ${width}: 新しいタブで開く動画のリンクが ${blank} 本`);
      // キーボードで動画のリンクへ来たとき、フォーカスの見た目がある
      let focusedStyle = null;
      for (let i = 0; i < 120 && !focusedStyle; i++) {
        await page.keyboard.press("Tab");
        focusedStyle = await page.evaluate((url) => {
          const a = document.activeElement;
          if (!(a instanceof HTMLAnchorElement) || a.getAttribute("href") !== url) return null;
          const s = getComputedStyle(a);
          return { outline: s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2, shadow: s.boxShadow !== "none" };
        }, VIDEO_URL);
      }
      await context.close();
      assert(focusedStyle, `幅 ${width}: Tab で動画のリンクへ届かない`);
      assert(focusedStyle.outline, `幅 ${width}: 動画のリンクにフォーカスの見た目が無い`);
    }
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

// 応答の本文を書き換える細工
const rewrite = (glob, edit) => (page) =>
  page.route(glob, async (route) => {
    const res = await route.fetch();
    await route.fulfill({ response: res, body: edit(await res.text()) });
  });
const addCss = (css) => rewrite("**/style.css", (body) => `${body}\n${css}`);

// 対照: わざと壊したページで、その検査が狙った理由で FAIL になることを確かめる。
const controls = [
  {
    name: "対照: 「山」の朱の丸を CSS で消すと logoRisingSun が落ちる",
    check: "logoRisingSun",
    expect: /社名「山」に朱の丸が見えない/,
    prepare: addCss(".logo-yama { background: none !important; }"),
  },
  {
    name: "対照: 朱の丸を「山」の左へずらすと yamaDotPosition が落ちる",
    check: "yamaDotPosition",
    expect: /右上にない/,
    prepare: addCss(".logo-yama { background-position: -0.55em 0 !important; }"),
  },
  {
    name: "対照: 紋章を 404 にすると imagesLoad が落ちる",
    check: "imagesLoad",
    expect: /読めない img: crest\.svg/,
    prepare: (page) => page.route("**/crest.svg", (route) => route.fulfill({ status: 404, body: "" })),
  },
  {
    name: "対照: 「時刻表」をリンクにすると pendingHasNoHref が落ちる",
    check: "pendingHasNoHref",
    expect: /「時刻表」がリンクになっている/,
    prepare: rewrite(`${BASE_URL}/`, (body) => body.replace(/(<span class="shortcut__label">)時刻表(<\/span>)/, '<a href="#news">$1時刻表$2</a>')),
  },
  {
    name: "対照: スライドの絵を枠より広げると noHorizontalScroll が落ちる",
    check: "noHorizontalScroll",
    expect: /はみ出し/,
    prepare: addCss('[aria-roledescription="slide"] img { width: 200%; max-width: none; }'),
  },
  {
    name: "対照: お知らせの日付を 10px にすると minFontSize が落ちる",
    check: "minFontSize",
    expect: /12px 未満/,
    prepare: addCss(".news-list time { font-size: 10px !important; }"),
  },
  {
    name: "対照: 送りの間隔を 3 秒にすると carouselAutoplay が落ちる",
    check: "carouselAutoplay",
    expect: /送りの間隔が短い/,
    prepare: rewrite("**/main.js", (body) => body.replace("const INTERVAL = 8000;", "const INTERVAL = 3000;")),
  },
  {
    name: "対照: 動きを減らす設定を見なくすると carouselReducedMotion が落ちる",
    check: "carouselReducedMotion",
    expect: /自動で送られた/,
    prepare: rewrite("**/main.js", (body) => body.replace("(prefers-reduced-motion: reduce)", "(prefers-reduced-motion: no-such-value)")),
  },
  {
    name: "対照: 運行情報の帯をフッターの前へ動かすと operationBand が落ちる",
    check: "operationBand",
    expect: /直後にない/,
    prepare: addCss('[aria-labelledby="operation-heading"] { position: absolute; top: 3000px; }'),
  },
  {
    name: "対照: 「芝山」の駅を消すと stationFacts が落ちる（「芝山口」に含まれても数えない）",
    check: "stationFacts",
    expect: /「芝山」がちょうど 1 つない/,
    prepare: rewrite(`${BASE_URL}/`, (body) => body.replace('<span class="station__kanji">芝山</span>', '<span class="station__kanji">芝山台</span>')),
  },
  {
    name: "対照: お知らせの分類を朱にすると shuOnlyInLogo が落ちる",
    check: "shuOnlyInLogo",
    expect: /ロゴの外に朱の画素/,
    prepare: addCss(".news-item__cat { background: #c8102e !important; }"),
  },
  {
    name: "対照: スライドを動かさず属性だけ送ると carouselAutoplay が落ちる",
    check: "carouselAutoplay",
    expect: /見えている位置のスライド/,
    prepare: rewrite("**/main.js", (body) => body.replace("track.style.transform = `translateX(${-100 * state.index}%)`;", "")),
  },
  {
    name: "対照: カルーセルの中身を一覧の役割に戻すと carouselStructure が落ちる",
    check: "carouselStructure",
    expect: /listitem を持たない一覧/,
    prepare: rewrite(`${BASE_URL}/`, (body) => body.replace("data-carousel-track", 'data-carousel-track role="list"')),
  },
  {
    name: "対照: 近道に影を付けると pendingHasNoHref が落ちる",
    check: "pendingHasNoHref",
    expect: /押せるように見える: .*時刻表/,
    prepare: addCss(".shortcut { box-shadow: 0 1px 3px #000 !important; }"),
  },
  {
    name: "対照: 「山」の丸の印刷を既定に戻すと yamaDotPrints が落ちる",
    check: "yamaDotPrints",
    expect: /印刷で消える/,
    prepare: addCss(".logo-yama { print-color-adjust: economy !important; -webkit-print-color-adjust: economy !important; }"),
  },
  {
    name: "対照: 動画の 1 本目の href を短縮 URL にすると videoLinks が落ちる",
    check: "videoLinks",
    expect: /「会社紹介動画」の href が違う/,
    prepare: rewrite(`${BASE_URL}/`, (body) => body.replace(`href="${VIDEO_URL}"`, 'href="https://youtu.be/dQw4w9WgXcQ"')),
  },
  {
    name: "対照: 動画を iframe で埋め込むと videoLinks が落ちる",
    check: "videoLinks",
    expect: /埋め込みがある: iframe/,
    prepare: rewrite(`${BASE_URL}/`, (body) => body.replace("</main>", '<iframe title="x" src="about:blank"></iframe></main>')),
  },
  {
    name: "対照: 動画のリンクの rel から noreferrer を消すと videoLinks が落ちる",
    check: "videoLinks",
    expect: /noopener と noreferrer が無い/,
    prepare: rewrite(`${BASE_URL}/`, (body) => body.replace('rel="noopener noreferrer"', 'rel="noopener"')),
  },
  {
    name: "対照: 動画のリンクを高さ 20px にすると videoLinks が落ちる",
    check: "videoLinks",
    expect: /44px 未満/,
    prepare: addCss("#videos a { height: 20px !important; min-height: 0 !important; overflow: hidden; }"),
  },
  {
    name: "対照: 動画の節の aria-labelledby を消すと videoLinks が落ちる",
    check: "videoLinks",
    expect: /aria-labelledby が節の中の見出しを指していない/,
    prepare: rewrite(`${BASE_URL}/`, (body) => body.replace('aria-labelledby="videos-heading"', "")),
  },
  {
    name: "対照: 動画の節をバナーの前へ動かすと videoLinks が落ちる",
    check: "videoLinks",
    expect: /車両紹介とフッターの間にない/,
    prepare: rewrite(`${BASE_URL}/`, (body) => {
      const m = body.match(/<section[^>]*id="videos"[\s\S]*?<\/section>/);
      return m ? body.replace(m[0], "").replace('<main id="main-content"', `${m[0]}<main id="main-content"`) : body;
    }),
  },
  {
    name: "対照: 動画のリンクのフォーカスの枠を消すと videoLinks が落ちる",
    check: "videoLinks",
    expect: /フォーカスの見た目が無い/,
    prepare: addCss("#videos a:focus-visible { outline: none !important; }"),
  },
  {
    name: "対照: 動画の節の見出しを h1 にすると headings が落ちる",
    check: "headings",
    expect: /h1 の数が 1 ではない/,
    prepare: rewrite(`${BASE_URL}/`, (body) => body.replace(/<h2([^>]*id="videos-heading"[^>]*)>([\s\S]*?)<\/h2>/, "<h1$1>$2</h1>")),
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
