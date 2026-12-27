"""Block vocabulary: block states, copycat kinds, materials, colours, and the 180-degree turn.

A car is a dict {(x, y, z): Cell}. A Cell is a block state plus, for a copycat, the
material block it copies. Everything about how a block is serialised or counted is
looked up from the tables here, so the car builder never branches on block names.
"""

from dataclasses import dataclass

# Copycats+ single-material blocks (block entity id copycats:copycat). Source: tech research 2/3.
COPYCAT_SINGLE = frozenset({
    "copycats:copycat_block", "copycats:copycat_beam", "copycats:copycat_vertical_step",
    "copycats:copycat_half_panel", "copycats:copycat_layer", "copycats:copycat_slice",
    "copycats:copycat_vertical_slice", "copycats:copycat_slope", "copycats:copycat_vertical_slope",
})
# Multistate blocks keep their materials in material_data only. None are used today;
# the set exists so the validator can enforce the rule if one is added.
COPYCAT_MULTI = frozenset({
    "copycats:copycat_slab", "copycats:copycat_byte", "copycats:copycat_byte_panel",
    "copycats:copycat_half_layer", "copycats:copycat_vertical_half_layer",
    "copycats:copycat_stacked_half_layer", "copycats:copycat_board",
})
# Blocks whose Schematicannon cost is one body item per layer
# (ICopycatBlock.getRequiredItemsForLayer, used by the layer and slice blocks).
LAYERED = frozenset({"copycats:copycat_layer", "copycats:copycat_slice"})
FORBIDDEN = frozenset({"copycats:copycat_board"})  # schematic crashes, issues #447/#453/#454/#467

# Full-cube blocks allowed as copycat material (tech research 3: concrete, terracotta, wool,
# iron block, smooth stone pass the material check; glass is unverified and excluded).
MATERIALS = frozenset({
    "minecraft:orange_concrete", "minecraft:lime_concrete", "minecraft:light_gray_concrete",
    "minecraft:cyan_concrete", "minecraft:black_concrete", "minecraft:gray_concrete",
    "minecraft:yellow_concrete", "minecraft:light_blue_concrete", "minecraft:white_concrete",
    "minecraft:red_concrete", "minecraft:iron_block", "minecraft:smooth_stone",
})

# Approximate texture colours for the drawings. Concrete values are the commonly quoted
# texture averages (design research table, source B: memory, unverified); the rest are
# eyeballed placeholders. They only colour the preview, never the schematic.
COLORS = {
    "minecraft:orange_concrete": "#E06101",
    "minecraft:lime_concrete": "#5EA918",
    "minecraft:light_gray_concrete": "#7D7D73",
    "minecraft:cyan_concrete": "#157788",
    "minecraft:black_concrete": "#080A0F",
    "minecraft:gray_concrete": "#36393D",
    "minecraft:yellow_concrete": "#F0AF15",
    "minecraft:light_blue_concrete": "#2389C6",
    "minecraft:white_concrete": "#CFD5D6",
    "minecraft:red_concrete": "#8E2121",
    "minecraft:gray_stained_glass_pane": "#4A5A68",
    "minecraft:lightning_rod": "#C46A4C",
    "create:train_door": "#5B6B7A",
    "minecraft:iron_block": "#DCDCDC",
    "minecraft:smooth_stone": "#9E9E9E",
    "minecraft:glass_pane": "#A9D3DF",
    "minecraft:iron_bars": "#6E6E6E",
    "create:small_bogey": "#3A3A3A",
    "create:controls": "#8A6A43",
    "create:blue_seat": "#3C44AA",
    "create:green_seat": "#5E7C16",
    "create:gray_seat": "#474F52",
    "create:red_seat": "#B02E26",
    "create:light_blue_seat": "#3AB3DA",
}

# Item id a placed block consumes, when it differs from the block id (bogeys: tech research 6,
# AbstractBogeyBlock.getRequiredItems returns railway casing).
ITEM_FOR_BLOCK = {"create:small_bogey": "create:railway_casing"}

STACK_SIZE = 64
SHULKER_SLOTS = 27

_OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "up", "down": "down"}
_DIRECTION_PROPS = ("facing", "offset")
_PANE_SIDES = {"north": "south", "south": "north", "east": "west", "west": "east"}


@dataclass(frozen=True)
class BlockState:
    name: str
    props: tuple = ()  # sorted ((key, value), ...) with string values

    @staticmethod
    def of(name, **props):
        return BlockState(name, tuple(sorted((k, str(v).lower() if isinstance(v, bool) else str(v))
                                             for k, v in props.items())))

    def prop(self, key):
        return dict(self.props).get(key)

    def key(self):
        if not self.props:
            return self.name
        return self.name + "[" + ",".join(f"{k}={v}" for k, v in self.props) + "]"

    def turned_180(self):
        """The state after rotating the block 180 degrees about the vertical axis."""
        props = dict(self.props)
        for key in _DIRECTION_PROPS:
            if key in props:
                props[key] = _OPPOSITE[props[key]]
        # panes and bars carry one flag per side; swap the opposite sides
        if all(side in props for side in _PANE_SIDES) and "facing" not in props:
            props = {**props, **{side: dict(self.props)[_PANE_SIDES[side]] for side in _PANE_SIDES}}
        return BlockState(self.name, tuple(sorted(props.items())))


@dataclass(frozen=True)
class Cell:
    state: BlockState
    material: str = None  # material block id; set exactly when the block is a copycat

    def __post_init__(self):
        is_copycat = self.state.name in COPYCAT_SINGLE or self.state.name in COPYCAT_MULTI
        if is_copycat != (self.material is not None):
            raise ValueError(f"copycat/material mismatch: {self}")
        if self.material is not None and self.material not in MATERIALS:
            raise ValueError(f"material {self.material} is not an allowed full cube")
        if self.state.name in FORBIDDEN:
            raise ValueError(f"{self.state.name} is forbidden")

    @property
    def color(self):
        return COLORS.get(self.material or self.state.name, "#FF00FF")

    def turned_180(self):
        return Cell(self.state.turned_180(), self.material)


def item_for(cell):
    return ITEM_FOR_BLOCK.get(cell.state.name, cell.state.name)


def is_copycat(name):
    return name in COPYCAT_SINGLE or name in COPYCAT_MULTI
