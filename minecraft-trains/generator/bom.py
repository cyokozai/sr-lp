"""Bill of materials, counted from the exact structure compound that is written to disk."""

import math
from collections import Counter

from .blocks import ITEM_FOR_BLOCK, LAYERED, SHULKER_SLOTS, STACK_SIZE, is_copycat

SHOTS_PER_GUNPOWDER = 400  # CSchematics.schematicannonShotsPerGunpowder default


def _state_key(entry):
    props = entry.get("Properties")
    if not props:
        return entry["Name"]
    return entry["Name"] + "[" + ",".join(f"{k}={v}" for k, v in sorted(props.items())) + "]"


def _sorted(counter):
    return dict(sorted(counter.items(), key=lambda kv: (-kv[1], kv[0])))


def bom(structure):
    palette = structure["palette"]
    by_id, by_state, bodies, body_items, materials, cannon = (Counter() for _ in range(6))
    skipped_upper = 0
    for b in structure["blocks"]:
        entry = palette[b["state"]]
        name = entry["Name"]
        props = entry.get("Properties", {})
        by_id[name] += 1
        by_state[_state_key(entry)] += 1
        units = int(props["layers"]) if name in LAYERED else 1
        if is_copycat(name):
            bodies[name] += 1
            body_items[name] += units
            materials[b["nbt"]["Material"]["Name"]] += 1
        # SchematicannonBlockEntity.shouldIgnoreBlockState skips the upper half of doors
        if props.get("half") == "upper" and "hinge" in props:
            skipped_upper += 1
            continue
        cannon[ITEM_FOR_BLOCK.get(name, name)] += units
        if is_copycat(name):
            cannon[b["nbt"]["Material"]["Name"]] += 1

    glue = len(structure["entities"])
    shots = len(structure["blocks"]) - skipped_upper + glue
    stacks = sum(math.ceil(n / STACK_SIZE) for n in cannon.values())
    return {
        "blocks_total": len(structure["blocks"]),
        "blocks_by_id": _sorted(by_id),
        "blocks_by_state": _sorted(by_state),
        "copycat_bodies": sum(bodies.values()),
        "copycat_bodies_by_id": _sorted(bodies),
        "copycat_body_items": _sorted(body_items),
        "copycat_materials": _sorted(materials),
        "door_upper_halves_skipped": skipped_upper,
        "cannon_items": _sorted(cannon),
        "cannon_items_total": sum(cannon.values()),
        "super_glue_entities": glue,
        "super_glue_item": "create:super_glue x1 (each glue entity uses durability; durability unverified)" if glue else None,
        "cannon_shots": shots,
        "gunpowder": math.ceil(shots / SHOTS_PER_GUNPOWDER),
        "stacks": stacks,
        "shulker_boxes": math.ceil(stacks / SHULKER_SLOTS),
    }


NOTES = [
    "砲台が消費するアイテムは Create 6.0.10 / Copycats+ のソースを読んで数えた（ゲーム内では未確認）。",
    "コピーキャット 1 個は本体 1 ＋素材 1。copycat_layer と copycat_slice は本体を層の数だけ消費する（ICopycatBlock.getRequiredItemsForLayer）。",
    "扉は create:train_door。上半分は砲台が飛ばさない（SchematicannonBlockEntity.shouldIgnoreBlockState）ので、扉 1 枚につき 1 個。#412（ドアの二重消費）は Copycats+ の copycat_door の不具合で、train_door には当たらないと読む（未確認）。",
    "台車 create:small_bogey は砲台では create:railway_casing を 1 個消費する（AbstractBogeyBlock.getRequiredItems）。",
    "スーパーグルーはエンティティ 1 個につき super_glue の耐久を使う（ItemUseType.DAMAGE）。耐久値は未確認。",
    "火薬は 1 個で 400 発（schematicannonShotsPerGunpowder 既定）。発数＝置くブロック数（扉の上半分を除く）＋グルーのエンティティ数。",
    "スタックは 64 個単位、シュルカーボックスは 27 スタック単位（グルーと火薬は含まない）。",
]
