import pytest
from core.item_meta import (
    analyze_item_hierarchy,
    get_container_children,
    get_orphaned_indices,
    get_available_destinations,
    get_liquid_state,
    set_liquid_stack,
    refill_liquid,
    get_battery_state,
    set_battery_state,
    calculate_item_weight,
    get_item_meta,
    is_liquid_container,
    is_battery_item,
    WEAR_SLOT_DEFINITIONS,
)
from core.modifier import (
    add_item,
    repair_all_items,
    clear_toxins_and_rads,
    set_limb_prosthetic,
    apply_prosthetic_to_limb,
    set_limb_dismembered,
    get_limb_splint,
    set_limb_splint,
    heal_limbs,
)


def test_combatpen_multi_liquid():
    assert is_liquid_container("combatpen") is True
    meta = get_item_meta("combatpen")
    assert meta.get("capacity") == 100.0
    assert len(meta.get("defaultContents", [])) == 3

    item = {"id": "combatpen", "condition": 1.0}
    comp = {}

    # refill
    refill_liquid(item, comp)
    state = get_liquid_state(item, comp)
    assert len(state["stack"]) == 3
    assert state["total_amount"] == 100.0
    assert state["stack"][0]["liquidId"] == "highgradestimulant"
    assert state["stack"][1]["liquidId"] == "epinephrine"
    assert state["stack"][2]["liquidId"] == "oxyline"


def test_gravbag_battery():
    assert is_battery_item("gravbag") is True
    item = {"id": "gravbag", "condition": 1.0}
    comp = {}

    bstate = get_battery_state(item, comp)
    assert bstate["is_battery"] is True
    assert bstate["battery_type"] == "largebattery"
    assert bstate["charge_pct"] == 100.0

    # drain battery
    set_battery_state(item, comp, "largebattery", 0.0)
    assert item["condition"] == 0.0
    bstate = get_battery_state(item, comp)
    assert bstate["charge_pct"] == 0.0


def test_item_weights_and_scaling():
    # combatpen has base weight 0.15 and scaleWeightWithCondition = True
    item_full = {"id": "combatpen", "condition": 1.0}
    assert calculate_item_weight(item_full) == 0.15

    item_empty = {"id": "combatpen", "condition": 0.0}
    assert calculate_item_weight(item_empty) == 0.1


def test_prosthetics():
    limb = {
        "dismembered": True,
        "bleedAmount": 15.0,
        "skinHealth": 0.0,
        "muscleHealth": 0.0,
        "prostheticInfo": {"hasProsthetic": False, "itemId": ""},
    }
    set_limb_prosthetic(limb, "steelprosthesis")
    assert limb["prostheticInfo"]["hasProsthetic"] is True
    assert limb["prostheticInfo"]["itemId"] == "steelprosthesis"
    assert limb["prostheticInfo"]["destroyItem"] == "scrapmetal"
    assert limb["dismembered"] is False
    assert limb["bleedAmount"] == 0.0
    assert limb["skinHealth"] == 100.0
    assert limb["muscleHealth"] == 100.0

    # Trunk/head (0, 1, 2) cannot receive prosthetics or dismemberment; forearm converts full chain
    limbs = [{"dismembered": False, "prostheticInfo": {"hasProsthetic": False, "itemId": ""}} for _ in range(15)]
    assert apply_prosthetic_to_limb(limbs, 0, "peo") == []
    assert limbs[0]["prostheticInfo"]["hasProsthetic"] is False
    assert set_limb_dismembered(limbs, 0, True) == []
    assert limbs[0]["dismembered"] is False

    affected = apply_prosthetic_to_limb(limbs, 7, "peo")
    assert affected == [6, 7, 8]
    for i in (6, 7, 8):
        assert limbs[i]["prostheticInfo"]["itemId"] == "peo"
        assert limbs[i]["prostheticInfo"]["destroyItem"] == "titaniumsheet"
        assert limbs[i]["prostheticInfo"]["maxHoles"] == 20


def test_limb_splint_component():
    from core.item_meta import SPLINT_COMP_KEY
    data = {
        "limbs": [{"broken": True} for _ in range(15)],
        "limbComponents": [],
    }
    # Head (0) and Thorax (1) cannot take SplintLimb
    set_limb_splint(data, 0, "splint", 0.9)
    set_limb_splint(data, 1, "carcasssplint", 0.9)
    assert get_limb_splint(data, 0) == ("", 1.0)
    assert get_limb_splint(data, 1) == ("", 1.0)

    # Carcass splint vs regular splint sets exact SplintLimb fields
    set_limb_splint(data, 4, "carcasssplint", 0.75)
    assert get_limb_splint(data, 4) == ("carcasssplint", 0.75)
    comp = data["limbComponents"][4][SPLINT_COMP_KEY]
    assert comp == {"condition": 0.75, "conditionLossMinute": 0.036, "item": "carcasssplint"}

    set_limb_splint(data, 4, "splint", 0.5)
    assert data["limbComponents"][4][SPLINT_COMP_KEY]["conditionLossMinute"] == 0.015
    assert data["limbComponents"][4][SPLINT_COMP_KEY]["item"] == "splint"

    heal_limbs(data)
    assert get_limb_splint(data, 4) == ("", 1.0)
    assert SPLINT_COMP_KEY not in data["limbComponents"][4]


def test_clear_toxins_and_rads():
    data = {
        "body": {
            "venomTotal": 50.0,
            "venomCurrent": 40.0,
            "radiationSickness": 80.0,
            "sicknessAmount": 20.0,
        },
        "bodyComponents": {
            "Painkillers, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {
                "opiateAmount": 60.0,
                "opiateTolerance": 10.0,
            }
        },
    }
    clear_toxins_and_rads(data)
    assert data["body"]["venomTotal"] == 0.0
    assert data["body"]["radiationSickness"] == 0.0
    pk = data["bodyComponents"]["Painkillers, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"]
    assert pk["opiateAmount"] == 0.0


def test_all_six_inventory_slots_and_wear_slots():
    # empty inventory should list all 6 slots and 19 wear slots
    dests = get_available_destinations([])
    slot_dests = [d for d in dests if d["slot"] >= 0]
    assert len(slot_dests) == 6
    assert [d["slot"] for d in slot_dests] == [0, 1, 2, 3, 4, 5]
    assert slot_dests[0]["label"] == "Slot 0 (Right Hand)"
    assert slot_dests[3]["label"] == "Slot 3 (Back 1)"
    assert slot_dests[4]["label"] == "Slot 4 (Back 2)"
    assert slot_dests[5]["label"] == "Slot 5 (Back 3)"

    wear_dests = [d for d in dests if d["wearSlot"] is not None]
    assert len(wear_dests) == len(WEAR_SLOT_DEFINITIONS)
    assert any(d["wearSlot"] == "thighside" for d in wear_dests)


def test_slots_3_4_5_container_hierarchy():
    items = [
        {"id": "gravbag", "condition": 1.0, "slot": 3, "wearSlot": None},
        {"id": "smallbattery", "condition": 1.0, "slot": 3, "wearSlot": None},
        {"id": "trashbag", "condition": 1.0, "slot": 5, "wearSlot": None},
        {"id": "sickle", "condition": 1.0, "slot": 5, "wearSlot": None},
    ]
    hierarchy = analyze_item_hierarchy(items)
    assert len(hierarchy) == 4
    assert hierarchy[0]["location_label"] == "Held (Slot 3 (Back 1))"
    assert hierarchy[1]["location_label"] == "Inside gravbag (Slot 3 (Back 1))"
    assert hierarchy[1]["depth"] == 1
    assert hierarchy[1]["parent_idx"] == 0

    assert hierarchy[2]["location_label"] == "Held (Slot 5 (Back 3))"
    assert hierarchy[3]["location_label"] == "Inside trashbag (Slot 5 (Back 3))"
    assert hierarchy[3]["depth"] == 1
    assert hierarchy[3]["parent_idx"] == 2


def test_magazine_and_rifle_mag():
    from core.item_meta import (
        is_magazine_item,
        get_magazine_state,
        set_magazine_state,
        refill_magazine,
    )

    assert is_magazine_item("riflemagazine") is True
    assert is_magazine_item("smallmagazine") is True
    assert is_magazine_item("boxof12gauge") is True
    assert is_magazine_item("splint") is False

    item = {"id": "riflemagazine", "condition": 1.0}
    comp = {}
    mstate = get_magazine_state(item, comp)
    assert mstate["is_mag"] is True
    assert mstate["max_rounds"] == 30
    assert mstate["rounds"] == 30
    assert mstate["round_item"] == "556round"

    # set partial rounds
    set_magazine_state(item, comp, rounds=15)
    mstate = get_magazine_state(item, comp)
    assert mstate["rounds"] == 15

    # empty
    set_magazine_state(item, comp, rounds=0)
    assert get_magazine_state(item, comp)["rounds"] == 0

    # refill
    refill_magazine(item, comp)
    assert get_magazine_state(item, comp)["rounds"] == 30


def test_weapon_has_mag_and_chamber():
    from core.item_meta import (
        is_gun_item,
        get_gun_state,
        set_gun_state,
        refill_gun,
    )

    assert is_gun_item("rifle") is True
    assert is_gun_item("pistol") is True
    assert is_gun_item("shotgun") is True
    assert is_gun_item("makeshiftrifle") is True
    assert is_gun_item("sickle") is False

    # rifle defaults to loaded mag (30 rounds) and live chamber
    r_item = {"id": "rifle", "condition": 0.8}
    r_comp = {}
    gstate = get_gun_state(r_item, r_comp)
    assert gstate["is_gun"] is True
    assert gstate["has_mag"] is True
    assert gstate["rounds_in_mag"] == 30
    assert gstate["mag_capacity"] == 30
    assert gstate["round_in_chamber"] == 0  # 0: Live Round
    assert gstate["racked"] is True
    assert gstate["safe"] is False

    # eject mag
    set_gun_state(r_item, r_comp, has_mag=False, rounds_in_mag=0, round_in_chamber=1)
    gstate = get_gun_state(r_item, r_comp)
    assert gstate["has_mag"] is False
    assert gstate["rounds_in_mag"] == 0
    assert gstate["round_in_chamber"] == 1  # 1: Spent Casing

    # refill weapon
    refill_gun(r_item, r_comp)
    gstate = get_gun_state(r_item, r_comp)
    assert gstate["has_mag"] is True
    assert gstate["rounds_in_mag"] == 30
    assert gstate["round_in_chamber"] == 0
    assert r_item["condition"] == 1.0


def test_repair_all_restores_guns_and_mags():
    data = {
        "items": [
            {"id": "riflemagazine", "condition": 0.5, "slot": 0, "wearSlot": None},
            {"id": "rifle", "condition": 0.4, "slot": 1, "wearSlot": None},
            {"id": "shotgun", "condition": 0.2, "slot": 2, "wearSlot": None},
        ],
        "itemComponents": [
            {"AmmoScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {"rounds": 5, "maxRounds": 30}},
            {"GunScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {"hasMag": False, "roundsInMag": 0, "magCapacity": 30, "roundInChamber": 2}},
            {"GunScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {"hasMag": False, "roundsInMag": 1, "magCapacity": 6, "roundInChamber": 2}},
        ],
    }
    repair_all_items(data)

    from core.item_meta import get_magazine_state, get_gun_state

    # magazine is now full
    mstate = get_magazine_state(data["items"][0], data["itemComponents"][0])
    assert mstate["rounds"] == 30

    # rifle has mag loaded, 30 rounds, and chambered live round
    rstate = get_gun_state(data["items"][1], data["itemComponents"][1])
    assert rstate["has_mag"] is True
    assert rstate["rounds_in_mag"] == 30
    assert rstate["round_in_chamber"] == 0
    assert data["items"][1]["condition"] == 1.0

    # shotgun has full tube (6 rounds) and live round in chamber
    sstate = get_gun_state(data["items"][2], data["itemComponents"][2])
    assert sstate["rounds_in_mag"] == 6
    assert sstate["round_in_chamber"] == 0
    assert data["items"][2]["condition"] == 1.0


def test_modded_container_and_wearable_detection():
    from core.item_meta import (
        is_storage_container,
        is_wearable_in_slot,
        analyze_item_hierarchy,
        get_available_destinations,
        CONTAINER_IDS,
        DYNAMIC_CONTAINER_IDS,
    )

    # CONTAINER_IDS must be strictly vanilla (no modded container hardcoding)
    assert "demonicpurse" not in CONTAINER_IDS
    assert "wallet" not in CONTAINER_IDS
    assert "tacticalmaterialpouch" not in CONTAINER_IDS
    assert "bigpack" in CONTAINER_IDS
    assert "fannypack" in CONTAINER_IDS

    # Vanilla non-containers
    assert is_storage_container("chestdrain") is False
    assert is_storage_container("icepack") is False

    # Modded wearables in root slots
    assert is_wearable_in_slot("demoniclimbwraps", "wraps", is_root=True) is True
    assert is_wearable_in_slot("pockettreasurechest", "thighside", is_root=True) is True

    # Hierarchy test with modded containers (structural semantic detection)
    items = [
        {"id": "demonicpurse", "slot": 4, "wearSlot": None},
        {"id": "bandage", "slot": 4, "wearSlot": None},
        {"id": "tacticalmaterialpouch", "slot": -1, "wearSlot": "thighback"},
        {"id": "metalscrap", "slot": -1, "wearSlot": "thighback"},
        {"id": "customwearable", "slot": -1, "wearSlot": "customslot"},
        {"id": "coin", "slot": -1, "wearSlot": "customslot"},
    ]
    hierarchy = analyze_item_hierarchy(items)
    assert len(hierarchy) == 6
    assert not any(h["is_orphan"] for h in hierarchy)
    assert hierarchy[0]["location_label"] == "Held (Slot 4 (Back 2))"
    assert hierarchy[1]["location_label"] == "Inside demonicpurse (Slot 4 (Back 2))"
    assert hierarchy[2]["location_label"] == "Worn (thighback)"
    assert hierarchy[3]["location_label"] == "Inside tacticalmaterialpouch (thighback)"
    assert hierarchy[4]["location_label"] == "Worn (customslot)"
    assert hierarchy[5]["location_label"] == "Inside customwearable (customslot)"

    # Dynamic container discovery populated from save hierarchy
    assert "demonicpurse" in DYNAMIC_CONTAINER_IDS
    assert "tacticalmaterialpouch" in DYNAMIC_CONTAINER_IDS
    assert "customwearable" in DYNAMIC_CONTAINER_IDS

    # Available destinations should include modded containers and dynamic wear slots
    dests = get_available_destinations(items)
    dest_labels = [d["label"] for d in dests]
    assert "Inside demonicpurse (Slot 4 (Back 2))" in dest_labels
    assert "Inside tacticalmaterialpouch (Worn: thighback)" in dest_labels
    assert "Worn: Customslot" in dest_labels

    # Vanilla non-container with trailing items should NOT become container (regression check)
    items_bad = [
        {"id": "chestdrain", "slot": -1, "wearSlot": "torsofront"},
        {"id": "tweezers", "slot": -1, "wearSlot": "torsofront"},
    ]
    h_bad = analyze_item_hierarchy(items_bad)
    assert h_bad[0]["is_orphan"] is True
    assert h_bad[1]["is_orphan"] is True


def test_custom_container_override():
    from core.item_meta import (
        is_storage_container,
        CUSTOM_CONTAINER_IDS,
        CUSTOM_NON_CONTAINER_IDS,
    )

    try:
        assert is_storage_container("magicbox") is False
        CUSTOM_CONTAINER_IDS.add("magicbox")
        assert is_storage_container("magicbox") is True

        # Non-container override suppresses even vanilla container names
        CUSTOM_NON_CONTAINER_IDS.add("bigpack")
        assert is_storage_container("bigpack") is False
    finally:
        CUSTOM_CONTAINER_IDS.discard("magicbox")
        CUSTOM_NON_CONTAINER_IDS.discard("bigpack")


def test_slot_1_modded_save_no_orphans():
    import os
    from core import load_sv
    from core.item_meta import analyze_item_hierarchy

    slot_path = r"C:\Users\carlo\Downloads\slot_1.sv"
    if not os.path.isfile(slot_path):
        return

    data = load_sv(slot_path)
    items = data.get("items", [])
    hierarchy = analyze_item_hierarchy(items)
    orphans = [h for h in hierarchy if h["is_orphan"]]
    assert len(orphans) == 0


def test_type_safety_helpers():
    from core.constants import INT32_MAX, INT32_MIN, safe_int, safe_float, safe_bool, parse_dynamic_value

    assert safe_int(None, 5) == 5
    assert safe_int("42") == 42
    assert safe_int(10**15) == INT32_MAX
    assert safe_int(-(10**15)) == INT32_MIN
    assert safe_int(float("nan"), 7) == 7

    assert safe_float(None, 1.5) == 1.5
    assert safe_float(float("inf"), 2.0) == 2.0
    assert safe_float(150.0, 0.0, 0.0, 100.0) == 100.0

    assert safe_bool(None, True) is True
    assert safe_bool("yes") is True
    assert safe_bool("false") is False

    # Preserves previous value's type when editing custom fields
    assert parse_dynamic_value("12", 5.0) == 12.0
    assert isinstance(parse_dynamic_value("12", 5.0), float)
    assert parse_dynamic_value("99", 1) == 99
    assert isinstance(parse_dynamic_value("99", 1), int)
    assert parse_dynamic_value("true", False) is True


def test_normalize_item_indices_and_free_slot():
    from core.modifier import normalize_item_indices, add_item, find_free_slot

    data = {
        "items": [
            {"id": "bigpack", "condition": 1.0, "slot": -1, "wearSlot": "back"},
            {"id": "splint", "condition": 1.0, "slot": 2, "wearSlot": None},
            {"id": "bandage", "condition": 1.0, "slot": -1, "wearSlot": "back"},
            {"id": "sickle", "condition": 1.0, "slot": 0, "wearSlot": None},
        ],
        "itemComponents": [{"tag": "bp"}, {"tag": "sp"}, {"tag": "bd"}, {"tag": "sk"}],
    }
    assert find_free_slot(data["items"]) == 1
    normalize_item_indices(data)
    # Canonical order: Slot 0 (sickle), Slot 2 (splint), Worn back (bigpack > bandage inside it)
    assert [it["id"] for it in data["items"]] == ["sickle", "splint", "bigpack", "bandage"]
    assert [c["tag"] for c in data["itemComponents"]] == ["sk", "sp", "bp", "bd"]

    # Adding an item to slot 1 inserts between slot 0 and slot 2 instead of at the end
    add_item(data, "gravbag", condition=1.0, slot=1, wear_slot=None)
    assert [it["id"] for it in data["items"]] == ["sickle", "gravbag", "splint", "bigpack", "bandage"]


def test_encumbrance_reduction_and_modded_liquid_capacity():
    from core.item_meta import calculate_total_encumbrance, get_liquid_state, WATER_COMP_KEY

    # Medkit (1.2 u) holding a splint (1.0 u) at 0.15x container multiplier
    data = {
        "items": [
            {"id": "medkit", "condition": 1.0, "slot": 0, "wearSlot": None},
            {"id": "splint", "condition": 1.0, "slot": 0, "wearSlot": None},
        ],
        "itemComponents": [{}, {}],
    }
    eff, raw, est = calculate_total_encumbrance(data)
    assert est is False
    assert raw == 2.2
    assert eff == round(1.2 + 1.0 * 0.15, 2)

    # Modded liquid container infers capacity from total / condition
    mod_item = {"id": "bloodlustcanteen", "condition": 0.83, "slot": -1, "wearSlot": "thighback"}
    mod_comp = {WATER_COMP_KEY: {"stack": [{"liquidId": "saline", "amount": 8300.0}]}}
    lstate = get_liquid_state(mod_item, mod_comp)
    assert lstate["capacity"] == 10000.0
    assert lstate["total_amount"] == 8300.0

    # Editing liquids preserves inferred 10000 ml capacity and updates condition proportionally
    from core.item_meta import set_liquid_stack
    set_liquid_stack(mod_item, mod_comp, [{"liquidId": "saline", "amount": 5000.0}])
    assert round(mod_item["condition"], 4) == 0.5
    assert get_liquid_state(mod_item, mod_comp)["capacity"] == 10000.0


def test_modded_batteries_and_stump_prosthetics():
    from core.item_meta import BATTERY_COMP_KEY, get_battery_state, set_battery_state
    from core.modifier import apply_prosthetic_to_stump, repair_all_items

    # Loose small/large batteries default to their own size, not mediumbattery
    assert get_battery_state({"id": "smallbattery", "condition": 1.0}, {})["battery_type"] == "smallbattery"
    assert get_battery_state({"id": "largebattery", "condition": 1.0}, {})["battery_type"] == "largebattery"

    # Modded battery keeps custom type and maxCharge through edits and Repair All
    mod_item = {"id": "mod_lasercutter", "condition": 0.4, "slot": 0, "wearSlot": None}
    mod_comp = {BATTERY_COMP_KEY: {"batteryType": "fusioncell", "maxCharge": 650.0, "batteryWasFavourited": False}}
    bstate = get_battery_state(mod_item, mod_comp)
    assert bstate["battery_type"] == "fusioncell"
    assert bstate["max_charge"] == 650.0

    set_battery_state(mod_item, mod_comp, "fusioncell", 75.0)
    assert mod_comp[BATTERY_COMP_KEY]["maxCharge"] == 650.0
    assert abs(mod_item["condition"] - 0.75) < 1e-6

    data = {"items": [mod_item], "itemComponents": [mod_comp]}
    repair_all_items(data)
    assert mod_comp[BATTERY_COMP_KEY]["batteryType"] == "fusioncell"
    assert mod_comp[BATTERY_COMP_KEY]["maxCharge"] == 650.0
    assert mod_item["condition"] == 1.0

    # Stump-only prosthetic leaves healthy upper arm (3) intact while replacing forearm (4) + hand (5)
    limbs = [{"dismembered": (i >= 4 and i <= 5), "bleedAmount": 5.0, "prostheticInfo": {"hasProsthetic": False, "itemId": ""}} for i in range(15)]
    affected = apply_prosthetic_to_stump(limbs, 4, "mod_claw_arm")
    assert affected == [4, 5]
    assert limbs[3]["prostheticInfo"]["hasProsthetic"] is False
    assert limbs[4]["prostheticInfo"]["itemId"] == "mod_claw_arm"
    assert limbs[5]["prostheticInfo"]["itemId"] == "mod_claw_arm"


def test_repair_all_preserves_custom_liquids_and_filters_wear_destinations():
    from core.item_meta import WATER_COMP_KEY, get_liquid_state, get_available_destinations
    from core.modifier import repair_all_items

    # Saline IV bag holding custom redblood should refill with redblood, NOT overwrite to saline
    bag = {"id": "saline", "condition": 0.4, "slot": 0, "wearSlot": None}
    bag_comp = {WATER_COMP_KEY: {"stack": [{"liquidId": "redblood", "amount": 200.0}]}}
    empty_bag = {"id": "saline", "condition": 0.0, "slot": 1, "wearSlot": None}
    empty_comp = {WATER_COMP_KEY: {"stack": []}}

    data = {"items": [bag, empty_bag], "itemComponents": [bag_comp, empty_comp]}
    repair_all_items(data)

    bag_state = get_liquid_state(bag, bag_comp)
    assert len(bag_state["stack"]) == 1
    assert bag_state["stack"][0]["liquidId"] == "redblood"
    assert bag_state["total_amount"] == bag_state["capacity"] == 750.0

    # Empty container still refills to its vanilla default (saline)
    empty_state = get_liquid_state(empty_bag, empty_comp)
    assert empty_state["stack"][0]["liquidId"] == "saline"
    assert empty_state["total_amount"] == 750.0

    # Trashbag cannot be worn directly on Belt
    dests = get_available_destinations([{"id": "trashbag", "slot": 0, "wearSlot": None}], item_id="trashbag")
    assert not any(d.get("wearSlot") == "belt" and d.get("container_idx") is None for d in dests)





