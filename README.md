# sr-lp

芝山旅客鉄道（SHIBAYAMA RAILWAY）の 1 ページの LP です。芝山旅客鉄道は架空の鉄道会社で、実在の団体・路線とは関係ありません。

素の HTML・CSS・JavaScript で書いており、ビルドの工程はありません。`public/` の中身をそのまま配信します。

## ディレクトリ

```
public/            配信するもの（index.html・style.css・main.js・SVG）
brand/svg/         ブランドガイドから書き出した SVG の元。配信しない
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
| 見た目 | `docker compose --profile screenshot run --rm --build screenshot` | `public/` 直下の HTML を幅 375・768・1280 で撮り、`screenshots/`（git 管理外）へ出す |
| 画像づくり | `docker compose --profile screenshot run --rm --build images` | 下の「画像の作り方」 |

`site.mjs` が確かめていることは次のとおりです。

- `h1` が 1 つで、見出しのレベルが飛ばない
- 幅 375・768・1280 で横スクロールが出ない（`scrollWidth <= innerWidth`）
- メニューのボタンで `aria-expanded` と `aria-label` が切り替わり、Esc とリンクで閉じる。幅 1280 ではボタンを出さない
- JS を切っても、ナビのリンクが見えて使え、どの節も読める
- コンソールのエラーと、400 以上の応答が無い
- `<img>` がすべて読める（`naturalWidth > 0`）
- ヘッダーの紋章と社名「山」に朱の丸が、フッター（反転）に黄の丸が見える（撮った画像の画素で数える）
- フッターに架空である旨の文がある
- 最初の Tab でスキップリンクに移り、Enter で本文へ飛ぶ
- 3 つのセキュリティヘッダーが付いている

検査が効いていることは、末尾の「対照」で確かめています。「山」の丸を CSS で消したときと、紋章を 404 にしたときに、それぞれの検査が狙った理由で落ちれば PASS です。

## 画像の作り方

写真は使っていません。ページの絵はすべてブランドガイドの SVG です。

- `<img>` で使う SVG（紋章・反転の紋章・車両 2 種）は、`images` サービスが `brand/svg/` から `public/` へ写します。書体は HTML の `<link>` で読むので、写すときに SVG の中の `@import` を取り除きます
- 文字を含む絵（駅名標・駅ナンバー・列車種別）は、ページの書体が効くよう `index.html` にインラインで入れています。`brand/svg/` を直したときは、手で写し直します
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
