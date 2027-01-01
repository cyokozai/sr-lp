# minecraft-trains

Minecraft の Create と、そのアドオン Copycats+ で使う通勤車の設計図を作る生成器です。JR 東日本の昔の通勤形電車を下敷きにした案を、Create の Schematicannon（砲台）で印刷できる `.nbt` にします。

いまの中身は、案を組むための土台と、見本の先頭車 1 両（`plans/sample.py`、201系風のクハ）です。案は `generator/plans/` に 1 ファイルずつ足します。

## 対象の版

Minecraft 1.21.1 NeoForge、Create 6.0.10、Copycats+ 3.0.11（DataVersion 3955）だけを書き出します。1.20.1 の書式も `schematic.py` に残していますが、既定では作りません。

## 生成とテスト

Python 3.12 の標準ライブラリだけで動きます。ローカルに何も入れず、コンテナの中で実行します。

```sh
cd minecraft-trains
docker run --rm -v "$PWD":/w -w /w python:3.12-slim python -m generator --out out
docker run --rm -v "$PWD":/w -w /w python:3.12-slim python -m unittest discover -s tests
```

`--plan sample` で 1 案だけ、`--no-render` で画像を省いて作ります。同じ入力からは毎回同じバイト列ができます。

## 出力

```
out/schematics/1.21.1/<案>_car1.nbt … _car3.nbt   1 両ずつ
out/schematics/1.21.1/<案>_set.nbt                 編成（車両の間は 1 ブロック、グルー入り）
out/bom/<案>.csv, out/bom/summary.json             材料と、コピーキャットの使用率
out/renders/<案>/*.png                             確認用の画像（段ごとの平面図 car<N>_layer_y<k>.png を含む）
out/layers/<案>_car<N>_y<k>.csv                    段ごとの平面図と同じ内容の表
out/geometry/<案>.json                             キャンバス用の形データ（1/8 ブロック単位の直方体）
```

## 座標

- 1 両は長さ 35（x）、幅 5（z）、高さ 7（y=0〜6）。1 ブロックは約 0.57 m です。
- y=0 は線路の 1 つ上（台車の段）で、床の上面は y=2 です。パンタグラフの部品（`kit.PANTO_IDS`）だけが y≥7 に出られます。
- 先頭車の前頭部は x=0 です。z=0 が北側、z=4 が南側です。
- 台車 `create:small_bogey` は各車の x=6 と x=28（y=0、z=2）にあります。

## 案の約束（`generator/plans/<名前>.py`）

```python
PLAN = {"id": "plan1_201", "title": "…", "base": "…", "concept": "…",
        "formation": ["クハ201", "モハ201", "クハ201"]}

def build(car):          # car は "car1" "car2" "car3"
    return [...]         # kit の部品が返す Placement のリスト
```

`build.py` は `plans/` のモジュールを自動で読みます。案を足しても、ほかのファイルは触りません。先頭車の反対側は `kit.turn()` で 180 度回して作れます。

## 部品集（`generator/kit.py`）

部品はどれも `Placement` のリストを返し、`kit.assemble(...)` で重ねます（後の部品が同じ位置を上書きします）。向きは形の表に問い合わせて決めるので、blockstate を手で推測しなくて済みます。

| 部品 | 作るもの |
|---|---|
| `cc(kind, pos, material, **state)` / `multi(kind, pos, materials, **state)` | Copycats+ の任意の形 1 個 |
| `relief(pos, normal, base, front, back)` | 面を 1/2 ブロックの 2 段で刻む（灯具の窪み、表示器）。`copycat_byte` |
| `face_halves(pos, normal, top, bottom, top_depth, bottom_depth)` | 面の上半分と下半分を別の素材と奥行き（1/8 単位）に |
| `face_sides(pos, normal, left, right, left_depth, right_depth)` | 面の左右（外から見て）を別の素材と奥行きに |
| `face_panel(pos, normal, base, tl=…, …)` | 面の 4 分の 1 ごとに素材を変えた薄板 |
| `face_layer(pos, normal, material, layers)` | 面に貼る板（1/8〜8/8） |
| `octants(pos, {(east, top, south): material})` | 1/2 ブロックの立方体 8 個を手で組む |
| `chamfer(pos, normals, material)` / `bevel(...)` | 縦の 45 度の面取り、斜面 |
| `side_wall(pattern, side, liv)` | 側面。`W` 窓、`P` 柱（戸袋）、`B` 窓なし、`DD` 両開き扉、`d` 乗務員扉、`.` 何も置かない |
| `roof(liv, x0, x1)` | 雨樋の段つきの丸屋根（幕板は車体色、屋根は y=6.5 まで） |
| `ceiling` / `floor` / `seats` / `poles` | 天井、床、ロングシート、握り棒 |
| `cab` / `cab_partition` | 運転台（`create:controls`）と運転士の席、仕切り |
| `end_wall(liv, …)` | 妻面（貫通扉と幌の枠） |
| `front_corners` / `front_windows` / `lower_front` / `front_skirt` / `coupler` | 前面の部品 |
| `underfloor(boxes)` | 床下機器（台車に当たると例外） |
| `ac_unit` / `ventilator` / `panto_base` / `pantograph` / `single_arm_pantograph` | 屋根上の機器 |
| `bogies()` | 台車 2 個 |
| `turn` / `mirror_x` | 車両を回す・前後を反転する |

塗り分けは `Livery`（車体色、屋根、前面、帯、ガラス、灯具など）で渡します。灯具の既定は `glowstone` で、画像では影を付けません。

## 画像

`out/renders/<案>/` に、等角の立体図（前後）、両端の拡大、側面（左右）、上面、前面、後面、断面と、それらを 1 枚にまとめた `car<N>_sheet.png` を出します。編成が 2 両以上なら `set_iso_front.png` と `set_side_south.png` も出します。

画像は素材の色を見分けるための判断材料なので、見る人のほぼ正面（少し上と右）から光を当てます。正面を向いた面は凡例の色のまま、等角図の上面と長い側面は凡例の色に近く、前面だけを一段暗くして角を読めるようにしています。陰は滑らかにした法線で付けます。窓や扉の窪みには、左上からの短く薄い影を落とします。Minecraft には落ち影が無いので、影は読みやすくするための表現です。面の色と凡例の色の差は `tests/test_render.py` の `LegendColourTest` が CIE L\*a\*b\* で確かめます。色は `blocks.py` の表で、出どころ（テクスチャから測った値、よく引かれる値、目で決めた値）をコメントに書いています。

## 段ごとの平面図（手で数えて組むとき）

各車の y=0〜6 を 1 段ずつ上から見た図を `out/renders/<案>/car<N>_layer_y<k>.png` に出します。y=7 より上に部品がある車（パンタグラフのある車）は、その段の図も出します。

- 上が北（z=0）、右が x の大きい側で、上面図（`car<N>_top.png`）と同じ向きです。
- 1 マスが 1 ブロックです。x の番号は格子の上と下、z の番号は左にあります。5 ブロックごとの線と外枠は濃くしてあるので、長い側面はそこを目印に数えます。
- マスは素材の色で塗り、番号（符号）を書いています。図の下の凡例が、その段に出てくる符号の中身（ブロック ID、blockstate、コピーキャットの素材）です。凡例では `minecraft:` を省き、大文字で書いています。multistate の部品は `部分=素材` を並べています。
- 符号は 1 両の中で共通です。同じ符号は、どの段でも同じブロック・同じ向き・同じ素材です。

同じ段を `out/layers/<案>_car<N>_y<k>.csv` にも出します。1 行目が x（0〜34）、1 列目が z（0〜4）で、セルに `ID[blockstate] 素材` が入ります。空のセルは何も置かない場所です。この表は、生成した `.nbt` から読んだブロックと 1 個ずつ一致することをテストで確かめています。

## 検査

生成のたびに次を確かめ、1 つでも落ちたらファイルを書きません（`checks.py`）。

- 寸法（x 0〜34、z 0〜4、y 0〜6。パンタの部品だけ y≥7）
- `copycat_board` を使わない（設計図でのクラッシュ #447/#453/#454/#467）
- Copycats+ の単一素材は `id` が `copycats:copycat`、`Material` と `Item` が一致する
- multistate は `id` が `copycats:multistate_copycat`、`material_data` だけを持つ（#414）
- 1 両 2048 ブロック未満、各車の台車 2 個、編成全体で台車の間隔 3 以上、gzip 後 256,000 バイト未満

BOM にはコピーキャットの使用率（個数の割合と、外から見える面のうちコピーキャットが占める割合）を出します。

## 確かめていないこと

ゲーム内での読み込み・印刷・組立は確かめていません。形と blockstate は Copycats+ と Create のソースから写したもので、テクスチャの見た目は画像と異なります。
