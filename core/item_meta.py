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

BATTERY_ITEM_IDS = {
    "aed", "autopump", "autozoomgoggles", "epda", "flashlight", "geigercounter",
    "grapplinghook", "gravbag", "handcrank", "headlamp", "heavydrill", "lightbulb",
    "manualdefibrillator", "minilaserdrill", "mp3player", "plasmacutter",
    "rangefinder", "terrainscanner", "watch", "smallbattery", "mediumbattery", "largebattery"
}

BATTERY_TYPES = ["", "smallbattery", "mediumbattery", "largebattery"]
BATTERY_CHARGES = {
    "smallbattery": 50.0,
    "mediumbattery": 100.0,
    "largebattery": 300.0,
}

SLOT_NAMES = {
    0: "Slot 0 (Right Hand)",
    1: "Slot 1 (Left Hand)",
    2: "Slot 2 (Mouth)",
    3: "Slot 3 (Belt 1)",
    4: "Slot 4 (Belt 2)",
    5: "Slot 5 (Belt 3)",
}

SLOT_DEFINITIONS = [
    {"label": "Slot 0 (Right Hand)", "slot": 0, "wearSlot": None},
    {"label": "Slot 1 (Left Hand)", "slot": 1, "wearSlot": None},
    {"label": "Slot 2 (Mouth)", "slot": 2, "wearSlot": None},
    {"label": "Slot 3 (Belt 1)", "slot": 3, "wearSlot": None},
    {"label": "Slot 4 (Belt 2)", "slot": 4, "wearSlot": None},
    {"label": "Slot 5 (Belt 3)", "slot": 5, "wearSlot": None},
]

WEAR_SLOT_DEFINITIONS = [
    ("Worn: Back", "back"),
    ("Worn: Belt", "belt"),
    ("Worn: Torso Front", "torsofront"),
    ("Worn: Outer Torso", "outertorso"),
    ("Worn: Torso", "torso"),
    ("Worn: Head / Hat", "hat"),
    ("Worn: Face / Mask", "mouth"),
    ("Worn: Eyes", "eyes"),
    ("Worn: Balaclava", "balaclava"),
    ("Worn: Blindfold", "blindfold"),
    ("Worn: Neck", "neck"),
    ("Worn: Hands", "hands"),
    ("Worn: Arms", "arms"),
    ("Worn: Thigh", "thigh"),
    ("Worn: Thigh Back", "thighback"),
    ("Worn: Knees", "knees"),
    ("Worn: Feet", "feet"),
    ("Worn: Wraps", "wraps"),
    ("Worn: Bandolier", "bandolier"),
]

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
PAINKILLERS_COMP_KEY = "Painkillers, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"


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
    if item_id in BATTERY_ITEM_IDS:
        return True
    meta = get_item_meta(item_id)
    if meta.get("type") == "BatteryInfo":
        return True
    if comp_dict and BATTERY_COMP_KEY in comp_dict:
        return True
    return False


def is_storage_container(item_id: str) -> bool:
    return item_id in CONTAINER_IDS


def is_wearable_in_slot(item_id: str, wear_slot: str) -> bool:
    if not wear_slot:
        return False
    meta = get_item_meta(item_id)
    return meta.get("wearSlot") == wear_slot


def calculate_item_weight(item: dict) -> float:
    item_id = item.get("id", "")
    meta = get_item_meta(item_id)
    base_weight = float(meta.get("weight", 1.0))
    scale = meta.get("scaleWeight", False)
    cond = max(0.0, min(1.0, float(item.get("condition", 1.0))))
    if scale:
        # Mathf.Lerp(0.1f, Stats.weight, condition)
        return round(0.1 + (base_weight - 0.1) * cond, 2)
    return round(base_weight, 2)


def analyze_item_hierarchy(items: list[dict]) -> list[dict]:
    results = []
    root_slots = {}
    root_wears = {}

    for i, it in enumerate(items):
        item_id = it.get("id", "")
        slot = it.get("slot", -1)
        wear = it.get("wearSlot")

        is_cont = is_storage_container(item_id)
        is_wearable_here = is_wearable_in_slot(item_id, wear) if wear else False

        parent_idx = None
        parent_name = None
        depth = 0
        is_orphan = False

        if slot >= 0:
            slot_name = SLOT_NAMES.get(slot, f"Slot {slot}")
            if slot not in root_slots:
                root_slots[slot] = (i, item_id, is_cont)
                loc_label = f"Held ({slot_name})"
            else:
                p_idx, p_name, p_is_cont = root_slots[slot]
                if p_is_cont:
                    loc_label = f"Inside {p_name} ({slot_name})"
                    parent_idx = p_idx
                    parent_name = p_name
                    depth = 1
                else:
                    loc_label = f"⚠️ [ORPHAN] {slot_name} (held item is not a container)"
                    is_orphan = True
        else:
            if wear in root_wears:
                p_idx, p_name, p_is_cont = root_wears[wear]
                if p_is_cont:
                    loc_label = f"Inside {p_name} ({wear})"
                    parent_idx = p_idx
                    parent_name = p_name
                    depth = 1
                else:
                    loc_label = f"⚠️ [ORPHAN] Missing container ({wear})"
                    is_orphan = True
            else:
                if is_wearable_here:
                    root_wears[wear] = (i, item_id, is_cont)
                    loc_label = f"Worn ({wear})" if wear else "Worn"
                else:
                    loc_label = f"⚠️ [ORPHAN] Missing container ({wear})"
                    is_orphan = True

        results.append({
            "index": i,
            "item_id": item_id,
            "is_container": is_cont,
            "parent_idx": parent_idx,
            "parent_name": parent_name,
            "location_label": loc_label,
            "depth": depth,
            "is_orphan": is_orphan,
            "slot": slot,
            "wearSlot": wear,
            "weight": calculate_item_weight(it),
        })

    return results


def get_container_children(items: list[dict], container_idx: int) -> list[int]:
    hierarchy = analyze_item_hierarchy(items)
    return [h["index"] for h in hierarchy if h["parent_idx"] == container_idx]


def get_orphaned_indices(items: list[dict]) -> list[int]:
    hierarchy = analyze_item_hierarchy(items)
    return [h["index"] for h in hierarchy if h["is_orphan"]]


def get_available_destinations(items: list[dict]) -> list[dict]:
    destinations = [
        {"label": s["label"], "slot": s["slot"], "wearSlot": None}
        for s in SLOT_DEFINITIONS
    ]

    hierarchy = analyze_item_hierarchy(items)
    for h in hierarchy:
        if h["is_container"] and not h["is_orphan"]:
            idx = h["index"]
            name = h["item_id"]
            slot = h["slot"]
            wear = h["wearSlot"]
            if slot >= 0:
                slot_label = SLOT_NAMES.get(slot, f"Slot {slot}")
                destinations.append({
                    "label": f"Inside {name} ({slot_label})",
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

    for lbl, wslot in WEAR_SLOT_DEFINITIONS:
        destinations.append({"label": lbl, "slot": -1, "wearSlot": wslot})

    return destinations


def get_liquid_state(item: dict, comp_dict: dict | None) -> dict:
    item_id = item.get("id", "")
    meta = get_item_meta(item_id)
    capacity = float(meta.get("capacity", 100.0))
    default_contents = meta.get("defaultContents", [])
    if not default_contents:
        def_liq = meta.get("defaultLiquid", "water")
        def_amt = float(meta.get("defaultLiquidAmount", capacity))
        default_contents = [{"liquidId": def_liq, "amount": def_amt}]

    if not is_liquid_container(item_id, comp_dict):
        return {
            "is_liquid": False,
            "capacity": 0.0,
            "stack": [],
            "total_amount": 0.0,
            "is_empty": True,
            "default_contents": default_contents,
        }

    stack = []
    if comp_dict and WATER_COMP_KEY in comp_dict:
        raw_stack = comp_dict[WATER_COMP_KEY].get("stack", [])
        for entry in raw_stack:
            if isinstance(entry, dict) and "liquidId" in entry:
                stack.append({
                    "liquidId": str(entry.get("liquidId", "")),
                    "amount": float(entry.get("amount", 0.0)),
                })

    total_amt = sum(s["amount"] for s in stack)
    return {
        "is_liquid": True,
        "capacity": capacity,
        "stack": stack,
        "total_amount": total_amt,
        "is_empty": total_amt <= 0.0,
        "default_contents": default_contents,
    }


def set_liquid_stack(item: dict, comp_dict: dict, stack: list[dict]) -> None:
    if WATER_COMP_KEY not in comp_dict:
        comp_dict[WATER_COMP_KEY] = {}

    clean_stack = []
    for s in stack:
        amt = float(s.get("amount", 0.0))
        liq = str(s.get("liquidId", "")).strip()
        if amt > 0.0 and liq:
            clean_stack.append({"liquidId": liq, "amount": amt})

    comp_dict[WATER_COMP_KEY]["stack"] = clean_stack
    total = sum(s["amount"] for s in clean_stack)
    item["condition"] = 1.0 if total > 0.0 else 0.0


def refill_liquid(item: dict, comp_dict: dict) -> None:
    item_id = item.get("id", "")
    meta = get_item_meta(item_id)
    def_contents = meta.get("defaultContents", [])
    if not def_contents:
        def_liq = meta.get("defaultLiquid", "water")
        cap = float(meta.get("capacity", 100.0))
        def_contents = [{"liquidId": def_liq, "amount": cap}]
    set_liquid_stack(item, comp_dict, def_contents)


def get_battery_state(item: dict, comp_dict: dict | None) -> dict:
    item_id = item.get("id", "")
    if not is_battery_item(item_id, comp_dict):
        return {"is_battery": False, "battery_type": "", "max_charge": 0.0, "charge_pct": 0.0, "has_battery": False}

    b_type = "largebattery" if item_id == "gravbag" else "mediumbattery"
    max_charge = BATTERY_CHARGES.get(b_type, 100.0)

    if comp_dict and BATTERY_COMP_KEY in comp_dict:
        b_data = comp_dict[BATTERY_COMP_KEY]
        b_type = b_data.get("batteryType", b_type)
        max_charge = float(b_data.get("maxCharge", BATTERY_CHARGES.get(b_type, 100.0)))

    cond = float(item.get("condition", 1.0))
    has_b = bool(b_type and b_type != "")
    return {
        "is_battery": True,
        "battery_type": b_type,
        "max_charge": max_charge,
        "charge_pct": cond * 100.0,
        "has_battery": has_b,
    }


def set_battery_state(item: dict, comp_dict: dict, battery_type: str, charge_pct: float) -> None:
    if BATTERY_COMP_KEY not in comp_dict:
        comp_dict[BATTERY_COMP_KEY] = {}

    max_ch = BATTERY_CHARGES.get(battery_type, 100.0) if battery_type else 0.0
    comp_dict[BATTERY_COMP_KEY].update({
        "batteryType": battery_type,
        "maxCharge": max_ch,
        "batteryWasFavourited": False,
    })
    item["condition"] = max(0.0, min(1.0, float(charge_pct) / 100.0))
