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
out/renders/<案>/*.png                             確認用の画像
out/geometry/<案>.json                             キャンバス用の形データ（1/8 ブロック単位の直方体）
```

## 座標

- 1 両は長さ 35（x）、幅 5（z）、高さ 7（y=0〜6）。1 ブロックは約 0.57 m です。
- y=0 は線路の 1 つ上（台車の段）で、床の上面は y=2 です。y≥7 に出られるのはパンタグラフだけです。`kit.PANTO_IDS` のブロック（鉄格子・鎖など）か、y=6 から 1/8 単位で途切れずにつながり、長さ（x の幅）が 5 ブロック以内のコピーキャットの塊に限ります（`kit.raised_errors`）。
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
| `ac_unit` / `ventilator` / `panto_base` | 屋根上の機器 |
| `diamond_pantograph(x, frame, shoe, insulator, base)` / `single_arm_pantograph(x, toward, …)` | パンタグラフ（下の節） |
| `bogies()` | 台車 2 個 |
| `turn` / `mirror_x` | 車両を回す・前後を反転する |

### パンタグラフ

`diamond_pantograph(x)` は、PS16・PS21 を半分ほど上げた形の菱形パンタです。中心線は x 列の西の面にあり、x-2〜x+1 の 4 ブロックを使います。台座（`panto_base`）も含めて返すので、案の側で台座を別に置く必要はありません。

- 横から見ると、z=1 と z=3 の 2 枚の枠が菱形に見えます。足は y=7.0 の中心線、膝は中心から 2 ブロック外の y=8.0、頂点は y=9.0 です。
- 腕は `copycat_slope_layer` の薄いくさび 2 個でできています。1 個は腕の線の下に立ち、もう 1 個は線の上から下がります。2 個は継ぎ目で重なるので、1/8 単位で途切れません。中は空いています。
- 足の下の台座には、半ブロック幅の碍子が立ちます（`copycat_half_layer`。半分は台座と同じ 2/8、もう半分が 1 ブロックの高さ）。膝には 2 枚の枠をつなぐ 2/8 の横桟があります。
- 舟は y=9 の下端に、車体の幅いっぱい（z=0〜4）に渡した 4/8 × 2/8 の棒です。
- 素材は `frame`（既定 `smooth_stone`）、`shoe`（`iron_block`）、`insulator`（`white_concrete`）、`base`（`gray_concrete`）で変えられます。

`single_arm_pantograph(x, toward)` は、その片側だけを屋根の中央（z=2）に 1 枚立てたシングルアームです。膝は `toward` の側に出ます。

Copycats+ には、細い斜めの棒の形がありません。斜めを作れるのは斜面の形（くさび）だけで、どれも 1 ブロックの奥行きを持ちます。そのため枠は、横から見ると細く、斜めや正面から見ると 1 ブロック幅の板になります。画像ではくさびが 1/8 の段に描かれますが、ゲームでは Copycats+ のモデル（`CopycatSlopeModelCore.assembleSlope`）のとおり滑らかな斜面になるはずです（未確認）。

塗り分けは `Livery`（車体色、屋根、前面、帯、ガラス、灯具など）で渡します。灯具の既定は `glowstone` で、画像では影を付けません。

## 画像

`out/renders/<案>/` に、等角の立体図（前後）、両端の拡大、側面（左右）、上面、前面、後面、断面と、それらを 1 枚にまとめた `car<N>_sheet.png` を出します。編成が 2 両以上なら `set_iso_front.png` と `set_side_south.png` も出します。

光は見る人の左上から当て、滑らかにした法線で陰を付けます。窓や扉の窪みには短い影を落とします。Minecraft には落ち影が無いので、影は読みやすくするための表現です。色は `blocks.py` の表で、出どころ（テクスチャから測った値、よく引かれる値、目で決めた値）をコメントに書いています。

## 検査

生成のたびに次を確かめ、1 つでも落ちたらファイルを書きません（`checks.py`）。

- 寸法（x 0〜34、z 0〜4、y 0〜6。y≥7 はパンタだけ。コピーキャットは y=6 につながる幅 5 ブロック以内の塊に限る）
- `copycat_board` を使わない（設計図でのクラッシュ #447/#453/#454/#467）
- Copycats+ の単一素材は `id` が `copycats:copycat`、`Material` と `Item` が一致する
- multistate は `id` が `copycats:multistate_copycat`、`material_data` だけを持つ（#414）
- 1 両 2048 ブロック未満、各車の台車 2 個、編成全体で台車の間隔 3 以上、gzip 後 256,000 バイト未満

BOM にはコピーキャットの使用率（個数の割合と、外から見える面のうちコピーキャットが占める割合）を出します。

## 確かめていないこと

ゲーム内での読み込み・印刷・組立は確かめていません。形と blockstate は Copycats+ と Create のソースから写したもので、テクスチャの見た目は画像と異なります。
