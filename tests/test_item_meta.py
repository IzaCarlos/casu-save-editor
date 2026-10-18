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
