"""Colours, copycat materials and item rules shared by the kit, the renderer and the BOM.

Colours are average texture colours used only for previews. None of them reach a schematic.
Sources, per group:
  measured   create:train_door, create:railway_casing, create:andesite_casing: averaged from the 16x16
             textures in Create mc1.21.1-6.0.10 (src/main/resources/assets/create/textures/block/
             train_door_bottom.png, railway_casing.png, andesite_casing.png), opaque pixels only.
             The train door's face regions are in shapes.TRAIN_DOOR_FACE.
  quoted     concrete, terracotta and wool: the commonly quoted texture averages (design research
             table, source B: memory, not measured).
  eyeballed  everything else (glass panes, seats, controls, bogey, lamps, vanilla stone blocks).
"""

from .shapes import SHAPES, kind_of

COLORS = {
    "white_concrete": "#CFD5D6", "orange_concrete": "#E06101", "magenta_concrete": "#A9309F",
    "light_blue_concrete": "#2489C7", "yellow_concrete": "#F1AF15", "lime_concrete": "#5EA918",
    "pink_concrete": "#D5658E", "gray_concrete": "#36393D", "light_gray_concrete": "#7D7D73",
    "cyan_concrete": "#157788", "purple_concrete": "#64209C", "blue_concrete": "#2C2E8F",
    "brown_concrete": "#603C20", "green_concrete": "#495B24", "red_concrete": "#8E2121",
    "black_concrete": "#080A0F",
    "white_terracotta": "#D1B2A1", "orange_terracotta": "#A15325", "magenta_terracotta": "#95586C",
    "light_blue_terracotta": "#716C89", "yellow_terracotta": "#BA8523", "lime_terracotta": "#677534",
    "pink_terracotta": "#A14E4E", "gray_terracotta": "#392A23", "light_gray_terracotta": "#876A61",
    "cyan_terracotta": "#575B5B", "purple_terracotta": "#764656", "blue_terracotta": "#4A3B5B",
    "brown_terracotta": "#4D3323", "green_terracotta": "#4C532A", "red_terracotta": "#8F3D2E",
    "black_terracotta": "#251610", "terracotta": "#985E43",
    "white_wool": "#E9ECEC", "orange_wool": "#F07613", "magenta_wool": "#BD44B3", "light_blue_wool": "#3AAFD9",
    "yellow_wool": "#F8C527", "lime_wool": "#70B919", "pink_wool": "#ED8DAC", "gray_wool": "#3E4447",
    "light_gray_wool": "#8E8E86", "cyan_wool": "#158991", "purple_wool": "#792AAC", "blue_wool": "#35399D",
    "brown_wool": "#724728", "green_wool": "#546D1B", "red_wool": "#A12722", "black_wool": "#141519",
    "iron_block": "#DCDCDC", "smooth_stone": "#9E9E9E", "quartz_block": "#EBE5DE", "smooth_quartz": "#EBE5DE",
    "stone": "#7D7D7D", "polished_andesite": "#848685", "andesite": "#888888", "glowstone": "#FBDA74",
    "sea_lantern": "#ACC8BE", "polished_blackstone": "#353038", "blackstone": "#2A2329",
    "glass": "#C0DCE4", "tinted_glass": "#2C2630", "glass_pane": "#C0DCE4",
    "white_stained_glass": "#FFFFFF", "light_gray_stained_glass": "#999999", "gray_stained_glass": "#4C4C4C",
    "black_stained_glass": "#191919", "light_blue_stained_glass": "#6699D8", "cyan_stained_glass": "#4C7F99",
    "blue_stained_glass": "#334CB2",
    "iron_bars": "#8C8C8C", "chain": "#3A3F4A", "lightning_rod": "#C46A4C", "end_rod": "#E8E0D0",
    "lantern": "#E8B858", "soul_lantern": "#7AD0D0", "iron_trapdoor": "#C8C8C8", "smooth_stone_slab": "#9E9E9E",
    "create:small_bogey": "#454545", "create:controls": "#8A6A43", "create:train_door": "#695B47",
    "create:framed_glass_door": "#B5C3C8", "create:andesite_door": "#A3A59A", "create:railway_casing": "#6E5C45",
    "create:andesite_casing": "#6B5D49", "create:brass_casing": "#B8863B",
    "create:white_seat": "#E9ECEC", "create:light_gray_seat": "#8E8E86", "create:gray_seat": "#474F52",
    "create:black_seat": "#1D1D21", "create:red_seat": "#B02E26", "create:blue_seat": "#3C44AA",
    "create:light_blue_seat": "#3AB3DA", "create:green_seat": "#5E7C16", "create:lime_seat": "#80C71F",
    "create:cyan_seat": "#169C9C", "create:brown_seat": "#835432", "create:orange_seat": "#F9801D",
    "create:yellow_seat": "#FED83D", "create:purple_seat": "#8932B8", "create:magenta_seat": "#C74EBD",
    "create:pink_seat": "#F38BAA",
}
for _c, _hex in (("white", "#FFFFFF"), ("light_gray", "#999999"), ("gray", "#4C4C4C"), ("black", "#191919"),
                 ("light_blue", "#6699D8"), ("cyan", "#4C7F99"), ("blue", "#334CB2"), ("green", "#667F33"),
                 ("brown", "#664C33"), ("red", "#993333"), ("orange", "#D87F33"), ("yellow", "#E5E533"),
                 ("lime", "#7FCC19"), ("pink", "#F27FA5"), ("purple", "#7F3FB2"), ("magenta", "#B24CD8")):
    COLORS[f"{_c}_stained_glass_pane"] = _hex
    COLORS[f"{_c}_carpet"] = COLORS.get(f"{_c}_wool", _hex)


# Blocks that give off light in the game; the renderer draws them at full brightness, never shadowed.
EMISSIVE = frozenset({"minecraft:glowstone", "minecraft:sea_lantern"})


def color_of(block_id):
    """Preview colour of a block id or material id ('minecraft:' may be omitted)."""
    key = block_id[len("minecraft:"):] if block_id.startswith("minecraft:") else block_id
    if key in COLORS:
        return COLORS[key]
    if block_id in COLORS:
        return COLORS[block_id]
    return "#FF00FF"


def is_glass(block_id):
    return "glass" in block_id


# Full cubes a copycat may copy. Glass is excluded on purpose (main chat's rule), and so is anything
# that is not a plain full cube (CopycatBlock.java:163-190 rejects block entities, stairs and copycats).
MATERIALS = frozenset(
    f"minecraft:{k}" for k in COLORS
    if any(k.endswith(s) for s in ("_concrete", "_terracotta", "_wool")) or k in (
        "terracotta", "iron_block", "smooth_stone", "quartz_block", "smooth_quartz", "stone",
        "polished_andesite", "andesite", "glowstone", "sea_lantern", "polished_blackstone", "blackstone")
)

FORBIDDEN = frozenset({"copycats:copycat_board"})  # schematic crashes, issues #447/#453/#454/#467


def is_copycat(block_id):
    return block_id in SHAPES and kind_of(block_id) in ("single", "multi", "create_copycat")


# Item a placed block consumes, when it differs from the block id (bogeys: AbstractBogeyBlock.getRequiredItems).
ITEM_FOR_BLOCK = {"create:small_bogey": "create:railway_casing"}

# Copycats+ blocks whose body cost scales with a layer count (ICopycatBlock.getRequiredItemsForLayer callers).
LAYER_COST = {
    "copycats:copycat_layer": ("layers",), "copycats:copycat_slice": ("layers",),
    "copycats:copycat_vertical_slice": ("layers",), "copycats:copycat_corner_slice": ("layers",),
    "copycats:copycat_slope_layer": ("layers",),
    "copycats:copycat_half_layer": ("positive_layers", "negative_layers"),
    "copycats:copycat_vertical_half_layer": ("positive_layers", "negative_layers"),
    "copycats:copycat_stacked_half_layer": ("positive_layers", "negative_layers"),
}

STACK_SIZE = 64
SHULKER_SLOTS = 27
