from core.constants import INT32_MAX, INT32_MIN, resource_path, safe_int, safe_float, safe_bool, parse_dynamic_value
from core.item_meta import (
    PLUSHIE_SPRITES,
    WATER_COMP_KEY,
    BATTERY_COMP_KEY,
    SPLINT_COMP_KEY,
    CONTAINER_IDS,
    WEAR_SLOT_DEFINITIONS,
    analyze_item_hierarchy,
    get_available_destinations,
    get_liquid_state,
    set_liquid_stack,
    refill_liquid,
    get_battery_state,
    set_battery_state,
    is_storage_container,
    is_wearable_in_slot,
    get_magazine_state,
    set_magazine_state,
    get_gun_state,
    set_gun_state,
    calculate_total_encumbrance,
)
from core.modifier import (
    add_item,
    repair_all_items,
    clear_toxins_and_rads,
    apply_prosthetic_to_limb,
    apply_prosthetic_to_stump,
    set_limb_dismembered,
    get_limb_splint,
    set_limb_splint,
    heal_limbs,
    normalize_item_indices,
    find_free_slot,
)


def test_liquids_and_batteries():
    item = {"id": "combatpen", "condition": 1.0}
    comp = {}
    refill_liquid(item, comp)
    state = get_liquid_state(item, comp)
    assert len(state["stack"]) == 3
    assert state["total_amount"] == 100.0

    # Modded container infers capacity from total / condition
    mod_item = {"id": "bloodlustcanteen", "condition": 0.5, "slot": -1, "wearSlot": "thighback"}
    mod_comp = {WATER_COMP_KEY: {"stack": [{"liquidId": "saline", "amount": 5000.0}]}}
    assert get_liquid_state(mod_item, mod_comp)["capacity"] == 10000.0
    set_liquid_stack(mod_item, mod_comp, [{"liquidId": "saline", "amount": 2500.0}])
    assert round(mod_item["condition"], 4) == 0.25

    # Modded battery keeps custom batteryType and maxCharge
    bat_item = {"id": "mod_lasercutter", "condition": 0.4, "slot": 0, "wearSlot": None}
    bat_comp = {BATTERY_COMP_KEY: {"batteryType": "fusioncell", "maxCharge": 650.0}}
    set_battery_state(bat_item, bat_comp, "fusioncell", 75.0)
    assert bat_comp[BATTERY_COMP_KEY]["maxCharge"] == 650.0
    assert abs(bat_item["condition"] - 0.75) < 1e-6


def test_prosthetics_splints_and_toxins():
    limbs = [{"dismembered": False, "prostheticInfo": {"hasProsthetic": False, "itemId": ""}} for _ in range(15)]
    assert apply_prosthetic_to_limb(limbs, 0, "peo") == []
    assert set_limb_dismembered(limbs, 0, True) == []

    assert apply_prosthetic_to_limb(limbs, 7, "peo") == [6, 7, 8]
    assert limbs[6]["prostheticInfo"]["itemId"] == "peo"

    stump_limbs = [
        {"dismembered": (4 <= i <= 5), "bleedAmount": 5.0, "prostheticInfo": {"hasProsthetic": False, "itemId": ""}}
        for i in range(15)
    ]
    assert apply_prosthetic_to_stump(stump_limbs, 4, "mod_claw_arm") == [4, 5]
    assert stump_limbs[3]["prostheticInfo"]["hasProsthetic"] is False

    data = {
        "limbs": [{"broken": True} for _ in range(15)],
        "limbComponents": [],
        "body": {"venomTotal": 50.0, "radiationSickness": 80.0},
        "bodyComponents": {
            "Painkillers, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {"opiateAmount": 60.0}
        },
    }
    set_limb_splint(data, 0, "splint", 0.9)
    assert get_limb_splint(data, 0) == ("", 1.0)
    set_limb_splint(data, 4, "carcasssplint", 0.75)
    assert data["limbComponents"][4][SPLINT_COMP_KEY]["item"] == "carcasssplint"
    heal_limbs(data)
    assert get_limb_splint(data, 4) == ("", 1.0)

    clear_toxins_and_rads(data)
    assert data["body"]["venomTotal"] == 0.0
    assert data["body"]["radiationSickness"] == 0.0


def test_hierarchy_slots_and_modded_containers():
    dests = get_available_destinations([])
    assert [d["slot"] for d in dests if d["slot"] >= 0] == [0, 1, 2, 3, 4, 5]
    assert len([d for d in dests if d["wearSlot"] is not None]) == len(WEAR_SLOT_DEFINITIONS)

    assert "demonicpurse" not in CONTAINER_IDS
    assert is_storage_container("chestdrain") is False
    assert is_wearable_in_slot("demoniclimbwraps", "wraps", is_root=True) is True

    items = [
        {"id": "demonicpurse", "slot": 4, "wearSlot": None},
        {"id": "bandage", "slot": 4, "wearSlot": None},
        {"id": "tacticalmaterialpouch", "slot": -1, "wearSlot": "thighback"},
        {"id": "metalscrap", "slot": -1, "wearSlot": "thighback"},
    ]
    hierarchy = analyze_item_hierarchy(items)
    assert not any(h["is_orphan"] for h in hierarchy)
    assert hierarchy[1]["parent_idx"] == 0
    assert hierarchy[3]["parent_idx"] == 2

    bad = [
        {"id": "chestdrain", "slot": -1, "wearSlot": "torsofront"},
        {"id": "tweezers", "slot": -1, "wearSlot": "torsofront"},
    ]
    assert all(h["is_orphan"] for h in analyze_item_hierarchy(bad))


def test_weapons_mags_and_repair_all():
    mag = {"id": "riflemagazine", "condition": 0.5, "slot": 0, "wearSlot": None}
    mag_c = {"AmmoScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {"rounds": 5, "maxRounds": 30}}
    gun = {"id": "rifle", "condition": 0.4, "slot": 1, "wearSlot": None}
    gun_c = {"GunScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {"hasMag": False, "roundsInMag": 0, "magCapacity": 30, "roundInChamber": 2}}
    bag = {"id": "saline", "condition": 0.4, "slot": 2, "wearSlot": None}
    bag_c = {WATER_COMP_KEY: {"stack": [{"liquidId": "redblood", "amount": 200.0}]}}

    set_magazine_state(mag, mag_c, rounds=12)
    assert get_magazine_state(mag, mag_c)["rounds"] == 12
    set_gun_state(gun, gun_c, has_mag=True, rounds_in_mag=20, round_in_chamber=1)
    assert get_gun_state(gun, gun_c)["round_in_chamber"] == 1

    data = {"items": [mag, gun, bag], "itemComponents": [mag_c, gun_c, bag_c]}
    repair_all_items(data)
    assert get_magazine_state(mag, mag_c)["rounds"] == 30
    assert get_gun_state(gun, gun_c)["round_in_chamber"] == 0
    assert get_liquid_state(bag, bag_c)["stack"][0]["liquidId"] == "redblood"
    assert get_liquid_state(bag, bag_c)["total_amount"] == 750.0


def test_normalize_encumbrance_and_type_helpers():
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
    assert [it["id"] for it in data["items"]] == ["sickle", "splint", "bigpack", "bandage"]
    assert [c["tag"] for c in data["itemComponents"]] == ["sk", "sp", "bp", "bd"]

    add_item(data, "gravbag", condition=1.0, slot=1, wear_slot=None)
    assert [it["id"] for it in data["items"]] == ["sickle", "gravbag", "splint", "bigpack", "bandage"]

    enc_data = {
        "items": [
            {"id": "medkit", "condition": 1.0, "slot": 0, "wearSlot": None},
            {"id": "splint", "condition": 1.0, "slot": 0, "wearSlot": None},
        ],
        "itemComponents": [{}, {}],
    }
    eff, raw, est = calculate_total_encumbrance(enc_data)
    assert est is False and raw == 2.2 and eff == round(1.2 + 1.0 * 0.15, 2)

    assert safe_int(10**15) == INT32_MAX
    assert safe_int(-(10**15)) == INT32_MIN
    assert safe_float(float("inf"), 2.0) == 2.0
    assert safe_bool("yes") is True
    assert parse_dynamic_value("12", 5.0) == 12.0 and isinstance(parse_dynamic_value("12", 5.0), float)

    assert resource_path("core", "item_metadata.json").endswith("item_metadata.json")
    assert resource_path("assets", "app_icon.ico").endswith("app_icon.ico")
    assert "alien" not in PLUSHIE_SPRITES and PLUSHIE_SPRITES[10] == "penter" and len(PLUSHIE_SPRITES) == 22
