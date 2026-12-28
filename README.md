# sr-lp

芝山旅客鉄道（SHIBAYAMA RAILWAY）の公式サイトのトップページです。芝山旅客鉄道は架空の鉄道会社で、実在の団体・路線とは関係ありません。

素の HTML・CSS・JavaScript で書いており、ビルドの工程はありません。`public/` の中身をそのまま配信します。

## ページの構成

小さな私鉄の公式サイトの型にそろえています。上から次の順です。

1. ヘッダー: ロゴ（紋章＋明朝の社名＋「山」の朱の丸）と採用情報
2. 運行情報の帯: 運行の状況の文と「列車走行位置」「遅延証明書」。文は表示の見本です
3. 主ナビ: 電車と駅のご案内・沿線情報・会社情報・お問い合わせ。幅 768 未満では MENU のボタンで開閉します
4. バナー: 3 枚のカルーセル。写真が無いので「写真準備中」の差し替え用の絵を出しています
5. 近道: 時刻表・運賃・路線図・きっぷ・ご利用案内
6. お知らせ: 日付・分類・題の一覧
7. 駅情報: 6 駅。路線ごとの並びが決まっていないので、読みの五十音順です
8. 沿線情報・車両紹介
9. フッター: 会社情報・お問い合わせ・個人情報保護方針・ご利用にあたって・サイトマップと、架空である旨の文

行き先のページが無いもの（近道の 5 項目、列車走行位置、遅延証明書、採用情報、フッターの 3 項目など）は、リンクにせず「準備中」と書いています。運賃・時刻・きっぷの値段は出していません。

## ディレクトリ

```
public/            配信するもの（index.html・style.css・main.js・SVG）
public/slides/     バナーの差し替え用の絵（192×108 の PNG。images が作る）
brand/svg/         ブランドガイドから書き出した SVG の元。配信しない
dev/placeholders/  差し替え用の絵の元（SVG）
src/worker.js      本番（Cloudflare Workers）でセキュリティヘッダーを付ける
wrangler.toml      本番の設定
Caddyfile          手元の配信
compose.yaml       手元の配信と検査のサービス
dev/screenshot/    検査と画像づくり（Dockerfile・package.json・*.mjs）
```

## 開発環境

ホストには何も入れません。Docker（Compose v2）だけを使います。

```sh
docker compose up -d      # http://localhost:8080
docker compose down       # 止める
```

`public/` は読み取り専用でマウントしているので、保存すればそのまま反映されます。8080 が埋まっているときは、`SR_LP_PORT=8091 docker compose up -d` のように手元のポートを変えます。

## 検査

検査のサービスは `screenshot` の profile に置いてあり、`docker compose up` では起動しません。3 つとも `dev/screenshot/` から image `sr-lp-devtools` を作ります。

| 目的 | コマンド | 見ているもの |
|---|---|---|
| 動き | `docker compose --profile screenshot run --rm --build e2e` | `site.mjs`。PASS／FAIL を 1 行ずつ出し、1 件でも FAIL なら終了コード 1 |
| 見た目 | `docker compose --profile screenshot run --rm --build screenshot` | `public/` 直下の HTML を幅 320・375・768・1280 で撮り、`screenshots/`（git 管理外）へ出す |
| 画像づくり | `docker compose --profile screenshot run --rm --build images` | 下の「画像の作り方」 |

`site.mjs` が確かめていることは次のとおりです。

- `h1` が 1 つで、見出しのレベルが飛ばない
- 運行情報の帯が社名の行のすぐ下、主ナビより上にあり、文が読める
- 主ナビが 4 項目で、リンク先がページの中にある。幅 375 ではメニューのボタンで `aria-expanded` と `aria-label` が切り替わり、Esc とリンクで閉じる。幅 768・1280 ではボタンを出さない
- カルーセル: `aria-roledescription`、各スライドの `role="group"` と「3 枚中 1 枚目: …」、見えないスライドの `inert` と `aria-hidden`。最初の 8 秒で 1 回だけ送り、手で送ると数え直す。前へ・次へ・印・左右キー・スワイプ（横 40px 以上かつ縦より大きいときだけ）。一時停止、動きを減らす設定、マウスを乗せている間・フォーカス中・タブが隠れている間は送らない。自動のときは `aria-live="off"`、手で送ったときと止まっているときは `polite`。JS なしでは 1 枚目だけでボタンを出さない
- 差し替え用の絵が 192×108 で、`is-placeholder`・`image-rendering: pixelated`・「写真準備中」の札がある
- 「準備中」の項目に `href` が無い。リンクはページ内の `#id` とトップの `./` だけ
- 幅 320・375・768・1280 で横スクロールが出ず、`overflow: hidden` の親から子がはみ出さない
- どの幅でも文字が 12px 以上（インラインの SVG の文字は表示の大きさに直して測る）
- JS を切っても、文字がすべて見える（2 枚目以降のスライドと、JS が無いと使えないので `hidden` のままにしたメニューのボタン・カルーセルのボタンを除く）
- コンソールのエラーと、400 以上の応答が無い。`<img>` がすべて読める
- ヘッダーの紋章と社名「山」に朱の丸が、フッター（反転）に黄の丸が見え、朱の丸が「山」の右上にある（撮った画像の画素で数える）
- 駅名が 6 つあり、駅ナンバーは芝山の EN01・HS05 だけ。運賃・時刻の数字とブランドガイドの解説文が無い
- フッターに架空である旨の文がある。最初の Tab でスキップリンクに移る。3 つのセキュリティヘッダーが付いている

検査が効いていることは、末尾の 9 件の「対照」で確かめています。朱の丸を消す・左へずらす、紋章を 404 にする、「時刻表」をリンクにする、スライドの絵を枠より広げる、日付を 10px にする、送りの間隔を 3 秒にする、動きを減らす設定を見なくする、運行情報の帯を動かす。それぞれの検査が狙った理由で落ちれば PASS です。

## 画像の作り方

写真は使っていません。ページの絵は、ブランドガイドの SVG と、バナーの差し替え用の絵です。

- バナーの差し替え用の絵は `dev/placeholders/*.svg` に描き、`images` サービスが 192×108 の PNG にして `public/slides/` へ出します。写真に替えたら、`is-placeholder` の class と「写真準備中」の札を消します

- `<img>` で使う SVG（紋章・反転の紋章・車両 2 種）は、`images` サービスが `brand/svg/` から `public/` へ写します。書体は HTML の `<link>` で読むので、写すときに SVG の中の `@import` を取り除きます
- 文字を含む絵（駅ナンバー）は、ページの書体が効くよう `index.html` にインラインで入れています。`brand/svg/` を直したときは、手で写し直します
- ロゴは紋章の `<img>` と、源ノ明朝 Heavy の社名の文字で組んでいます。「山」の右肩の丸は CSS の背景で描いています

## 本番の配信

Cloudflare Workers の静的アセット配信を使います。`wrangler.toml` の `[assets] directory = "./public"` だけを配信し、`src/worker.js` が `X-Content-Type-Options`・`Referrer-Policy`・`X-Frame-Options` を付けます。ヘッダーを変えるときは、`src/worker.js` と `Caddyfile` を同時に変えます。

デプロイの手順: 未確認。`wrangler deploy` で出せる想定ですが、アカウントの設定もデプロイも試していません。

## 後始末

```sh
docker compose down
docker rmi sr-lp-devtools
```

`docker builder prune`・`docker system prune`・`docker image prune` のように範囲で消すコマンドは使いません。
