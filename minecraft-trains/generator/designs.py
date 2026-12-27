"""The five designs as data, transcribed from the Claude Design canvas (Plan1..5.dc.html, the
`S` object in each file's script). Change a colour or a code here and every car, BOM and
drawing follows.

Codes follow the canvas:
  side cab columns (y2, y3, y4): BODY, BODY|lo, BODY|hi, W (glass), K (black)
  front rows (y4, y3, y2) per core z 0..2:
    BODY, K, W, FW (tinted glass), WR (recessed glass), DW (door window), TD (through door)
    with suffixes |hl |hl2 |hlb |num |dest (white lamp), |tl (red lamp), |lo, |lo:Y, |trim
  roof equipment (x_from, x_to, code): AC cooler, VT ventilator, PN diamond, PA single arm
"""

from dataclasses import dataclass

M = "minecraft:"
ROOF = M + "smooth_stone"
UNDERFLOOR = M + "gray_concrete"


@dataclass(frozen=True)
class Design:
    key: str
    name: str
    basis: str
    labels: tuple  # car labels 1..3
    body: str
    band_lo: str  # y2, upper part (copycat_slice) or None
    band_hi: str  # y4, lower part (copycat_slice) or None
    cab0: tuple  # side column x=0, codes for y2, y3, y4
    cab1: tuple  # side column x=1
    front: tuple  # rows y4, y3, y2; each three codes for core z 0..2
    roof_end: tuple  # equipment on lead and trail cars (trail is mirrored)
    roof_mid: tuple  # equipment on the middle car
    black: str = M + "black_concrete"
    through_door: str = None  # material of the front through door (TD); defaults to body
    roof_unit: str = M + "iron_block"
    vent: str = ROOF
    seat: str = "create:blue_seat"


DESIGNS = (
    Design(
        key="plan1_201",
        name="案1 朱帯の快速（201系風）",
        basis="201系。上半分が黒いブラックフェイス、上部に前照灯、左右に表示器。朱色の単色",
        labels=("クハ", "モハ", "クハ"),
        body=M + "orange_concrete", band_lo=None, band_hi=None,
        cab0=("BODY", "K", "K"), cab1=("BODY", "W", "BODY"),
        front=(("K|num", "K|hl2", "K|dest"),
               ("W", "W", "W"),
               ("BODY|tl", "BODY", "BODY|tl")),
        roof_end=((8, 11, "AC"),),
        roof_mid=((3, 4, "PN"), (8, 11, "AC")),
        seat="create:red_seat",
    ),
    Design(
        key="plan2_103low",
        name="案2 若草の三枚窓（103系 低運転台風）",
        basis="103系 低運転台。非貫通の三枚窓、窓上に前照灯 1 灯、窓下に標識灯。ウグイスの単色。屋根は通風器",
        labels=("クモハ", "モハ", "クハ"),
        body=M + "lime_concrete", band_lo=None, band_hi=None,
        cab0=("BODY", "BODY", "BODY"), cab1=("BODY", "W", "BODY"),
        front=(("BODY", "BODY|hl", "BODY"),
               ("W", "W", "W"),
               ("BODY|tl", "BODY", "BODY|tl")),
        roof_end=((3, 3, "VT"), (7, 7, "VT"), (12, 12, "VT"), (16, 16, "VT")),
        roof_mid=((3, 4, "PN"), (8, 8, "VT"), (12, 12, "VT"), (16, 16, "VT")),
        seat="create:green_seat",
    ),
    Design(
        key="plan3_103hi",
        name="案3 地下鉄対応の灰と緑（103系1000番台風）",
        basis="103系1000番台。高運転台（前面窓を y4 に上げる）、貫通扉、前照灯 2 灯と飾り帯。灰地に青緑の帯",
        labels=("クモハ", "モハ", "クハ"),
        body=M + "light_gray_concrete", band_lo=M + "cyan_concrete", band_hi=None,
        cab0=("BODY|lo", "BODY", "BODY"), cab1=("BODY|lo", "W", "BODY"),
        front=(("W", "DW", "W"),
               ("BODY|trim|hl", "TD", "BODY|trim|hl"),
               ("BODY|lo|tl", "TD|lo", "BODY|lo|tl")),
        roof_end=((8, 11, "AC"),),
        roof_mid=((3, 4, "PN"), (8, 11, "AC")),
        seat="create:light_blue_seat",
    ),
    Design(
        key="plan4_205conv",
        name="案4 改造顔の銀（205系 先頭車化改造車風）",
        basis="205系 先頭車化改造車。前面は 1 枚の大きなガラス、その内側に行先表示。銀に水色と黄の帯",
        labels=("クハ", "モハ", "クモハ"),
        body=M + "iron_block", band_lo=M + "light_blue_concrete", band_hi=M + "yellow_concrete",
        cab0=("BODY|lo", "W", "BODY|hi"), cab1=("BODY|lo", "W", "BODY|hi"),
        front=(("FW|hl", "FW|dest", "FW|hl"),
               ("FW", "FW", "FW"),
               ("BODY|lo", "BODY|lo", "BODY|lo")),
        roof_end=((8, 11, "AC"),),
        roof_mid=((3, 4, "PA"), (8, 11, "AC")),
        seat="create:gray_seat",
    ),
    Design(
        key="plan5_301",
        name="案5 アルミ地の黄帯（301系風）",
        basis="301系。非常用貫通扉、左右は奥まった前面窓、窓下に前照灯 2 灯。無塗装の銀に黄の帯。冷房 2 基",
        labels=("クハ", "モハ", "クハ"),
        body=M + "iron_block", band_lo=None, band_hi=M + "yellow_concrete",
        cab0=("BODY", "W", "W"), cab1=("BODY", "W", "BODY|hi"),
        front=(("WR", "DW", "WR"),
               ("WR", "TD", "WR"),
               ("BODY|lo:Y|hlb", "TD|lo:Y", "BODY|lo:Y|hlb")),
        roof_end=((6, 8, "AC"), (11, 13, "AC")),
        roof_mid=((3, 4, "PN"), (6, 8, "AC"), (11, 13, "AC")),
    ),
)
