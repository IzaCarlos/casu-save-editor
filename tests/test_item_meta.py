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
)
from core.modifier import add_item, repair_all_items, clear_toxins_and_rads, set_limb_prosthetic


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
        "prostheticInfo": {"hasProsthetic": False, "itemId": ""},
    }
    set_limb_prosthetic(limb, "steelprosthesis")
    assert limb["prostheticInfo"]["hasProsthetic"] is True
    assert limb["prostheticInfo"]["itemId"] == "steelprosthesis"
    assert limb["dismembered"] is False
    assert limb["bleedAmount"] == 0.0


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
    assert slot_dests[3]["label"] == "Slot 3 (Belt 1)"
    assert slot_dests[4]["label"] == "Slot 4 (Belt 2)"
    assert slot_dests[5]["label"] == "Slot 5 (Belt 3)"

    wear_dests = [d for d in dests if d["wearSlot"] is not None]
    assert len(wear_dests) == 19


def test_slots_3_4_5_container_hierarchy():
    items = [
        {"id": "gravbag", "condition": 1.0, "slot": 3, "wearSlot": None},
        {"id": "smallbattery", "condition": 1.0, "slot": 3, "wearSlot": None},
        {"id": "trashbag", "condition": 1.0, "slot": 5, "wearSlot": None},
        {"id": "sickle", "condition": 1.0, "slot": 5, "wearSlot": None},
    ]
    hierarchy = analyze_item_hierarchy(items)
    assert len(hierarchy) == 4
    assert hierarchy[0]["location_label"] == "Held (Slot 3 (Belt 1))"
    assert hierarchy[1]["location_label"] == "Inside gravbag (Slot 3 (Belt 1))"
    assert hierarchy[1]["depth"] == 1
    assert hierarchy[1]["parent_idx"] == 0

    assert hierarchy[2]["location_label"] == "Held (Slot 5 (Belt 3))"
    assert hierarchy[3]["location_label"] == "Inside trashbag (Slot 5 (Belt 3))"
    assert hierarchy[3]["depth"] == 1
    assert hierarchy[3]["parent_idx"] == 2
