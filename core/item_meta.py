import os
import json

METADATA_PATH = os.path.join(os.path.dirname(__file__), "item_metadata.json")
with open(METADATA_PATH, "r", encoding="utf-8") as f:
    ITEM_METADATA = json.load(f)

CONTAINER_IDS = {
    "bandolier", "belt", "bigpack", "box", "brokenbag", "bucketofnochicken",
    "duffelbag", "fannypack", "foliagebag", "gravbag", "hoodie", "jetpack",
    "legpouch", "materialpouch", "medkit", "minifleshrebuilder", "nopopcorn",
    "plasticbag", "pouch", "purse", "slingbag", "smallpack", "toolbox",
    "trashbag", "traumarig"
}

LIQUID_IDS = [
    "alcohol", "alienblood", "amiodarone", "antibiotics", "antidepressants",
    "antirad", "antiserum", "antivenom", "applejuice", "biochem", "bleach",
    "blood", "braingrow", "carbonatedwater", "ceftriaxone", "cereal",
    "chloroform", "chocolatemilk", "coffee", "dirtywater", "disinfectant",
    "energydrink", "epinephrine", "fat", "fentanyl", "groundwater", "heroin",
    "highgradestimulant", "hotsauce", "icecream", "icetea", "keratinbooster",
    "ketchup", "lemonade", "localanesthetic", "lowgradestimulant", "lrdserum",
    "lumalgae", "mercury", "midgradestimulant", "milk", "mindwipe", "mold",
    "morphine", "naloxone", "naltrexone", "oil", "oliveoil", "opium",
    "orangejuice", "oxyline", "painkillers", "powderedmilk", "procoagulant",
    "producejuice", "radwater", "redblood", "redsludge", "refinedjuice",
    "reliefcream", "ringersolution", "saline", "sap", "sleepingpills", "soap",
    "soda", "sodiumnitroprusside", "soup", "sportsdrink", "streptokinase",
    "urine", "vasopressin", "water", "woundglue", "yogurt"
]

WATER_COMP_KEY = "WaterContainerItem, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
BATTERY_COMP_KEY = "BatteryItem, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"


def get_item_meta(item_id: str) -> dict:
    return ITEM_METADATA.get(item_id, {})


def is_liquid_container(item_id: str, comp_dict: dict | None = None) -> bool:
    meta = get_item_meta(item_id)
    if meta.get("type") == "LiquidItemInfo" or "capacity" in meta:
        return True
    if comp_dict and WATER_COMP_KEY in comp_dict:
        return True
    return False


def is_battery_item(item_id: str, comp_dict: dict | None = None) -> bool:
    meta = get_item_meta(item_id)
    if meta.get("type") == "BatteryInfo":
        return True
    if comp_dict and BATTERY_COMP_KEY in comp_dict:
        return True
    return False


def is_storage_container(item_id: str) -> bool:
    return item_id in CONTAINER_IDS


def analyze_item_hierarchy(items: list[dict]) -> list[dict]:
    # mirrors SaveSystem.cs loading loop
    results = []
    root_slots = {}   # slot -> (index, item_id)
    root_wears = {}   # wearSlot -> (index, item_id)

    for i, it in enumerate(items):
        item_id = it.get("id", "")
        slot = it.get("slot", -1)
        wear = it.get("wearSlot")

        is_cont = is_storage_container(item_id)

        if slot >= 0:
            if slot not in root_slots:
                root_slots[slot] = (i, item_id)
                loc_label = f"Held Slot {slot}"
                parent_idx = None
                parent_name = None
                depth = 0
            else:
                p_idx, p_name = root_slots[slot]
                loc_label = f"Inside {p_name} (Slot {slot})"
                parent_idx = p_idx
                parent_name = p_name
                depth = 1
        else:
            if wear not in root_wears:
                root_wears[wear] = (i, item_id)
                loc_label = f"Worn ({wear})" if wear else "Worn"
                parent_idx = None
                parent_name = None
                depth = 0
            else:
                p_idx, p_name = root_wears[wear]
                loc_label = f"Inside {p_name} ({wear})"
                parent_idx = p_idx
                parent_name = p_name
                depth = 1

        results.append({
            "index": i,
            "item_id": item_id,
            "is_container": is_cont,
            "parent_idx": parent_idx,
            "parent_name": parent_name,
            "location_label": loc_label,
            "depth": depth,
            "slot": slot,
            "wearSlot": wear,
        })

    return results


def get_available_destinations(items: list[dict]) -> list[dict]:
    # returns valid slots and container destinations
    destinations = [
        {"label": "Hand / Quick Slot 0", "slot": 0, "wearSlot": None},
        {"label": "Hand / Quick Slot 1", "slot": 1, "wearSlot": None},
        {"label": "Hand / Quick Slot 2", "slot": 2, "wearSlot": None},
    ]

    hierarchy = analyze_item_hierarchy(items)
    for h in hierarchy:
        if h["is_container"]:
            idx = h["index"]
            name = h["item_id"]
            slot = h["slot"]
            wear = h["wearSlot"]
            if slot >= 0:
                destinations.append({
                    "label": f"Inside {name} (Slot {slot})",
                    "slot": slot,
                    "wearSlot": None,
                    "container_idx": idx,
                })
            elif wear:
                destinations.append({
                    "label": f"Inside {name} (Worn: {wear})",
                    "slot": -1,
                    "wearSlot": wear,
                    "container_idx": idx,
                })

    # standard wear slots
    standard_wears = [
        ("Worn: Back", "back"),
        ("Worn: Belt", "belt"),
        ("Worn: Torso Front", "torsofront"),
        ("Worn: Head", "head"),
        ("Worn: Face", "face"),
        ("Worn: Neck", "neck"),
        ("Worn: Hands", "hands"),
        ("Worn: Thigh", "thigh"),
        ("Worn: Feet", "feet"),
    ]
    for lbl, wslot in standard_wears:
        destinations.append({"label": lbl, "slot": -1, "wearSlot": wslot})

    return destinations


def get_liquid_state(item: dict, comp_dict: dict | None) -> dict:
    item_id = item.get("id", "")
    meta = get_item_meta(item_id)
    capacity = float(meta.get("capacity", 100.0))
    default_liquid = meta.get("defaultLiquid", "water")

    if not is_liquid_container(item_id, comp_dict):
        return {
            "is_liquid": False,
            "liquid_id": "",
            "amount": 0.0,
            "capacity": 0.0,
            "is_empty": True,
            "default_liquid": default_liquid,
        }

    stack = []
    if comp_dict and WATER_COMP_KEY in comp_dict:
        stack = comp_dict[WATER_COMP_KEY].get("stack", [])

    if stack and len(stack) > 0:
        liq_id = stack[0].get("liquidId", default_liquid)
        amt = float(stack[0].get("amount", 0.0))
        return {
            "is_liquid": True,
            "liquid_id": liq_id,
            "amount": amt,
            "capacity": capacity,
            "is_empty": amt <= 0.0,
            "default_liquid": default_liquid,
        }

    return {
        "is_liquid": True,
        "liquid_id": default_liquid,
        "amount": 0.0,
        "capacity": capacity,
        "is_empty": True,
        "default_liquid": default_liquid,
    }


def set_liquid_state(item: dict, comp_dict: dict, liquid_id: str, amount: float) -> None:
    amount = max(0.0, float(amount))
    if WATER_COMP_KEY not in comp_dict:
        comp_dict[WATER_COMP_KEY] = {}

    if amount > 0.0 and liquid_id:
        comp_dict[WATER_COMP_KEY]["stack"] = [{"liquidId": liquid_id, "amount": amount}]
        item["condition"] = 1.0
    else:
        comp_dict[WATER_COMP_KEY]["stack"] = []
        item["condition"] = 0.0


def refill_liquid(item: dict, comp_dict: dict) -> None:
    item_id = item.get("id", "")
    meta = get_item_meta(item_id)
    cap = float(meta.get("capacity", 100.0))
    default_liq = meta.get("defaultLiquid", "water")
    set_liquid_state(item, comp_dict, default_liq, cap)
