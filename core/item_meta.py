import os
import json
from core.constants import safe_int, safe_float, safe_bool

# TODO: parse modded Assembly-CSharp / BepInEx item catalogs at runtime instead of guessing from .sv
# for now it's fine but some items might be wildly innacurate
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

# session overrides when user toggles container detection for unknown modded items
CUSTOM_CONTAINER_IDS = set()
CUSTOM_NON_CONTAINER_IDS = set()
DYNAMIC_CONTAINER_IDS = set()
_MOD_LIQUID_CAPS: dict[str, float] = {}
_INFERRED_ITEM_CAPS: dict[int, float] = {}  # keyed by id(item) so unedited stacks don't forget their guess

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
    3: "Slot 3 (Back 1)",
    4: "Slot 4 (Back 2)",
    5: "Slot 5 (Back 3)",
}

SLOT_DEFINITIONS = [
    {"label": "Slot 0 (Right Hand)", "slot": 0, "wearSlot": None},
    {"label": "Slot 1 (Left Hand)", "slot": 1, "wearSlot": None},
    {"label": "Slot 2 (Mouth)", "slot": 2, "wearSlot": None},
    {"label": "Slot 3 (Back 1)", "slot": 3, "wearSlot": None},
    {"label": "Slot 4 (Back 2)", "slot": 4, "wearSlot": None},
    {"label": "Slot 5 (Back 3)", "slot": 5, "wearSlot": None},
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
    ("Worn: Thigh Side", "thighside"),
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

# as seen in raw JSON
WATER_COMP_KEY = "WaterContainerItem, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
BATTERY_COMP_KEY = "BatteryItem, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
PAINKILLERS_COMP_KEY = "Painkillers, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
ANTIDEPRESSANTS_COMP_KEY = "Antidepressants, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
SLEEPING_PILLS_COMP_KEY = "SleepingPills, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
MINDWIPE_COMP_KEY = "MindwipeScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
EPDA_COMP_KEY = "EPdaScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
AMMO_COMP_KEY = "AmmoScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
GUN_COMP_KEY = "GunScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
PLUSH_COMP_KEY = "PlushScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
SPLINT_COMP_KEY = "SplintLimb, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
TOURNIQUET_COMP_KEY = "TourniquetScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
CHILLED_COMP_KEY = "ChilledLimb, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"

STANDARD_MANAGED_COMPONENTS = {
    WATER_COMP_KEY,
    BATTERY_COMP_KEY,
    AMMO_COMP_KEY,
    GUN_COMP_KEY,
    PLUSH_COMP_KEY,
}

# Ordered to match plushie.prefab PlushScript.possibleSprites
PLUSHIE_SPRITES = [
    "weh", "friend", "orange", "shark", "bunny", "experimentplush",
    "taco", "akitu", "robot", "moffee", "alien", "penter",
    "bot", "gort", "jimmy", "wick", "brownbunny", "ams",
    "redfox", "das", "weeb", "human", "pluh",
]

# Container.encumberanceMult from game prefabs
CONTAINER_ENCUMBRANCE_MULT = {
    "bandolier": 0.1,
    "belt": 0.4,
    "bigpack": 0.55,
    "box": 0.75,
    "brokenbag": 0.45,
    "bucketofnochicken": 0.9,
    "duffelbag": 0.55,
    "fannypack": 0.35,
    "foliagebag": 0.75,
    "gravbag": 0.0,
    "hoodie": 0.15,
    "jetpack": 0.3,
    "legpouch": 0.25,
    "materialpouch": 0.2,
    "medkit": 0.15,
    "minifleshrebuilder": 0.1,
    "nopopcorn": 0.8,
    "plasticbag": 0.5,
    "pouch": 0.35,
    "purse": 0.35,
    "slingbag": 0.6,
    "smallpack": 0.5,
    "toolbox": 0.25,
    "trashbag": 0.5,
    "traumarig": 0.3,
}

MAGAZINE_DATA = {
    "smallmagazine": {
        "ammoType": 0,
        "roundItem": "9mmround",
        "maxRounds": 17,
        "label": "9mm Pistol Mag",
    },
    "riflemagazine": {
        "ammoType": 1,
        "roundItem": "556round",
        "maxRounds": 30,
        "label": "5.56 Rifle Mag",
    },
    "boxof12gauge": {
        "ammoType": 2,
        "roundItem": "12gauge",
        "maxRounds": 16,
        "label": "12 Gauge Box",
    },
}

GUN_DATA = {
    "pistol": {
        "ammoType": 0,
        "feedType": "Mag",
        "magItem": "smallmagazine",
        "roundItem": "9mmround",
        "magCapacity": 17,
        "defaultRacked": True,
    },
    "rifle": {
        "ammoType": 1,
        "feedType": "Mag",
        "magItem": "riflemagazine",
        "roundItem": "556round",
        "magCapacity": 30,
        "defaultRacked": True,
    },
    "makeshiftrifle": {
        "ammoType": 0,
        "feedType": "Mag",
        "magItem": "smallmagazine",
        "roundItem": "9mmround",
        "magCapacity": 17,
        "defaultRacked": False, # /shrug
    },
    "shotgun": {
        "ammoType": 2,
        "feedType": "Direct",
        "magItem": None,
        "roundItem": "12gauge",
        "magCapacity": 6,
        "defaultRacked": True,
    },
}

CHAMBER_STATES = {
    0: "Live Round",
    1: "Spent Casing",
    2: "Empty Chamber",
}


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
    if not item_id:
        return False
    if item_id in CUSTOM_NON_CONTAINER_IDS:
        return False
    if item_id in CONTAINER_IDS:
        return True
    if item_id in ITEM_METADATA:
        return False
    return item_id in CUSTOM_CONTAINER_IDS or item_id in DYNAMIC_CONTAINER_IDS


def is_plushie_item(item_id: str, comp_dict: dict | None = None) -> bool:
    if item_id == "plushie":
        return True
    return bool(comp_dict and PLUSH_COMP_KEY in comp_dict)


def get_plushie_state(item: dict, comp_dict: dict | None) -> int:
    if comp_dict and PLUSH_COMP_KEY in comp_dict:
        p_data = comp_dict[PLUSH_COMP_KEY]
        if isinstance(p_data, dict):
            return safe_int(p_data.get("index"), -1, -1, len(PLUSHIE_SPRITES) - 1)
    return -1


def set_plushie_index(comp_dict: dict, index: int) -> None:
    if PLUSH_COMP_KEY not in comp_dict or not isinstance(comp_dict[PLUSH_COMP_KEY], dict):
        comp_dict[PLUSH_COMP_KEY] = {}
    comp_dict[PLUSH_COMP_KEY]["index"] = safe_int(index, -1, -1, len(PLUSHIE_SPRITES) - 1)


def is_wearable_in_slot(item_id: str, wear_slot: str, is_root: bool = False) -> bool:
    if not wear_slot:
        return False
    if item_id in ITEM_METADATA:
        return ITEM_METADATA[item_id].get("wearSlot") == wear_slot
    # modded gear isn't in ITEM_METADATA, so trust the save's wearSlot at root level
    return True


def calculate_item_weight(item: dict) -> float:
    # TODO: .sv doesn't store item stats, so modded items silently fall back to 1.0u
    item_id = str(item.get("id") or "")
    meta = get_item_meta(item_id)
    base_weight = safe_float(meta.get("weight", 1.0), 1.0, 0.0)
    scale = safe_bool(meta.get("scaleWeight", False))
    cond = safe_float(item.get("condition", 1.0), 1.0, 0.0, 1.0)
    if scale:
        # Unity uses Mathf.Lerp(0.1f, weight, condition)
        return round(0.1 + (base_weight - 0.1) * cond, 2)
    return round(base_weight, 2)


def get_container_encumbrance_mult(item: dict, comp_dict: dict | None = None) -> tuple[float, bool]:
    # returns (mult, is_known), gravbag turns weightless while powered
    item_id = str(item.get("id") or "")
    if item_id == "gravbag":
        bat_state = get_battery_state(item, comp_dict)
        has_charge = bat_state["has_battery"] and bat_state["charge_pct"] > 0.0
        return (0.0 if has_charge else 1.0), True
    if item_id in CONTAINER_ENCUMBRANCE_MULT:
        return CONTAINER_ENCUMBRANCE_MULT[item_id], True
    return 1.0, False


def calculate_total_encumbrance(data: dict) -> tuple[float, float, bool]:
    # mirrors Body.GetTotalEncumberance(), returns (effective, raw_sum, has_modded_estimates)
    items = (data or {}).get("items") or []
    item_comps = (data or {}).get("itemComponents") or []
    hierarchy = analyze_item_hierarchy(items)
    container_mults: dict[int, float] = {}
    has_estimated = False

    for node in hierarchy:
        idx = node["index"]
        item = items[idx]
        if str(item.get("id") or "") not in ITEM_METADATA:
            has_estimated = True
        if node["is_container"]:
            comp = item_comps[idx] if idx < len(item_comps) else {}
            mult, known = get_container_encumbrance_mult(item, comp)
            container_mults[idx] = mult
            if not known and any(child["parent_idx"] == idx for child in hierarchy):
                has_estimated = True

    effective = 0.0
    raw_sum = 0.0
    for node in hierarchy:
        weight = node["weight"]
        raw_sum += weight
        parent_idx = node.get("parent_idx")
        if parent_idx is not None and parent_idx in container_mults:
            effective += weight * container_mults[parent_idx]
        else:
            effective += weight
    return round(effective, 2), round(raw_sum, 2), has_estimated


def calculate_max_encumbrance(data: dict) -> float:
    # ported from Body.cs maxEncumberance calculation
    body = data.get("body") or {}
    skills = body.get("skills") or {}
    str_val = safe_int(skills.get("STR"), 10, 0, 999)
    res_val = safe_int(skills.get("RES"), 10, 0, 999)
    weight_offset = safe_float(body.get("weightOffset"), 0.0)
    sickness = safe_float(body.get("sicknessAmount"), 0.0, 0.0)
    hunger = safe_float(body.get("hunger"), 100.0, 0.0)
    thirst = safe_float(body.get("thirst"), 100.0, 0.0)

    enc_cap = 1.0
    for entry in data.get("runSettings") or []:
        if isinstance(entry, dict) and entry.get("Item1") == "encumbrancecap":
            enc_cap = safe_float(entry.get("Item2"), 1.0, 0.01, 100.0)
            break

    base = (
        11.0
        + max(-60.0, min(0.0, weight_offset + 15.0)) * 0.1
        - sickness * 0.025
        + (1.5 if hunger > 100.0 else 0.0)
        - (1.5 if hunger < 40.0 else 0.0)
        - (1.0 if thirst < 40.0 else 0.0)
        + min((str_val - 10) * 0.5, (res_val - 10) * 0.5)
    ) * enc_cap
    return round(max(0.1, base), 2)


def analyze_item_hierarchy(items: list[dict]) -> list[dict]:
    results = []
    root_slots = {}
    root_wears = {}

    slot_counts = {}
    wear_counts = {}
    for it in items:
        s = safe_int(it.get("slot", -1), -1)
        w = it.get("wearSlot")
        if s >= 0:
            slot_counts[s] = slot_counts.get(s, 0) + 1
        elif w:
            wear_counts[w] = wear_counts.get(w, 0) + 1

    DYNAMIC_CONTAINER_IDS.clear()

    for i, it in enumerate(items):
        item_id = str(it.get("id") or "")
        slot = safe_int(it.get("slot", -1), -1)
        wear = it.get("wearSlot")

        is_cont = is_storage_container(item_id)
        if slot >= 0 and slot not in root_slots and slot_counts.get(slot, 0) > 1:
            if item_id not in CUSTOM_NON_CONTAINER_IDS and (item_id not in ITEM_METADATA or item_id in CONTAINER_IDS):
                is_cont = True
                DYNAMIC_CONTAINER_IDS.add(item_id)
        elif wear and wear not in root_wears and wear_counts.get(wear, 0) > 1:
            if item_id not in CUSTOM_NON_CONTAINER_IDS and (item_id not in ITEM_METADATA or item_id in CONTAINER_IDS):
                is_cont = True
                DYNAMIC_CONTAINER_IDS.add(item_id)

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
                    loc_label = f"[ORPHAN] {slot_name} (held item is not a container)"
                    is_orphan = True
        elif wear:
            if wear in root_wears:
                p_idx, p_name, p_is_cont = root_wears[wear]
                if p_is_cont:
                    loc_label = f"Inside {p_name} ({wear})"
                    parent_idx = p_idx
                    parent_name = p_name
                    depth = 1
                else:
                    loc_label = f"[ORPHAN] Missing container ({wear})"
                    is_orphan = True
            else:
                is_wearable_here = is_wearable_in_slot(item_id, wear, is_root=True)
                if is_wearable_here:
                    root_wears[wear] = (i, item_id, is_cont)
                    loc_label = f"Worn ({wear})"
                else:
                    loc_label = f"[ORPHAN] Invalid wearable ({wear})"
                    is_orphan = True
        else:
            loc_label = "[ORPHAN] Unassigned (no slot or wear slot)"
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


def get_available_destinations(items: list[dict], item_id: str | None = None, self_idx: int | None = None) -> list[dict]:
    destinations = [
        {"label": s["label"], "slot": s["slot"], "wearSlot": None}
        for s in SLOT_DEFINITIONS
    ]

    hierarchy = analyze_item_hierarchy(items)
    for node in hierarchy:
        if node["is_container"] and not node["is_orphan"]:
            idx = node["index"]
            if self_idx is not None and idx == self_idx:
                continue
            name = node["item_id"]
            slot = node["slot"]
            wear = node["wearSlot"]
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

    known_wears = set()
    for lbl, wear_slot in WEAR_SLOT_DEFINITIONS:
        known_wears.add(wear_slot)
        if item_id is None or is_wearable_in_slot(item_id, wear_slot, is_root=True):
            destinations.append({"label": lbl, "slot": -1, "wearSlot": wear_slot})

    for item in items:
        wear = item.get("wearSlot")
        if wear and wear not in known_wears:
            known_wears.add(wear)
            if item_id is None or is_wearable_in_slot(item_id, wear, is_root=True):
                destinations.append({"label": f"Worn: {wear.capitalize()}", "slot": -1, "wearSlot": wear})

    return destinations


def get_liquid_state(item: dict, comp_dict: dict | None) -> dict:
    item_id = item.get("id", "")
    meta = get_item_meta(item_id)
    has_known_cap = "capacity" in meta
    capacity = float(meta.get("capacity", 100.0)) if has_known_cap else 0.0
    default_contents = meta.get("defaultContents", [])
    if not default_contents and has_known_cap:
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
    if not has_known_cap:
        cond = safe_float(item.get("condition"), 0.0, 0.0, 1.0)
        if total_amt > 0.0 and 0.001 < cond < 0.999:
            inferred = round(total_amt / cond, 1)
            capacity = max(inferred, total_amt)
            _INFERRED_ITEM_CAPS[id(item)] = capacity
            if item_id:
                _MOD_LIQUID_CAPS[item_id] = max(_MOD_LIQUID_CAPS.get(item_id, 0.0), capacity)
        elif id(item) in _INFERRED_ITEM_CAPS:
            capacity = max(_INFERRED_ITEM_CAPS[id(item)], total_amt)
        elif item_id and item_id in _MOD_LIQUID_CAPS:
            capacity = max(_MOD_LIQUID_CAPS[item_id], total_amt)
        elif total_amt > 0.0 and cond >= 0.999:
            capacity = total_amt
            _INFERRED_ITEM_CAPS[id(item)] = capacity
        else:
            capacity = total_amt

    return {
        "is_liquid": True,
        "capacity": capacity,
        "stack": stack,
        "total_amount": total_amt,
        "is_empty": total_amt <= 0.0,
        "default_contents": default_contents,
    }


def set_liquid_stack(item: dict, comp_dict: dict, stack: list[dict]) -> None:
    item_id = str(item.get("id") or "")
    meta = get_item_meta(item_id)
    prev_cap = float(meta["capacity"]) if "capacity" in meta else get_liquid_state(item, comp_dict)["capacity"]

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
    if prev_cap > 0.0:
        cap = max(prev_cap, total)
        _INFERRED_ITEM_CAPS[id(item)] = cap
        # TODO: syncing condition from guessed capacity means emptying/refilling modded canteens drifts condition
        item["condition"] = max(0.0, min(1.0, total / cap))
    else:
        item["condition"] = 1.0 if total > 0.0 else 0.0


def refill_liquid(item: dict, comp_dict: dict, preserve_contents: bool = False) -> None:
    item_id = item.get("id", "")
    meta = get_item_meta(item_id)
    if preserve_contents:
        liq_state = get_liquid_state(item, comp_dict)
        stack = liq_state["stack"]
        total = liq_state["total_amount"]
        cap = float(meta["capacity"]) if "capacity" in meta else (liq_state["capacity"] or 100.0)
        if stack and total > 0.0:
            # keep custom liquids (e.g. blood inside a saline bag) instead of overwriting back to prefab defaults
            if cap > total:
                scale = cap / total
                scaled = [{"liquidId": s["liquidId"], "amount": round(s["amount"] * scale, 2)} for s in stack]
                diff = round(cap - sum(s["amount"] for s in scaled), 2)
                if scaled:
                    scaled[0]["amount"] = max(0.0, round(scaled[0]["amount"] + diff, 2))
                set_liquid_stack(item, comp_dict, scaled)
            else:
                set_liquid_stack(item, comp_dict, stack)
            return

    def_contents = meta.get("defaultContents", [])
    if not def_contents:
        liq_state = get_liquid_state(item, comp_dict)
        # TODO: fallback 100ml cap when empty/modded (game prefabs vary wildly)
        cap = float(meta["capacity"]) if "capacity" in meta else (liq_state["capacity"] or 100.0)
        if "capacity" not in meta and liq_state["stack"]:
            stack = [dict(s) for s in liq_state["stack"]]
            rem = max(0.0, cap - sum(s["amount"] for s in stack))
            stack[0]["amount"] += rem
            def_contents = stack
        else:
            def_liq = meta.get("defaultLiquid", "water")
            def_contents = [{"liquidId": def_liq, "amount": cap}]
    set_liquid_stack(item, comp_dict, def_contents)


def default_battery_for_item(item_id: str) -> str:
    if item_id in BATTERY_CHARGES:
        return item_id
    if item_id == "gravbag":
        return "largebattery"
    meta = get_item_meta(item_id)
    if meta.get("defaultBattery"):
        return str(meta["defaultBattery"])
    return "mediumbattery"


def get_battery_state(item: dict, comp_dict: dict | None) -> dict:
    item_id = item.get("id", "")
    if not is_battery_item(item_id, comp_dict):
        return {"is_battery": False, "battery_type": "", "max_charge": 0.0, "charge_pct": 0.0, "has_battery": False}

    bat_type = default_battery_for_item(item_id)
    max_charge = BATTERY_CHARGES.get(bat_type, 100.0)

    if comp_dict and BATTERY_COMP_KEY in comp_dict and isinstance(comp_dict[BATTERY_COMP_KEY], dict):
        bat_data = comp_dict[BATTERY_COMP_KEY]
        if "batteryType" in bat_data:
            bat_type = str(bat_data.get("batteryType") or "")
        fallback_max = BATTERY_CHARGES.get(bat_type, 100.0) if bat_type else 0.0
        max_charge = safe_float(bat_data.get("maxCharge", fallback_max), fallback_max, 0.0)

    cond = safe_float(item.get("condition", 1.0), 1.0, 0.0, 1.0)
    has_battery = bool(bat_type)
    return {
        "is_battery": True,
        "battery_type": bat_type,
        "max_charge": max_charge,
        "charge_pct": cond * 100.0,
        "has_battery": has_battery,
    }


def set_battery_state(
    item: dict,
    comp_dict: dict,
    battery_type: str,
    charge_pct: float,
    max_charge: float | None = None,
) -> None:
    if BATTERY_COMP_KEY not in comp_dict or not isinstance(comp_dict[BATTERY_COMP_KEY], dict):
        comp_dict[BATTERY_COMP_KEY] = {}

    bat_type = (battery_type or "").strip()
    existing_max = comp_dict[BATTERY_COMP_KEY].get("maxCharge")
    if max_charge is not None:
        max_ch = safe_float(max_charge, 100.0, 0.0)
    elif not bat_type:
        max_ch = 0.0
    elif bat_type in BATTERY_CHARGES:
        max_ch = BATTERY_CHARGES[bat_type]
    else:
        # preserve modded battery's stored capacity if it's already in the save
        max_ch = safe_float(existing_max, 100.0, 0.0) if existing_max is not None else 100.0

    comp_dict[BATTERY_COMP_KEY].update({
        "batteryType": bat_type,
        "maxCharge": max_ch,
        "batteryWasFavourited": False,
    })
    item["condition"] = max(0.0, min(1.0, float(charge_pct) / 100.0))


def is_magazine_item(item_id: str, comp_dict: dict | None = None) -> bool:
    if item_id in MAGAZINE_DATA:
        return True
    if comp_dict and AMMO_COMP_KEY in comp_dict:
        return True
    return False


def is_gun_item(item_id: str, comp_dict: dict | None = None) -> bool:
    if item_id in GUN_DATA:
        return True
    if comp_dict and GUN_COMP_KEY in comp_dict:
        return True
    return False


def get_magazine_state(item: dict, comp_dict: dict | None) -> dict:
    item_id = item.get("id", "")
    if not is_magazine_item(item_id, comp_dict):
        return {"is_mag": False, "rounds": 0, "max_rounds": 0, "round_item": "", "label": ""}

    m_info = MAGAZINE_DATA.get(item_id, {"maxRounds": 30, "roundItem": "round", "label": item_id})
    max_r = m_info["maxRounds"]
    rounds = max_r

    if comp_dict and AMMO_COMP_KEY in comp_dict:
        a_data = comp_dict[AMMO_COMP_KEY]
        max_r = safe_int(a_data.get("maxRounds", max_r), max_r, 0)
        rounds = safe_int(a_data.get("rounds", max_r), max_r, 0)

    return {
        "is_mag": True,
        "rounds": rounds,
        "max_rounds": max_r,
        "round_item": m_info["roundItem"],
        "label": m_info.get("label", item_id),
    }


def set_magazine_state(item: dict, comp_dict: dict, rounds: int, max_rounds: int | None = None) -> None:
    item_id = item.get("id", "")
    m_info = MAGAZINE_DATA.get(item_id, {"maxRounds": 30})
    if max_rounds is None:
        max_rounds = m_info["maxRounds"]
    max_rounds = safe_int(max_rounds, 30, 0)
    rounds = safe_int(rounds, 0, 0, max_rounds)
    if AMMO_COMP_KEY not in comp_dict:
        comp_dict[AMMO_COMP_KEY] = {}
    comp_dict[AMMO_COMP_KEY].update({
        "maxRounds": max_rounds,
        "rounds": rounds,
    })


def refill_magazine(item: dict, comp_dict: dict) -> None:
    state = get_magazine_state(item, comp_dict)
    set_magazine_state(item, comp_dict, rounds=state["max_rounds"], max_rounds=state["max_rounds"])


def get_gun_state(item: dict, comp_dict: dict | None) -> dict:
    item_id = item.get("id", "")
    if not is_gun_item(item_id, comp_dict):
        return {
            "is_gun": False,
            "has_mag": False,
            "rounds_in_mag": 0,
            "mag_capacity": 0,
            "feed_type": "Direct",
            "round_in_chamber": 2,
            "safe": False,
            "racked": True,
            "round_item": "",
            "mag_item": None,
        }

    g_info = GUN_DATA.get(item_id, {
        "feedType": "Mag",
        "magCapacity": 30,
        "defaultRacked": True,
        "roundItem": "round",
        "magItem": "mag",
    })
    feed_type = g_info["feedType"]
    has_mag = (feed_type == "Mag")
    rounds_in_mag = g_info["magCapacity"]
    mag_capacity = g_info["magCapacity"]
    round_in_chamber = 0
    safe = False
    racked = g_info.get("defaultRacked", True)

    if comp_dict and GUN_COMP_KEY in comp_dict:
        g_data = comp_dict[GUN_COMP_KEY]
        has_mag = safe_bool(g_data.get("hasMag", has_mag), has_mag)
        rounds_in_mag = safe_int(g_data.get("roundsInMag", rounds_in_mag), rounds_in_mag, 0)
        mag_capacity = safe_int(g_data.get("magCapacity", mag_capacity), mag_capacity, 0)
        round_in_chamber = safe_int(g_data.get("roundInChamber", round_in_chamber), round_in_chamber, 0, 2)
        safe = safe_bool(g_data.get("safe", safe), safe)
        racked = safe_bool(g_data.get("racked", racked), racked)

    return {
        "is_gun": True,
        "feed_type": feed_type,
        "has_mag": has_mag,
        "rounds_in_mag": rounds_in_mag,
        "mag_capacity": mag_capacity,
        "round_in_chamber": round_in_chamber,
        "safe": safe,
        "racked": racked,
        "round_item": g_info.get("roundItem", ""),
        "mag_item": g_info.get("magItem"),
    }


def set_gun_state(
    item: dict,
    comp_dict: dict,
    has_mag: bool,
    rounds_in_mag: int,
    round_in_chamber: int = 0,
    safe: bool = False,
    racked: bool = True,
    mag_capacity: int | None = None,
) -> None:
    item_id = item.get("id", "")
    g_info = GUN_DATA.get(item_id, {"magCapacity": 30})
    if mag_capacity is None:
        mag_capacity = g_info.get("magCapacity", 30)
    mag_capacity = safe_int(mag_capacity, 30, 0)
    rounds_in_mag = safe_int(rounds_in_mag, 0, 0, mag_capacity)
    if GUN_COMP_KEY not in comp_dict:
        comp_dict[GUN_COMP_KEY] = {
            "lastRacked": safe_bool(racked, True),
            "triggerPressed": False,
            "firingPinStruck": False,
        }
    comp_dict[GUN_COMP_KEY].update({
        "hasMag": safe_bool(has_mag),
        "roundsInMag": rounds_in_mag,
        "magCapacity": mag_capacity,
        "roundInChamber": safe_int(round_in_chamber, 0, 0, 2),
        "safe": safe_bool(safe),
        "racked": safe_bool(racked, True),
    })


def refill_gun(item: dict, comp_dict: dict) -> None:
    gun_state = get_gun_state(item, comp_dict)
    has_mag = (gun_state["feed_type"] == "Mag")
    set_gun_state(
        item,
        comp_dict,
        has_mag=has_mag,
        rounds_in_mag=gun_state["mag_capacity"],
        round_in_chamber=0,
        safe=False,
        racked=True,
    )
    item["condition"] = 1.0
