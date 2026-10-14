from core.item_meta import (
    is_liquid_container,
    refill_liquid,
    set_liquid_state,
    get_item_meta,
    WATER_COMP_KEY,
    BATTERY_COMP_KEY,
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


def full_heal_everything(data: dict) -> None:
    heal_player(data)
    heal_limbs(data)


def repair_all_items(data: dict) -> None:
    items = data.get("items", [])
    comps = data.get("itemComponents", [])
    for i, item in enumerate(items):
        item["condition"] = 1.0
        comp = comps[i] if i < len(comps) else {}
        if is_liquid_container(item.get("id", ""), comp):
            refill_liquid(item, comp)


def add_item(
    data: dict,
    item_id: str,
    condition: float = 1.0,
    slot: int = 0,
    wear_slot: str | None = None,
    label: str = "",
    swatch: int = 0,
    liquid_id: str | None = None,
    liquid_amount: float | None = None,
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
        liq = liquid_id or meta.get("defaultLiquid", "water")
        amt = liquid_amount if liquid_amount is not None else meta.get("capacity", 100.0)
        set_liquid_state(new_item, comp, liq, amt)
    elif meta.get("type") == "BatteryInfo":
        comp[BATTERY_COMP_KEY] = {
            "maxCharge": 100.0,
            "batteryType": item_id,
            "batteryWasFavourited": False,
        }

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
