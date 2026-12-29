"""Bill of materials, counted from the exact structure compound that is written to disk."""

import math
from collections import Counter

from .blocks import ITEM_FOR_BLOCK, LAYER_COST, SHULKER_SLOTS, STACK_SIZE, is_copycat
from .shapes import kind_of

SHOTS_PER_GUNPOWDER = 400  # CSchematics.schematicannonShotsPerGunpowder default


def _state_key(entry):
    props = entry.get("Properties")
    if not props:
        return entry["Name"]
    return entry["Name"] + "[" + ",".join(f"{k}={v}" for k, v in sorted(props.items())) + "]"


def _sorted(counter):
    return dict(sorted(counter.items(), key=lambda kv: (-kv[1], kv[0])))


def body_items(name, props):
    """Copycat body items the cannon consumes for one block (ItemRequirement.of)."""
    if name in LAYER_COST:
        return sum(int(props[k]) for k in LAYER_COST[name])
    if kind_of(name) == "multi":
        if name == "copycats:copycat_slab":
            return 2 if props["type"] == "double" else 1  # ItemRequirement.java:106-108
        return sum(1 for v in props.values() if v == "true")  # getRequiredItemsForParts: one per part
    return 1


def materials_of(b):
    nbt = b.get("nbt", {})
    if "Material" in nbt:
        return [nbt["Material"]["Name"]]
    return [d["material"]["Name"] for d in nbt.get("material_data", {}).values()]


def bom(structure):
    palette = structure["palette"]
    by_id, by_state, bodies, body_count, materials, cannon = (Counter() for _ in range(6))
    skipped_upper = 0
    for b in structure["blocks"]:
        entry = palette[b["state"]]
        name = entry["Name"]
        props = entry.get("Properties", {})
        by_id[name] += 1
        by_state[_state_key(entry)] += 1
        # SchematicannonBlockEntity.shouldIgnoreBlockState skips the upper half of doors
        if props.get("half") == "upper" and "hinge" in props:
            skipped_upper += 1
            continue
        if is_copycat(name):
            n = body_items(name, props)
            bodies[name] += 1
            body_count[name] += n
            cannon[name] += n
            for m in materials_of(b):
                materials[m] += 1
                cannon[m] += 1
        else:
            cannon[ITEM_FOR_BLOCK.get(name, name)] += 1

    glue = len(structure["entities"])
    shots = len(structure["blocks"]) - skipped_upper + glue
    stacks = sum(math.ceil(n / STACK_SIZE) for n in cannon.values())
    return {
        "blocks_total": len(structure["blocks"]),
        "blocks_by_id": _sorted(by_id),
        "blocks_by_state": _sorted(by_state),
        "copycat_blocks": sum(bodies.values()),
        "copycat_blocks_by_id": _sorted(bodies),
        "copycat_body_items": _sorted(body_count),
        "copycat_materials": _sorted(materials),
        "door_upper_halves_skipped": skipped_upper,
        "cannon_items": _sorted(cannon),
        "cannon_items_total": sum(cannon.values()),
        "super_glue_entities": glue,
        "cannon_shots": shots,
        "gunpowder": math.ceil(shots / SHOTS_PER_GUNPOWDER),
        "stacks": stacks,
        "shulker_boxes": math.ceil(stacks / SHULKER_SLOTS),
    }


NOTES = [
    "砲台が消費するアイテムは Create 6.0.10 / Copycats+ 3.0.11 のソースを読んで数えた（ゲーム内では未確認）。",
    "コピーキャットの本体: layer・slice・vertical_slice・corner_slice・slope_layer は層の数だけ、half_layer 系は正負の層の合計だけ消費する（ICopycatBlock.getRequiredItemsForLayer）。byte・byte_panel は部位の数（getRequiredItemsForParts）、slab の double は 2。その他は 1。",
    "素材: 単一素材は 1 個、multistate は部位ごとに 1 個（ItemRequirement.of）。",
    "扉の上半分は砲台が飛ばさない（SchematicannonBlockEntity.shouldIgnoreBlockState）。",
    "台車 create:small_bogey は砲台では create:railway_casing を 1 個消費する（AbstractBogeyBlock.getRequiredItems）。",
    "スーパーグルーはエンティティ 1 個につき super_glue の耐久を使う（ItemUseType.DAMAGE）。耐久値は未確認。",
    "火薬は 1 個で 400 発（schematicannonShotsPerGunpowder 既定）。発数＝置くブロック数（扉の上半分を除く）＋グルーのエンティティ数。",
    "スタックは 64 個単位、シュルカーボックスは 27 スタック単位（グルーと火薬は含まない）。",
    "copycat_share_of_visible_faces は 1/8 ブロック単位の外から見える面（窓ガラスで遮った外気に接する面）のうち、コピーキャットの面の割合。",
]
