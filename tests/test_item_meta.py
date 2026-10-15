import pytest
from core.item_meta import (
    analyze_item_hierarchy,
    get_container_children,
    get_orphaned_indices,
    get_available_destinations,
    get_liquid_state,
    set_liquid_state,
    refill_liquid,
    get_item_meta,
    is_liquid_container,
    is_storage_container,
)
from core.modifier import add_item, repair_all_items, remove_item


def test_liquid_container_lrd():
    assert is_liquid_container("lrd") is True
    assert is_liquid_container("makeshiftlrd") is True
    assert is_liquid_container("waterbottle") is True
    assert is_liquid_container("splint") is False

    meta = get_item_meta("lrd")
    assert meta.get("capacity") == 75.0
    assert meta.get("defaultLiquid") == "lrdserum"


def test_liquid_state_and_refill():
    item = {"id": "lrd", "condition": 0.0}
    comp = {}

    state = get_liquid_state(item, comp)
    assert state["is_liquid"] is True
    assert state["is_empty"] is True
    assert state["capacity"] == 75.0

    # refill
    refill_liquid(item, comp)
    state = get_liquid_state(item, comp)
    assert state["is_empty"] is False
    assert state["liquid_id"] == "lrdserum"
    assert state["amount"] == 75.0
    assert item["condition"] == 1.0

    # set custom liquid
    set_liquid_state(item, comp, "water", 25.0)
    state = get_liquid_state(item, comp)
    assert state["liquid_id"] == "water"
    assert state["amount"] == 25.0


def test_hierarchy_detection():
    items = [
        {"id": "gravbag", "slot": 3, "wearSlot": None},
        {"id": "lrd", "slot": 3, "wearSlot": None},
        {"id": "splint", "slot": 3, "wearSlot": None},
        {"id": "bigpack", "slot": -1, "wearSlot": "back"},
        {"id": "painkillers", "slot": -1, "wearSlot": "back"},
    ]

    h = analyze_item_hierarchy(items)
    assert len(h) == 5

    # gravbag is root in slot 3
    assert h[0]["depth"] == 0
    assert h[0]["parent_name"] is None
    assert h[0]["is_container"] is True

    # lrd is inside gravbag
    assert h[1]["depth"] == 1
    assert h[1]["parent_name"] == "gravbag"

    # splint is inside gravbag
    assert h[2]["depth"] == 1
    assert h[2]["parent_name"] == "gravbag"

    # bigpack is root wearable on back
    assert h[3]["depth"] == 0
    assert h[3]["parent_name"] is None
    assert h[3]["is_container"] is True

    # painkillers inside bigpack
    assert h[4]["depth"] == 1
    assert h[4]["parent_name"] == "bigpack"


def test_fannypack_deleted_orphan_prevention():
    # Scenario: fannypack was deleted, leaving chestdrain, tweezers, adhesivebandage
    items = [
        {"id": "chestdrain", "slot": -1, "wearSlot": "torsofront"},
        {"id": "tweezers", "slot": -1, "wearSlot": "torsofront"},
        {"id": "adhesivebandage", "slot": -1, "wearSlot": "torsofront"},
    ]

    h = analyze_item_hierarchy(items)

    # NONE of them should be marked as "Worn (torsofront)" or "Inside chestdrain"
    for entry in h:
        assert entry["is_orphan"] is True
        assert "ORPHAN" in entry["location_label"]
        assert entry["parent_name"] != "chestdrain"

    orphans = get_orphaned_indices(items)
    assert orphans == [0, 1, 2]


def test_get_container_children():
    items = [
        {"id": "fannypack", "slot": -1, "wearSlot": "torsofront"},
        {"id": "chestdrain", "slot": -1, "wearSlot": "torsofront"},
        {"id": "tweezers", "slot": -1, "wearSlot": "torsofront"},
    ]
    children = get_container_children(items, 0)
    assert children == [1, 2]


def test_repair_all_with_liquids():
    data = {
        "items": [
            {"id": "splint", "condition": 0.2},
            {"id": "lrd", "condition": 0.0},
        ],
        "itemComponents": [
            {},
            {},
        ],
    }
    repair_all_items(data)
    assert data["items"][0]["condition"] == 1.0

    lrd_state = get_liquid_state(data["items"][1], data["itemComponents"][1])
    assert lrd_state["liquid_id"] == "lrdserum"
    assert lrd_state["amount"] == 75.0
