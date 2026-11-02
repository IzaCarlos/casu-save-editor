from core.item_meta import (
    is_liquid_container,
    is_battery_item,
    is_magazine_item,
    is_gun_item,
    refill_liquid,
    set_liquid_stack,
    get_item_meta,
    get_battery_state,
    set_battery_state,
    get_magazine_state,
    set_magazine_state,
    refill_magazine,
    get_gun_state,
    set_gun_state,
    refill_gun,
    WATER_COMP_KEY,
    BATTERY_COMP_KEY,
    PAINKILLERS_COMP_KEY,
    AMMO_COMP_KEY,
    GUN_COMP_KEY,
)


def unmark_cheated(data: dict) -> None:
    data["cheatedSave"] = False


def heal_player(data: dict) -> None:
    body = data.get("body", {})
    body.update({
        "bloodOxygen": 100.0,
        "bloodVolume": 100.0,
        "heartRate": 80.0,
        "respiratoryRate": 100.0,
        "bloodPressure": 120.0,
        "bloodVesselSize": 1.0,
        "fibrillationProgress": 0.0,
        "fibrillationForced": False,
        "bloodViscosity": 0.0,
        "adrenaline": 0.0,
        "curAdrenaline": 0.0,
        "happiness": 100.0,
        "hunger": 100.0,
        "thirst": 100.0,
        "stamina": 100.0,
        "energy": 100.0,
        "brainHealth": 100.0,
        "consciousness": 100.0,
        "shock": 0.0,
        "temperature": 36.6,
        "sicknessAmount": 0.0,
        "septicShock": 0.0,
        "disfigured": False,
        "eyeGone": False,
        "bothEyesGone": False,
        "radiationSickness": 0.0,
        "hearingLoss": 0.0,
        "internalBleeding": 0.0,
        "hemothorax": 0.0,
        "painShock": 0.0,
        "traumaAmount": 0.0,
        "wetness": 0.0,
        "snowAmount": 0.0,
        "dirtyness": 0.0,
        "brainGrowSickness": 0.0,
        "hasPulmonaryEmbolism": False,
        "strokeAmount": 0.0,
        "venomTotal": 0.0,
        "venomCurrent": 0.0,
        "venomFake": 0.0,
    })

    # Clear Painkillers / opiate toxicity in bodyComponents
    body_comps = data.get("bodyComponents", {})
    if PAINKILLERS_COMP_KEY in body_comps:
        body_comps[PAINKILLERS_COMP_KEY].update({
            "opiateAmount": 0.0,
            "opiateTolerance": 0.0,
            "opiateReception": 0.0,
            "actualOpiateReception": 0.0,
            "antagonistAmount": 0.0,
        })


def clear_toxins_and_rads(data: dict) -> None:
    body = data.get("body", {})
    body.update({
        "venomTotal": 0.0,
        "venomCurrent": 0.0,
        "venomFake": 0.0,
        "radiationSickness": 0.0,
        "sicknessAmount": 0.0,
        "septicShock": 0.0,
        "internalBleeding": 0.0,
        "hemothorax": 0.0,
    })
    body_comps = data.get("bodyComponents", {})
    if PAINKILLERS_COMP_KEY in body_comps:
        body_comps[PAINKILLERS_COMP_KEY].update({
            "opiateAmount": 0.0,
            "opiateReception": 0.0,
            "actualOpiateReception": 0.0,
        })


def heal_limbs(data: dict) -> None:
    for limb in data.get("limbs", []):
        limb.update({
            "skinHealth": 100.0,
            "muscleHealth": 100.0,
            "dislocated": False,
            "broken": False,
            "splinted": False,
            "infected": False,
            "infectionAmount": 0.0,
            "pain": 0.0,
            "bleedAmount": 0.0,
            "dislocationTimer": 0.0,
            "boneHealTimer": 0.0,
            "blockedBleeding": False,
            "shrapnel": 0,
            "furBloodAmount": 0.0,
            "disinfectionTime": 0.0,
            "bandageSlowAmount": 0.0,
            "skinHealAmount": 0.0,
            "dismembered": False,
        })


def set_limb_prosthetic(limb: dict, prosthetic_id: str) -> None:
    prosthetic_id = prosthetic_id.strip() if prosthetic_id else ""
    prev = limb.get("prostheticInfo")
    if not isinstance(prev, dict):
        prev = {}
    if prosthetic_id:
        if prosthetic_id == "peo":
            force, armor = 0.5, 0.0
        elif prosthetic_id == "steelprosthesis":
            force, armor = 0.2, 0.25
        elif prosthetic_id == "peglimb":
            force, armor = -0.15, 0.0
        else:
            force = float(prev.get("forceChange", 0.2))
            armor = float(prev.get("armorChange", 0.0))
        limb["prostheticInfo"] = {
            "hasProsthetic": True,
            "itemId": prosthetic_id,
            "forceChange": force,
            "armorChange": armor,
            "destroyItem": prosthetic_id,
            "appearancePath": str(prev.get("appearancePath", "")),
            "maxHoles": int(prev.get("maxHoles", 0)),
            "r": float(prev.get("r", 0.0)),
            "g": float(prev.get("g", 0.0)),
            "b": float(prev.get("b", 0.0)),
        }
        limb["dismembered"] = False
        limb["bleedAmount"] = 0.0
    else:
        limb["prostheticInfo"] = {
            "hasProsthetic": False,
            "itemId": "",
            "forceChange": 0.0,
            "armorChange": 0.0,
            "destroyItem": "",
            "appearancePath": "",
            "maxHoles": 0,
            "r": 0.0,
            "g": 0.0,
            "b": 0.0,
        }


def full_heal_everything(data: dict) -> None:
    heal_player(data)
    heal_limbs(data)


def repair_all_items(data: dict) -> None:
    items = data.get("items", [])
    comps = data.get("itemComponents", [])
    for i, item in enumerate(items):
        item["condition"] = 1.0
        comp = comps[i] if i < len(comps) else {}
        item_id = item.get("id", "")
        if is_liquid_container(item_id, comp):
            refill_liquid(item, comp)
        elif is_battery_item(item_id, comp):
            b_state = get_battery_state(item, comp)
            b_type = b_state["battery_type"] or ("largebattery" if item_id == "gravbag" else "mediumbattery")
            set_battery_state(item, comp, b_type, 100.0)
        elif is_magazine_item(item_id, comp):
            refill_magazine(item, comp)
        elif is_gun_item(item_id, comp):
            refill_gun(item, comp)


def add_item(
    data: dict,
    item_id: str,
    condition: float = 1.0,
    slot: int = 0,
    wear_slot: str | None = None,
    label: str = "",
    swatch: int = 0,
    liquid_stack: list[dict] | None = None,
    battery_type: str | None = None,
    ammo_rounds: int | None = None,
    has_mag: bool | None = None,
    rounds_in_mag: int | None = None,
    round_in_chamber: int = 0,
) -> dict:
    meta = get_item_meta(item_id)
    new_item = {
        "id": item_id,
        "condition": float(condition),
        "slot": slot,
        "wearSlot": wear_slot,
        "favourited": False,
        "label": label,
        "swatch": swatch,
    }

    comp = {}
    if is_liquid_container(item_id):
        stack = liquid_stack if liquid_stack is not None else meta.get("defaultContents", [])
        if not stack:
            def_liq = meta.get("defaultLiquid", "water")
            cap = float(meta.get("capacity", 100.0))
            stack = [{"liquidId": def_liq, "amount": cap}]
        set_liquid_stack(new_item, comp, stack)
    elif is_battery_item(item_id):
        b_type = battery_type or ("largebattery" if item_id == "gravbag" else "mediumbattery")
        set_battery_state(new_item, comp, b_type, condition * 100.0)
    elif is_magazine_item(item_id):
        refill_magazine(new_item, comp)
        if ammo_rounds is not None:
            set_magazine_state(new_item, comp, rounds=ammo_rounds)
    elif is_gun_item(item_id):
        refill_gun(new_item, comp)
        if has_mag is not None or rounds_in_mag is not None or round_in_chamber != 0:
            gstate = get_gun_state(new_item, comp)
            hm = has_mag if has_mag is not None else gstate["has_mag"]
            rm = rounds_in_mag if rounds_in_mag is not None else gstate["rounds_in_mag"]
            set_gun_state(
                new_item,
                comp,
                has_mag=hm,
                rounds_in_mag=rm,
                round_in_chamber=round_in_chamber,
                safe=False,
                racked=True,
            )

    data.setdefault("items", []).append(new_item)
    data.setdefault("itemComponents", []).append(comp)
    return new_item


def remove_item(data: dict, index: int) -> bool:
    items = data.get("items", [])
    comps = data.get("itemComponents", [])
    if 0 <= index < len(items):
        items.pop(index)
        if index < len(comps):
            comps.pop(index)
        return True
    return False
