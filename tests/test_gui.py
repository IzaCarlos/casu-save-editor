import os
import tempfile
import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from core import save_sv
from gui.main_window import MainWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture(autouse=True)
def _cleanup_gui_widgets(qapp):
    before = set(qapp.topLevelWidgets())
    yield
    for w in qapp.topLevelWidgets():
        if w not in before:
            w.hide()
            w.close()
            w.deleteLater()
    qapp.processEvents()


def test_main_window_load_and_heal(qapp, sample_save_data):
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "save.sv")
        save_sv(sample_save_data, path, backup=False)

        win = MainWindow()
        # Starts on unloaded empty state (index 0)
        assert win.content_stack.currentIndex() == 0
        win.load_file(path)
        assert win.content_stack.currentIndex() == 1

        assert win.data is not None
        assert win.data["biome"] == 3
        assert win.btn_save.isEnabled() is True

        # test quick heal
        win._on_quick_heal()
        assert win.data["body"]["bloodOxygen"] == 100.0
        assert win.data["limbs"][0]["broken"] is False

        # test tab switching sync
        win.tabs.setCurrentIndex(4)  # Raw JSON
        win.tabs.setCurrentIndex(0)  # Back to Overview
        assert win.data["body"]["bloodOxygen"] == 100.0


def test_items_tab_hierarchy_and_liquids(qapp):
    data = {
        "items": [
            {"id": "bigpack", "condition": 1.0, "slot": -1, "wearSlot": "back"},
            {"id": "lrd", "condition": 0.0, "slot": -1, "wearSlot": "back"},
            {"id": "combatpen", "condition": 1.0, "slot": 0, "wearSlot": None},
        ],
        "itemComponents": [
            {},
            {"WaterContainerItem, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {"stack": []}},
            {"WaterContainerItem, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null": {
                "stack": [
                    {"liquidId": "highgradestimulant", "amount": 60.0},
                    {"liquidId": "epinephrine", "amount": 15.0},
                    {"liquidId": "oxyline", "amount": 25.0},
                ]
            }},
        ],
        "limbs": [],
        "body": {},
    }

    win = MainWindow()
    win.data = data
    win.current_path = "test.sv"
    win.tab_items.load_data(data)

    # Hierarchical tree: bigpack and combatpen at root, LRD nested under bigpack
    assert win.tab_items.table.topLevelItemCount() == 2
    assert len(win.tab_items._nodes_by_idx) == 3
    pack_node = win.tab_items._nodes_by_idx[0]
    lrd_node = win.tab_items._nodes_by_idx[1]
    pen_node = win.tab_items._nodes_by_idx[2]
    assert lrd_node.parent() is pack_node

    # Node 1 is LRD inside bigpack (Unicode box-drawing prefix U+2514 U+2500)
    assert "\u2514\u2500 In bigpack" in lrd_node.text(2)

    # LRD status should show Liquid: EMPTY
    assert "Liquid: EMPTY" in lrd_node.text(3)

    # Node 2 is combatpen with 3 liquids
    assert "Liquid [3]" in pen_node.text(3)
    assert "highgradestimulant" in pen_node.text(3)

    # Select LRD node
    win.tab_items._select_item_by_index(1)
    win.tab_items._on_table_selection_changed()
    assert not win.tab_items.frame_ins_liquid.isHidden()

    # Click refill
    win.tab_items._on_ins_refill_default()
    new_stat = win.tab_items._nodes_by_idx[1].text(3)
    assert "Liquid: lrdserum (75.0 / 75 ml)" in new_stat


def test_inspector_shows_only_relevant_editor(qapp):
    comp_key = "WaterContainerItem, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
    data = {
        "items": [
            {"id": "splint", "condition": 0.5, "slot": 0, "wearSlot": None, "label": "", "favourited": False},
            {"id": "lrd", "condition": 1.0, "slot": 1, "wearSlot": None, "label": "", "favourited": False},
        ],
        "itemComponents": [{}, {comp_key: {"stack": []}}],
        "limbs": [],
        "body": {},
    }
    win = MainWindow()
    win.data = data
    t = win.tab_items
    t.load_data(data)

    # nothing selected: only the placeholder
    t.table.clearSelection()
    t.table.setCurrentItem(None)
    t._on_table_selection_changed()
    assert not t.lbl_ins_placeholder.isHidden()
    assert (
        t.frame_ins_liquid.isHidden()
        and t.frame_ins_battery.isHidden()
        and t.frame_ins_mag.isHidden()
        and t.frame_ins_gun.isHidden()
        and t.frame_ins_cond.isHidden()
    )

    # plain item: condition + label row
    t._select_item_by_index(0)
    t._on_table_selection_changed()
    assert not t.frame_ins_cond.isHidden() and not t.frame_ins_common.isHidden()
    assert t.frame_ins_liquid.isHidden() and t.lbl_ins_placeholder.isHidden()

    # liquid item: liquid editor + label row, no condition
    t._select_item_by_index(1)
    t._on_table_selection_changed()
    assert not t.frame_ins_liquid.isHidden() and not t.frame_ins_common.isHidden()
    assert t.frame_ins_cond.isHidden()
    t.txt_ins_label.setText("my serum")
    assert data["items"][1]["label"] == "my serum"


def test_species_order(qapp):
    win = MainWindow()
    combo = win.tab_overview.combo_char_type
    assert [combo.itemText(i).split(": ")[1] for i in range(3)] == ["Experiment", "Milky", "Dune"]


def test_gui_slot_destinations_and_back_slots(qapp):
    win = MainWindow()
    data = {
        "items": [
            {"id": "sickle", "condition": 1.0, "slot": 0, "wearSlot": None},
        ],
        "itemComponents": [{}],
        "limbs": [],
        "body": {},
    }
    win.tab_items.load_data(data)
    t = win.tab_items

    # destination list contains all 6 slots
    add_items_text = [t.combo_add_dest.itemText(i) for i in range(t.combo_add_dest.count())]
    assert "Slot 0 (Right Hand)" in add_items_text
    assert "Slot 3 (Back 1)" in add_items_text
    assert "Slot 4 (Back 2)" in add_items_text
    assert "Slot 5 (Back 3)" in add_items_text

    # select item and change destination to Slot 3 (Back 1)
    t._select_item_by_index(0)
    t._on_table_selection_changed()

    back_idx = t.combo_ins_dest.findText("Slot 3 (Back 1)")
    assert back_idx >= 0
    t.combo_ins_dest.setCurrentIndex(back_idx)
    t._on_ins_dest_changed()

    assert data["items"][0]["slot"] == 3
    assert data["items"][0]["wearSlot"] is None


def test_gui_magazines_and_guns_inspector(qapp):
    win = MainWindow()
    ammo_key = "AmmoScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
    gun_key = "GunScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"

    data = {
        "items": [
            {"id": "riflemagazine", "condition": 1.0, "slot": 0, "wearSlot": None, "label": "", "favourited": False},
            {"id": "rifle", "condition": 1.0, "slot": 1, "wearSlot": None, "label": "", "favourited": False},
            {"id": "shotgun", "condition": 1.0, "slot": 2, "wearSlot": None, "label": "", "favourited": False},
        ],
        "itemComponents": [
            {ammo_key: {"rounds": 30, "maxRounds": 30}},
            {gun_key: {"hasMag": True, "roundsInMag": 30, "magCapacity": 30, "roundInChamber": 0, "racked": True, "safe": False}},
            {gun_key: {"hasMag": False, "roundsInMag": 6, "magCapacity": 6, "roundInChamber": 0, "racked": True, "safe": False}},
        ],
        "limbs": [],
        "body": {},
    }
    win.tab_items.load_data(data)
    t = win.tab_items

    # 1. Magazine display and editing
    assert "Ammo: 30 / 30" in t._nodes_by_idx[0].text(3)

    t._select_item_by_index(0)
    t._on_table_selection_changed()
    assert not t.frame_ins_mag.isHidden()
    assert t.frame_ins_gun.isHidden()
    assert t.frame_ins_liquid.isHidden()

    # set magazine to 10 rounds
    t.spin_ins_mag_rounds.setValue(10)
    assert "Ammo: 10 / 30" in t._nodes_by_idx[0].text(3)
    assert data["itemComponents"][0][ammo_key]["rounds"] == 10

    # refill magazine
    t._on_ins_mag_refill()
    assert "Ammo: 30 / 30" in t._nodes_by_idx[0].text(3)
    assert data["itemComponents"][0][ammo_key]["rounds"] == 30

    # 2. Rifle (detachable mag) display and editing
    rifle_stat = t._nodes_by_idx[1].text(3)
    assert "Mag: 30/30" in rifle_stat
    assert "Ch: Live" in rifle_stat

    t._select_item_by_index(1)
    t._on_table_selection_changed()
    assert not t.frame_ins_gun.isHidden()
    assert t.frame_ins_mag.isHidden()
    assert t.chk_ins_gun_has_mag.isChecked() is True
    assert t.spin_ins_gun_mag_rounds.value() == 30

    # eject mag
    t._on_ins_gun_eject_mag()
    assert t.chk_ins_gun_has_mag.isChecked() is False
    assert "No Mag | Ch: Live" in t._nodes_by_idx[1].text(3)
    assert data["itemComponents"][1][gun_key]["hasMag"] is False

    # set chamber to Spent Casing (index 1)
    t.combo_ins_gun_chamber.setCurrentIndex(1)
    assert "No Mag | Ch: Spent" in t._nodes_by_idx[1].text(3)
    assert data["itemComponents"][1][gun_key]["roundInChamber"] == 1

    # re-load full mag
    t._on_ins_gun_refill_mag()
    assert t.chk_ins_gun_has_mag.isChecked() is True
    assert "Mag: 30/30" in t._nodes_by_idx[1].text(3)

    # 3. Shotgun (direct feed / internal tube)
    t._select_item_by_index(2)
    t._on_table_selection_changed()
    assert not t.frame_ins_gun.isHidden()
    assert t.chk_ins_gun_has_mag.isHidden() is True
    assert "Tube: 6/6" in t._nodes_by_idx[2].text(3)


def test_gui_custom_container_toggle(qapp):
    win = MainWindow()
    data = {
        "items": [
            {"id": "unknowndevice", "condition": 1.0, "slot": 0, "wearSlot": None, "label": "", "favourited": False},
        ],
        "itemComponents": [{}],
        "limbs": [],
        "body": {},
    }
    win.tab_items.load_data(data)
    t = win.tab_items

    t._select_item_by_index(0)
    t._on_table_selection_changed()

    # Unknown item defaults to not container
    assert t.chk_ins_container.isChecked() is False

    # Check container checkbox
    t.chk_ins_container.setChecked(True)
    t._on_ins_container_toggled()

    # Now destination dropdown should list Inside unknowndevice
    dest_labels = [t.combo_ins_dest.itemText(i) for i in range(t.combo_ins_dest.count())]
    assert any("Inside unknowndevice" in lbl for lbl in dest_labels)

    # Uncheck container checkbox
    t.chk_ins_container.setChecked(False)
    t._on_ins_container_toggled()
    dest_labels_after = [t.combo_ins_dest.itemText(i) for i in range(t.combo_ins_dest.count())]
    assert not any("Inside unknowndevice" in lbl for lbl in dest_labels_after)


def test_gui_limbs_inspector_and_custom_fields(qapp):
    win = MainWindow()
    data = {
        "items": [],
        "itemComponents": [],
        "limbs": [
            {
                "skinHealth": 80.0,
                "muscleHealth": 90.0,
                "broken": False,
                "dislocated": True,
                "bleedAmount": 2.5,
                "pain": 15.0,
                "shrapnel": 1,
                "dismembered": False,
                "customModStat": 42,
            }
        ] + [{"skinHealth": 100.0, "muscleHealth": 100.0} for _ in range(5)],
        "body": {},
    }
    win.tab_limbs.load_data(data)
    tl = win.tab_limbs

    # Limb 0 (Head) selected: cannot be dismembered or receive prosthetics
    tl.table.selectRow(0)
    tl._on_selection_changed()

    assert tl.spin_skin.value() == 80.0
    assert tl.chk_dislocated.isChecked() is True
    assert tl.chk_broken.isChecked() is False
    assert tl.chk_has_shrapnel.isChecked() is True
    assert tl.chk_dismembered.isEnabled() is False
    assert tl.pros_box.isHidden() is True

    # Has Shrapnel checkbox syncs with spin_shrapnel
    tl.chk_has_shrapnel.setChecked(False)
    assert data["limbs"][0]["shrapnel"] == 0
    assert tl.spin_shrapnel.value() == 0
    tl.spin_shrapnel.setValue(3)
    assert tl.chk_has_shrapnel.isChecked() is True

    # Check custom field is displayed
    assert tl.table_custom.rowCount() >= 1
    found_custom = False
    for r in range(tl.table_custom.rowCount()):
        if tl.table_custom.item(r, 0).text() == "customModStat":
            assert tl.table_custom.item(r, 1).text() == "42"
            found_custom = True
            # edit value in custom table
            tl.table_custom.item(r, 1).setText("99")
            tl._on_custom_cell_changed(r, 1)
            assert data["limbs"][0]["customModStat"] == 99
            break
    assert found_custom is True

    # Test toggling broken bone via checkbox
    tl.chk_broken.setChecked(True)
    assert data["limbs"][0]["broken"] is True

    # Select Right Forearm (4) and attach prosthetic > converts entire arm chain (3, 4, 5)
    tl.table.selectRow(4)
    tl._on_selection_changed()
    assert tl.chk_dismembered.isEnabled() is True
    assert tl.pros_box.isHidden() is False
    tl.combo_prosthetic.setCurrentIndex(1)  # steelprosthesis
    assert data["limbs"][3].get("prostheticInfo", {}).get("itemId") == "steelprosthesis"
    assert data["limbs"][4].get("prostheticInfo", {}).get("itemId") == "steelprosthesis"
    assert data["limbs"][5].get("prostheticInfo", {}).get("itemId") == "steelprosthesis"


def test_gui_save_slot_selector(qapp, sample_save_data):
    with tempfile.TemporaryDirectory() as tmpdir:
        p1 = os.path.join(tmpdir, "save.sv")
        p2 = os.path.join(tmpdir, "slot_1.sv")
        save_sv(sample_save_data, p1, backup=False)
        sample_save_data["biome"] = 7
        save_sv(sample_save_data, p2, backup=False)

        from core.config import set_save_directory
        set_save_directory(tmpdir)

        win = MainWindow()
        assert win.combo_save_slot.count() >= 2

        # Select slot 1
        idx = win.combo_save_slot.findData(p2)
        assert idx >= 0
        win.combo_save_slot.setCurrentIndex(idx)

        assert win.data is not None
        assert win.data["biome"] == 7


def test_gui_null_fields_and_custom_prosthetic(qapp):
    win = MainWindow()
    data = {
        "biome": 2,
        "endlessLoops": None,
        "character": None,
        "cId": None,
        "items": [],
        "itemComponents": [],
        "limbs": [
            {
                "skinHealth": 100.0,
                "muscleHealth": 100.0,
                "dismembered": True,
                "bleedAmount": 10.0,
            }
            for _ in range(6)
        ],
        "body": {},
    }
    win.tab_overview.load_data(data)
    assert win.tab_overview.spin_loops.value() == 0
    assert win.tab_overview.combo_char_type.currentIndex() == 0

    win.tab_limbs.load_data(data)
    win.tab_limbs.table.selectRow(4)
    win.tab_limbs._on_selection_changed()
    win.tab_limbs.txt_pros_id.setText("demonic_arm_prosthetic")
    assert data["limbs"][3]["prostheticInfo"]["hasProsthetic"] is True
    assert data["limbs"][4]["prostheticInfo"]["itemId"] == "demonic_arm_prosthetic"
    assert data["limbs"][5]["prostheticInfo"]["itemId"] == "demonic_arm_prosthetic"
    assert win.tab_limbs.combo_prosthetic.currentIndex() == 4


def test_gui_no_wheel_on_spinboxes(qapp):
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QWheelEvent
    from PyQt6.QtCore import QPoint

    win = MainWindow()
    spin = win.tab_overview.spin_biome
    spin.setValue(5)
    ev = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 120),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    spin.wheelEvent(ev)
    assert ev.isAccepted() is False
    assert spin.value() == 5


def test_gui_spawn_custom_water_container_and_icons(qapp):
    from gui.widgets import get_item_icon

    assert not get_item_icon("splint").isNull()
    assert get_item_icon("totally_modded_item_xyz").isNull()

    win = MainWindow()
    data = {"items": [], "itemComponents": [], "limbs": [], "body": {}}
    win.tab_items.load_data(data)
    t = win.tab_items

    idx = t.combo_add_item.findText("lrd")
    assert idx >= 0
    t.combo_add_item.setCurrentIndex(idx)
    t._on_add_item_selection_changed()
    assert not t.frame_add_liquid.isHidden()

    # Customize spawned liquid to saline 50 ml before adding
    t._set_spawn_liquid_stack([{"liquidId": "saline", "amount": 50.0}])
    t._on_add_item()

    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == "lrd"
    w_key = "WaterContainerItem, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
    assert data["itemComponents"][0][w_key]["stack"] == [{"liquidId": "saline", "amount": 50.0}]


def test_gui_paperdoll_species_and_selection(qapp):
    win = MainWindow()
    data = {
        "character": 2,  # Dune
        "items": [],
        "itemComponents": [],
        "limbs": [{"skinHealth": 100.0, "muscleHealth": 100.0} for _ in range(15)],
        "body": {},
    }
    win.tab_limbs.load_data(data)
    assert win.tab_limbs.paperdoll.species == 2
    assert win.tab_limbs.doll_box.title() == "Wound View"

    win.tab_limbs._on_paperdoll_limb_clicked(5)
    assert win.tab_limbs.table.currentRow() == 5

    # Prosthetic propagation: Changing left forearm (7) converts whole arm chain (6, 7, 8)
    win.tab_limbs.table.selectRow(7)
    win.tab_limbs._on_selection_changed()
    win.tab_limbs.combo_prosthetic.setCurrentIndex(3)  # peo
    assert data["limbs"][6]["prostheticInfo"]["itemId"] == "peo"
    assert data["limbs"][7]["prostheticInfo"]["itemId"] == "peo"
    assert data["limbs"][8]["prostheticInfo"]["itemId"] == "peo"

    # Amputation propagation: Upper right arm (3) > forearm (4) + hand (5)
    win.tab_limbs.table.selectRow(3)
    win.tab_limbs._on_selection_changed()
    win.tab_limbs.chk_dismembered.setChecked(True)
    assert data["limbs"][3]["dismembered"] is True
    assert data["limbs"][4]["dismembered"] is True
    assert data["limbs"][5]["dismembered"] is True


def test_gui_swatch_components_run_tab_and_numeric_safety(qapp):
    win = MainWindow()
    data = {
        "items": [
            {"id": "modbag", "condition": 1.0, "slot": 0, "wearSlot": None, "label": "", "favourited": False, "swatch": 3},
        ],
        "itemComponents": [
            {"CustomModComp, Assembly-CSharp": {"charge": 42.5, "enabled": True}},
        ],
        "limbs": [{"skinHealth": 100.0, "muscleHealth": 100.0, "customFloat": 1.5}],
        "body": {"disfigured": True, "eyeGone": True, "bloodPressure": 95.0},
        "savedRecipeData": {"saved": [{"Item1": False, "Item2": 0}]},
        "runSettings": [{"Item1": "unchipped", "Item2": False}, {"Item1": "timelimit", "Item2": 120.0}],
    }
    win.tab_overview.load_data(data)
    assert win.tab_overview.chk_disfigured.isChecked() is True
    assert win.tab_overview.chk_eye_gone.isChecked() is True
    assert win.tab_overview.spin_blood_press.value() == 95.0

    # Swatch + generic component inspector
    win.tab_items.load_data(data)
    win.tab_items._select_item_by_index(0)
    win.tab_items._on_table_selection_changed()
    assert win.tab_items.combo_ins_swatch.currentIndex() == 3
    assert win.tab_items.table_components.rowCount() == 2

    # Rejects "abcd" on numeric component field
    win.tab_items.table_components.item(0, 2).setText("abcd")
    win.tab_items._on_component_cell_changed(0, 2)
    assert data["itemComponents"][0]["CustomModComp, Assembly-CSharp"]["charge"] == 42.5
    assert win.tab_items.table_components.item(0, 2).text() == "42.5"

    # Run-Specific tab
    win.tab_run.load_data(data)
    assert win.tab_run.table_recipes.rowCount() >= 1
    assert win.tab_run.table_settings.rowCount() == 2
    win.tab_run.table_settings.item(1, 1).setText("abcd")
    win.tab_run._on_setting_cell_changed(1, 1)
    assert data["runSettings"][1]["Item2"] == 120.0
    assert win.tab_run.table_settings.item(1, 1).text() == "120.0"

    # Liquid droplet icons (verify alpha channel preserved at corners)
    from gui.widgets import get_liquid_icon
    water_icon = get_liquid_icon("water")
    assert not water_icon.isNull()
    assert water_icon.pixmap(20, 20).toImage().pixelColor(0, 0).alpha() == 0
    assert not get_liquid_icon("modded_mystery_liquid").isNull()

    # Three-state sorting cycle: Asc > Desc > Default
    win.tab_run._recipe_sorter._on_header_clicked(1)
    assert win.tab_run._recipe_sorter.sort_col == 1
    assert win.tab_run._recipe_sorter.sort_dir == Qt.SortOrder.AscendingOrder
    win.tab_run._recipe_sorter._on_header_clicked(1)
    assert win.tab_run._recipe_sorter.sort_dir == Qt.SortOrder.DescendingOrder
    win.tab_run._recipe_sorter._on_header_clicked(1)
    assert win.tab_run._recipe_sorter.sort_col == -1
    assert win.tab_run.table_recipes.item(0, 0).data(Qt.ItemDataRole.UserRole) == 0

    # RunTab category filter & caching
    win.tab_run.combo_rec_cat.setCurrentText("Medicine")
    assert win.tab_run.table_recipes.isRowHidden(0) is True  # rope is Materials
    win.tab_run.combo_rec_cat.setCurrentText("All Categories")
    assert win.tab_run.table_recipes.isRowHidden(0) is False

    # Encumbrance formula & Inventory weight unit ("u")
    from core.item_meta import calculate_max_encumbrance
    enc_data = {
        "body": {"hunger": 100.0, "thirst": 100.0, "sicknessAmount": 0.0, "skills": {"STR": 14, "RES": 12}},
        "runSettings": [{"Item1": "encumbrancecap", "Item2": 1.0}],
    }
    assert calculate_max_encumbrance(enc_data) == 12.0  # 11 + min((14-10)*0.5, (12-10)*0.5) = 12.0
    assert "/ " in win.tab_items.lbl_total_weight.text()
    assert win.tab_items.lbl_total_weight.text().endswith(" u")

    # Spawn Autofill disabled > spawns empty/unloaded gun
    win.tab_items.chk_spawn_autofill.setChecked(False)
    r_idx = win.tab_items.combo_add_item.findText("rifle")
    win.tab_items.combo_add_item.setCurrentIndex(r_idx)
    win.tab_items._on_add_item_selection_changed()
    win.tab_items._on_add_item()
    gun_key = "GunScript, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null"
    assert data["items"][-1]["id"] == "rifle"
    assert data["itemComponents"][-1][gun_key]["hasMag"] is False

    # Singleton plain item status cell should NOT show a redundant icon
    splint_idx = win.tab_items.combo_add_item.findText("splint")
    win.tab_items.combo_add_item.setCurrentIndex(splint_idx)
    win.tab_items._on_add_item()
    splint_node = next(n for n in win.tab_items._nodes_by_idx.values() if n.text(1) == "splint")
    assert splint_node.icon(3).isNull() is True


def test_gui_vanilla_controls_placeholders_empty_droplet_and_plushies(qapp):
    from core.item_meta import WATER_COMP_KEY, PLUSH_COMP_KEY
    from gui.tab_items import LIQUID_STACK_ROLE
    from gui.widgets import get_liquid_color, NoWheelComboBox
    from PyQt6.QtGui import QWheelEvent
    from PyQt6.QtCore import QPoint, QPointF

    win = MainWindow()
    data = {
        "items": [
            {"id": "foliage", "condition": 1.0, "slot": 0, "wearSlot": None, "label": "", "favourited": False},
            {"id": "liquidcentrifuge", "condition": 0.0, "slot": 1, "wearSlot": None, "label": "", "favourited": False},
            {"id": "waterjug", "condition": 1.0, "slot": 2, "wearSlot": None, "label": "jug1", "favourited": False},
            {"id": "plushie", "condition": 1.0, "slot": 3, "wearSlot": None, "label": "", "favourited": False},
        ],
        "itemComponents": [
            {},
            {WATER_COMP_KEY: {"stack": []}},
            {WATER_COMP_KEY: {"stack": [{"liquidId": "uumatter", "amount": 50.0}, {"liquidId": "water", "amount": 50.0}]}},
            {PLUSH_COMP_KEY: {"index": 3}},
        ],
        "limbs": [{"skinHealth": 100.0, "muscleHealth": 100.0, "boneHealTimer": -555.25}],
        "body": {},
    }
    win.tab_items.load_data(data)
    t = win.tab_items

    # Wear slot & label placeholders
    assert t._nodes_by_idx[0].text(6) == "N/a"
    assert t._nodes_by_idx[0].text(7) == "[N/a]"
    assert t._nodes_by_idx[2].text(7) == "jug1"

    # Vanilla foliage hides container checkbox & raw component inspector
    t._select_item_by_index(0)
    t._on_table_selection_changed()
    assert t.chk_ins_container.isHidden() is True
    assert t.frame_ins_components.isHidden() is True

    # Empty liquid container has NO droplet icon
    assert t._nodes_by_idx[1].icon(3).isNull() is True
    assert "EMPTY" in t._nodes_by_idx[1].text(3)

    # Multi-liquid cell carries inline LIQUID_STACK_ROLE pairs and modded liquid has unique color
    pairs = t._nodes_by_idx[2].data(3, LIQUID_STACK_ROLE)
    assert pairs == [("uumatter", 50.0), ("water", 50.0)]
    assert get_liquid_color("uumatter") != get_liquid_color("hydrochloricacid")

    # Inspector liquid combo for modded liquid uses its own MD5 droplet icon (not index 0 alcohol)
    from gui.widgets import get_liquid_icon
    t._select_item_by_index(2)
    t._on_table_selection_changed()
    combo_mod = t.table_liquids.cellWidget(0, 0)
    assert combo_mod.currentText() == "uumatter"
    assert combo_mod.itemIcon(combo_mod.currentIndex()).pixmap(16, 16).toImage() == get_liquid_icon("uumatter").pixmap(16, 16).toImage()

    # Plushie resolves variant sprite and exposes plushie selector
    assert not t._nodes_by_idx[3].icon(1).isNull()
    t._select_item_by_index(3)
    t._on_table_selection_changed()
    assert not t.frame_ins_plushie.isHidden()
    assert t.combo_ins_plush.currentIndex() == 4  # -1 + 3 + 1 > index 3 ("shark")

    # NoWheelComboBox ignores wheel scrolling
    cb = NoWheelComboBox()
    cb.addItems(["water", "saline", "blood"])
    cb.setCurrentIndex(1)
    ev = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 120), QPoint(0, 120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    qapp.sendEvent(cb, ev)
    assert cb.currentIndex() == 1

    # boneHealTimer keeps negative values without clamping
    win.tab_limbs.load_data(data)
    assert win.tab_limbs.spin_bone_timer.value() == -555.25


def test_gui_spinbox_red_validation_run_rarity_overscroll_and_raw_lint(qapp):
    from PyQt6.QtGui import QWheelEvent, QValidator
    from PyQt6.QtCore import QPoint, QPointF
    from gui.widgets import float_spin, int_spin

    # 1. Spinbox validation: allows intermediate over-max typing, highlights red, clamps on fixup, reverts non-numeric
    sp = float_spin(0.0, 200.0, decimals=1)
    sp.setValue(50.0)
    state_over, _, _ = sp.validate("300", 3)
    assert state_over == QValidator.State.Intermediate
    assert sp.property("invalidInput") is True
    assert sp.fixup("300") == sp.textFromValue(200.0)

    state_bad, _, _ = sp.validate("abc", 3)
    assert state_bad == QValidator.State.Intermediate
    assert sp.property("invalidInput") is True
    assert sp.fixup("abc") == sp.textFromValue(50.0)

    # 2. Loot / Trap rarity moved from Overview to Run-Specific + Dirtiness typo fixed
    win = MainWindow()
    assert not hasattr(win.tab_overview, "spin_loot_rarity")
    assert not hasattr(win.tab_overview, "spin_trap_rarity")
    data = {
        "lootRarity": 2.5,
        "trapRarity": 0.75,
        "body": {"dirtyness": 42.0},
        "limbs": [{} for _ in range(15)],
        "items": [],
        "itemComponents": [],
    }
    win.tab_run.load_data(data, force=True)
    assert win.tab_run.spin_loot_rarity.value() == 2.5
    assert win.tab_run.spin_trap_rarity.value() == 0.75
    win.tab_run.spin_loot_rarity.setValue(3.0)
    assert data["lootRarity"] == 3.0

    # 3. Limbs custom fields table absorbs wheel overscroll so parent scroll area stays put
    ev = QWheelEvent(
        QPointF(10, 10), QPointF(10, 10), QPoint(0, -120), QPoint(0, -120),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False
    )
    qapp.sendEvent(win.tab_limbs.table_custom, ev)
    assert ev.isAccepted() is True

    # 4. Raw JSON tab static linting highlights errors & disables Apply until fixed
    win.tab_raw_json.editor.setPlainText('{"bad": ')
    issues = win.tab_raw_json.run_lint()
    assert len(issues) == 1
    assert issues[0]["level"] == "error"
    assert win.tab_raw_json.btn_apply.isEnabled() is False
    assert win.tab_raw_json.apply_text_to_data() is False

    # 5. Inventory table uses ScrollPerPixel and NoWheelComboBox popup animation runs safely
    from PyQt6.QtWidgets import QAbstractItemView
    from gui.widgets import NoWheelComboBox
    assert win.tab_items.table.verticalScrollMode() == QAbstractItemView.ScrollMode.ScrollPerPixel
    cb = NoWheelComboBox()
    cb.addItems(["water", "saline"])
    cb.show()
    cb.showPopup()
    qapp.processEvents()
    cb.hidePopup()
    cb.close()

    # 6. Long-decimal entry does not reset to 0.0, happiness allows negatives, and Spawn dropdown animates
    sp_dec = float_spin(0.0, 100.0, decimals=1)
    sp_dec.setValue(50.0)
    long_txt = "28.2222222222222222222222222222222"
    sp_dec.lineEdit().setText(long_txt)
    sp_dec.interpretText()
    assert abs(sp_dec.value() - 28.22222222222222) < 1e-6

    win.tab_overview.spin_happiness.setValue(-45.5)
    assert win.tab_overview.spin_happiness.value() == -45.5

    win.tab_items.combo_add_item.showPopup()
    assert win.tab_items.combo_add_item.view().window().property("_hasPopupAnim") is True
    win.tab_items.combo_add_item.hidePopup()
    comp = win.tab_items.combo_add_item.completer()
    assert comp is not None
    assert comp.model() is win.tab_items.combo_add_item.model()
    assert comp.popup().objectName() == "completerPopup"
    assert comp.popup().property("_hasPopupAnim") is True

    # 7. Paperdoll collects tiered vanilla bleed, shrapnel, fracture icons and preserves dark outlines
    from PyQt6.QtGui import QColor
    from gui.paperdoll import _tint_pixmap_multiply, _bleed_gradient_color
    from gui.widgets import get_wound_pixmap

    assert _bleed_gradient_color(10.0).getRgb()[:3] == (255, 255, 0)
    assert _bleed_gradient_color(100.0).getRgb()[:3] == (53, 7, 0)
    bleed_pm = get_wound_pixmap("bleeding.png")
    tinted = _tint_pixmap_multiply(bleed_pm, QColor(255, 255, 0, 255)).toImage()
    # Outline pixels must stay dark (not pure white or pure yellow overwrite)
    has_dark = any(
        tinted.pixelColor(x, y).alpha() > 200 and tinted.pixelColor(x, y).red() < 60
        for y in range(tinted.height())
        for x in range(tinted.width())
    )
    assert has_dark is True

    pd = win.tab_limbs.paperdoll
    pd.set_data([
        {"skinHealth": 100.0, "muscleHealth": 0.0, "bleedAmount": 25.0, "shrapnel": 2, "broken": True, "bandageSlowAmount": 0.0},
        {"skinHealth": 100.0, "muscleHealth": 80.0, "bleedAmount": 5.0, "bandageSlowAmount": 1.0, "dismembered": False},
    ])
    names0 = [f for f, _ in pd._collect_wound_icons(pd.limbs[0])]
    names1 = [f for f, _ in pd._collect_wound_icons(pd.limbs[1])]
    assert "strongbleed.png" in names0
    assert "shrapnel.png" in names0
    assert "brokenbone.png" in names0
    assert "midbleedingbandaged.png" in names1
    pd.repaint()


def test_v120_tourniquet_border_settings_and_sliders(qapp, monkeypatch, tmp_path):
    import core.config as cfg_mod
    monkeypatch.setattr(cfg_mod, "CONFIG_FILE", str(tmp_path / "prefs.json"))

    from gui.widgets import get_wound_pixmap, NoWheelSlider
    from gui.settings_dialog import SettingsDialog
    from gui.themes import LIGHT_STYLE, DARK_STYLE

    assert not get_wound_pixmap("tourniqueticon.png").isNull()

    win = MainWindow()
    limbs = [{"skinHealth": 100.0, "muscleHealth": 100.0} for _ in range(15)]
    limbs[0]["skinHealth"] = 10.0
    limbs[1]["infected"] = True
    limbs[1]["infectionAmount"] = 80.0
    limbs[3]["blockedBleeding"] = True
    limb_comps = [{} for _ in range(15)]
    limb_comps[6] = {"TourniquetScript, Assembly-CSharp": {"timeApplied": 270.0, "condition": 0.9}}

    pd = win.tab_limbs.paperdoll
    pd.set_data(limbs, species=0, selected_limb=0, limb_components=limb_comps)

    # Selected limb with low skinHealth keeps red border instead of white override
    _, out_head = pd._limb_colors(limbs[0], 0)
    assert out_head.red() > 200 and out_head.green() < 60

    # Infected limb with healthy muscle should not become purple
    fill_inf, _ = pd._limb_colors(limbs[1], 1)
    assert fill_inf.blue() < 40

    # Tourniquet tint checks both TourniquetScript component and blockedBleeding fallback
    tq_comp = pd._tourniquet_tint(6)
    assert tq_comp is not None and tq_comp.red() == 255 and tq_comp.green() < 150
    tq_flag = pd._tourniquet_tint(3)
    assert tq_flag is not None and tq_flag.getRgb()[:3] == (255, 255, 255)
    assert pd._tourniquet_tint(4) is None
    pd.repaint()

    # Settings dialog + theme + slider input modes
    dlg = SettingsDialog(win, on_applied=win.apply_preferences)
    dlg.combo_theme.setCurrentIndex(1)  # light
    dlg.combo_input_mode.setCurrentIndex(2)  # both
    dlg.chk_tab_anims.setChecked(False)
    dlg._on_apply()

    assert win.styleSheet() == LIGHT_STYLE
    assert cfg_mod.get_preferences()["theme"] == "light"
    assert cfg_mod.get_preferences()["input_mode"] == "both"

    # Slider <> SpinBox bidirectional sync on Limbs & Overview
    win.tab_limbs.load_data({"items": [], "itemComponents": [], "limbs": limbs, "limbComponents": limb_comps, "body": {}})
    skin_parent = win.tab_limbs.spin_skin.parentWidget()
    skin_slider = skin_parent.findChild(NoWheelSlider)
    assert skin_slider is not None
    assert not skin_slider.isHidden()
    assert not win.tab_limbs.spin_skin.isHidden()
    skin_slider.setValue(455)  # 45.5 with 1 decimal scale
    assert abs(win.tab_limbs.spin_skin.value() - 45.5) < 0.01

    dlg.combo_input_mode.setCurrentIndex(1)  # slider only
    dlg._on_apply()
    assert not skin_slider.isHidden()
    assert win.tab_limbs.spin_skin.isHidden()

    dlg.combo_theme.setCurrentIndex(0)  # restore dark
    dlg.combo_input_mode.setCurrentIndex(0)  # spinbox
    dlg._on_apply()
    assert win.styleSheet() == DARK_STYLE


def test_v121_tree_sliders_bounds_and_dirty_check(qapp, monkeypatch, tmp_path):
    import json
    import core.config as cfg_mod
    monkeypatch.setattr(cfg_mod, "CONFIG_FILE", str(tmp_path / "prefs.json"))
    from gui.widgets import NoWheelSlider

    win = MainWindow()
    data = {
        "biome": 1,
        "character": 2,
        "items": [
            {"id": "bigpack", "condition": 1.0, "slot": -1, "wearSlot": "back", "label": "", "favourited": False},
            {"id": "bandage", "condition": 1.0, "slot": 0, "wearSlot": None, "label": "", "favourited": False},
        ],
        "itemComponents": [{}, {}],
        "limbs": [{"skinHealth": 100.0, "muscleHealth": 100.0} for _ in range(15)],
        "limbComponents": [{} for _ in range(15)],
        "body": {
            "bloodVolume": 100.0,
            "heartRate": 88.5,
            "hunger": -35.0,
            "thirst": -40.0,
            "bloodViscosity": -50.0,
            "happiness": -140.0,
            "dirtyness": 28.22222222222222,
        },
        "bodyComponents": {},
        "savedRecipeData": {"saved": []},
        "runSettings": [],
    }
    win.data = data
    win._saved_snapshot = json.dumps(data, sort_keys=True)
    win.tab_overview.load_data(data)
    win.tab_items.load_data(data)

    # 1. Negative hunger/thirst/viscosity/Dune-happiness load without clamping to 0
    assert win.tab_overview.spin_hunger.value() == -35.0
    assert win.tab_overview.spin_thirst.value() == -40.0
    assert win.tab_overview.spin_blood_visc.value() == -50.0
    assert win.tab_overview.spin_happiness.value() == -140.0

    # 2. Switching to sliders syncs slider & readout directly (not pinned to 0)
    win.apply_preferences({"theme": "dark", "input_mode": "slider", "tab_animations": True, "confirm_actions": True})
    bv_box = win.tab_overview.spin_blood_vol.parentWidget()
    bv_slider = bv_box.findChild(NoWheelSlider)
    assert bv_slider.value() == 1000
    assert bv_box._readout.text() == "100.0"

    hg_slider = win.tab_overview.spin_hunger.parentWidget().findChild(NoWheelSlider)
    assert hg_slider.value() == -350

    # 3. Switching modes / cycling tabs without edits keeps _has_unsaved_changes False and preserves float precision
    win.tab_overview.apply_data()
    assert win._has_unsaved_changes() is False
    assert data["body"]["dirtyness"] == 28.22222222222222

    # 4. Drag-dropping bandage (idx 1) onto bigpack (idx 0) moves it cleanly inside bigpack in the tree
    win.tab_items._on_tree_item_dropped(1, 0)
    moved_bandage = next(it for it in data["items"] if it["id"] == "bandage")
    assert moved_bandage["wearSlot"] == "back"
    b_idx = data["items"].index(moved_bandage)
    p_idx = data["items"].index(next(it for it in data["items"] if it["id"] == "bigpack"))
    assert win.tab_items._nodes_by_idx[b_idx].parent() is win.tab_items._nodes_by_idx[p_idx]
    assert win.tab_items.table.headerItem().text(0) == "Idx"
    assert win.tab_items.table.headerItem().text(1) == "Item ID"
    assert win.tab_items._nodes_by_idx[b_idx].text(0) == str(b_idx)
    assert "\u2514\u2500 In bigpack" in win.tab_items._nodes_by_idx[b_idx].text(2)

    # Collapse / Expand All + drawBranches render without error
    win.tab_items._on_collapse_all()
    assert not win.tab_items._nodes_by_idx[p_idx].isExpanded()
    win.tab_items._on_expand_all()
    assert win.tab_items._nodes_by_idx[p_idx].isExpanded()
    win.tab_items.table.repaint()
    assert "Modded items do not carry weight data" in win.tab_items.lbl_weight_help.toolTip()
    assert "water/liquid containers" in win.tab_items.lbl_weight_help.toolTip()
    assert win.tab_items.lbl_weight_help.text() == "[?]"
    assert "estimated from total / condition" in win.tab_items.lbl_ins_liq_info.toolTip()

    # 5. Responsive file drop placement: stacked below header when windowed, inline when wide
    win.resize(1200, 800)
    win._update_drop_banner_placement()
    assert win._drop_inline is False
    assert win._drop_row_host.isHidden() is False
    assert win._header_layout.indexOf(win.drop_frame) == -1

    win.resize(1600, 900)
    win._update_drop_banner_placement()
    assert win._drop_inline is True
    assert win._drop_row_host.isHidden() is True
    assert win._header_layout.indexOf(win.drop_frame) >= 0

    # 6. Paperdoll adaptive bounds keep Dune's taller/wider head unclipped inside widget rect
    from PyQt6.QtGui import QPixmap
    pd = win.tab_limbs.paperdoll
    pd.resize(340, 360)
    pd.set_data(data["limbs"], species=2, selected_limb=0)
    pd.render(QPixmap(pd.size()))
    head_rect = pd._hit_rects[0]
    assert head_rect.top() >= 0 and head_rect.left() >= 0 and head_rect.right() <= pd.width()


def test_v122_bone_disloc_timers_immediate_paperdoll_and_column_resize(qapp):
    from PyQt6.QtWidgets import QHeaderView

    win = MainWindow()
    limbs = [{"skinHealth": 100.0, "muscleHealth": 100.0, "broken": False, "dislocated": False, "boneHealTimer": 0.0, "dislocationTimer": 0.0} for _ in range(15)]
    win.tab_limbs.load_data({"items": [], "itemComponents": [], "limbs": limbs, "body": {}})
    tl = win.tab_limbs
    tl.table.selectRow(3)
    tl._on_selection_changed()

    # Toggling broken / dislocated sets 100.0 timers and triggers WoundView icon collection immediately
    tl.chk_broken.setChecked(True)
    assert limbs[3]["broken"] is True
    assert limbs[3]["boneHealTimer"] == 100.0
    assert tl.spin_bone_timer.value() == 100.0
    assert any(f == "brokenbone.png" for f, _ in tl.paperdoll._collect_wound_icons(limbs[3]))

    tl.chk_dislocated.setChecked(True)
    assert limbs[3]["dislocated"] is True
    assert limbs[3]["dislocationTimer"] == 100.0
    assert tl.spin_disloc_timer.value() == 100.0
    assert any(f == "dislocatedbone_0.png" for f, _ in tl.paperdoll._collect_wound_icons(limbs[3]))

    # Manual slider/spin update updates boneHealTimer
    tl.spin_bone_timer.setValue(42.5)
    assert limbs[3]["boneHealTimer"] == 42.5

    # Session-only Interactive column resizing across all main tables
    for hdr, count in (
        (win.tab_items.table.header(), 9),
        (win.tab_limbs.table.horizontalHeader(), 4),
        (win.tab_limbs.table_custom.horizontalHeader(), 2),
        (win.tab_run.table_recipes.horizontalHeader(), 6),
        (win.tab_run.table_settings.horizontalHeader(), 2),
    ):
        for col_i in range(count):
            assert hdr.sectionResizeMode(col_i) == QHeaderView.ResizeMode.Interactive

    # Splint selector attaches real SplintLimb component & draws splinticon
    from core.item_meta import SPLINT_COMP_KEY
    from gui.widgets import get_wound_pixmap
    assert not get_wound_pixmap("splinticon.png").isNull()
    tl.combo_splint.setCurrentIndex(2)  # carcasssplint
    tl.spin_splint_cond.setValue(80.0)
    comp = win.tab_limbs.data["limbComponents"][3][SPLINT_COMP_KEY]
    assert comp["item"] == "carcasssplint"
    assert abs(comp["condition"] - 0.8) < 1e-6
    assert comp["conditionLossMinute"] == 0.036
    assert tl.paperdoll._has_splint(3) is True
    tl.paperdoll.repaint()

    # Maximizing window expands Interactive flex columns to fill viewport cleanly
    win.show()
    win.tabs.setCurrentIndex(1)
    win.resize(1900, 1000)
    qapp.processEvents()
    t_tree = win.tab_items.table
    total_w = sum(t_tree.columnWidth(c) for c in range(9))
    assert total_w >= t_tree.viewport().width() - 2


def test_orphan_fix_save_blocker_stump_prosthetic_and_modded_battery(qapp, sample_save_data):
    import json
    from core.save_io import load_sv
    from core.item_meta import BATTERY_COMP_KEY, get_orphaned_indices
    from gui.items_orphans import build_safe_orphan_destinations, apply_orphan_destination

    # 1. Orphan before a container moves cleanly inside container + save blocker blocks orphaned save
    with tempfile.TemporaryDirectory() as tmpdir:
        sv_path = os.path.join(tmpdir, "save.sv")
        save_sv(sample_save_data, sv_path, backup=False)

        data = json.loads(json.dumps(sample_save_data))
        data["items"] = [
            {"id": "splint", "condition": 1.0, "slot": -1, "wearSlot": None, "label": "", "favourited": False},
            {"id": "bandage", "condition": 1.0, "slot": -1, "wearSlot": "back", "label": "", "favourited": False},
            {"id": "bigpack", "condition": 1.0, "slot": -1, "wearSlot": "back", "label": "", "favourited": False},
            {
                "id": "mod_drill",
                "condition": 0.5,
                "slot": 0,
                "wearSlot": None,
                "label": "",
                "favourited": False,
            },
        ]
        data["itemComponents"] = [
            {},
            {},
            {},
            {BATTERY_COMP_KEY: {"batteryType": "plasma_cell", "maxCharge": 420.0, "batteryWasFavourited": False}},
        ]
        save_sv(data, sv_path, backup=False)

        win = MainWindow()
        win.load_file(sv_path, skip_confirm=True)
        # Modify field so we verify file isn't overwritten while orphans remain
        win.data["biome"] = 99
        win._on_save()
        reloaded = load_sv(sv_path)
        assert reloaded["biome"] == sample_save_data["biome"]
        assert "Save blocked" in win.status.currentMessage()

        # Fixing orphans into bigpack puts them AFTER bigpack so 0 orphans remain, and save succeeds
        orphans = get_orphaned_indices(win.data["items"])
        assert len(orphans) == 2
        dests = build_safe_orphan_destinations(win.data, orphans)
        pack_dest = next(d for d in dests if d.get("mode") == "container")
        rem = apply_orphan_destination(win.data, orphans, pack_dest)
        assert rem == []
        win._on_save()
        reloaded_after = load_sv(sv_path)
        assert reloaded_after["biome"] == 99
        assert get_orphaned_indices(reloaded_after["items"]) == []

        # 2. Modded battery shows custom type in inspector and preserves maxCharge
        win.tab_items.load_data(win.data)
        drill_idx = next(i for i, it in enumerate(win.data["items"]) if it["id"] == "mod_drill")
        win.tab_items._select_item_by_index(drill_idx)
        win.tab_items._on_table_selection_changed()
        assert win.tab_items._resolve_inspector_battery_type() == "plasma_cell"
        win.tab_items.spin_ins_bat_charge.setValue(80.0)
        assert win.data["itemComponents"][drill_idx][BATTERY_COMP_KEY]["batteryType"] == "plasma_cell"
        assert win.data["itemComponents"][drill_idx][BATTERY_COMP_KEY]["maxCharge"] == 420.0

        # 3. Stump prosthetic UI & Attach to Dismembered preserve healthy upper arm
        while len(win.data["limbs"]) < 15:
            win.data["limbs"].append({"skinHealth": 100.0, "muscleHealth": 100.0, "dismembered": False, "prostheticInfo": {"hasProsthetic": False, "itemId": ""}})
        for i in (3, 4, 5):
            win.data["limbs"][i]["prostheticInfo"] = {"hasProsthetic": False, "itemId": ""}
            win.data["limbs"][i]["dismembered"] = (i >= 4)
        win.tab_limbs.load_data(win.data)
        win.tab_limbs.table.selectRow(4)
        win.tab_limbs._on_selection_changed()
        win.tab_limbs.txt_pros_id.setText("mod_cyber_forearm")
        # Chain mode applied first; reset [3] to test explicit Stump Only button & Attach to Dismembered
        win.data["limbs"][3]["prostheticInfo"] = {"hasProsthetic": False, "itemId": ""}
        win.tab_limbs._on_apply_prosthetic_stump()
        assert win.data["limbs"][3]["prostheticInfo"]["hasProsthetic"] is False
        assert win.data["limbs"][4]["prostheticInfo"]["itemId"] == "mod_cyber_forearm"
        assert win.data["limbs"][5]["prostheticInfo"]["itemId"] == "mod_cyber_forearm"

        win.data["limbs"][4]["prostheticInfo"] = {"hasProsthetic": False, "itemId": ""}
        win.data["limbs"][4]["dismembered"] = True
        win.tab_limbs.combo_quick_pros.setCurrentText("custom_mod_leg")
        win.tab_limbs._on_attach_all_prosthetics()
        assert win.data["limbs"][3]["prostheticInfo"]["hasProsthetic"] is False
        assert win.data["limbs"][4]["prostheticInfo"]["itemId"] == "custom_mod_leg"

        # 4. Selected QIcon uses identical untinted Selected/Normal pixmap + invalid wearable warning is accurate
        from PyQt6.QtGui import QIcon
        from PyQt6.QtCore import QSize
        from gui.widgets import get_item_icon
        icon = get_item_icon("trashbag")
        assert not icon.isNull()
        assert icon.pixmap(QSize(20, 20), QIcon.Mode.Selected).toImage() == icon.pixmap(QSize(20, 20), QIcon.Mode.Normal).toImage()

        win.data["items"] = [{"id": "trashbag", "condition": 1.0, "slot": -1, "wearSlot": "belt", "label": "", "favourited": False}]
        win.data["itemComponents"] = [{}]
        win.tab_items.load_data(win.data)
        win.tab_items._select_item_by_index(0)
        win.tab_items._on_table_selection_changed()
        assert "cannot be worn in that slot" in win.tab_items.lbl_ins_orphan_warn.text()
        assert win.tab_items.combo_ins_dest.findText("Worn: Belt") == -1

        # 5. Dismembering > attaching peo or un-dismembering syncs spinboxes, sliders, and restores 100% health
        win.apply_preferences({"theme": "dark", "input_mode": "slider", "tab_animations": True, "confirm_actions": True})
        from core.modifier import set_limb_dismembered
        set_limb_dismembered(win.data["limbs"], 3, True)
        win.tab_limbs.load_data(win.data)
        win.tab_limbs.table.selectRow(5)  # Hand (0% skin/muscle)
        win.tab_limbs._on_selection_changed()
        assert win.tab_limbs.spin_skin.value() == 0.0
        skin_slider = win.tab_limbs.spin_skin.parentWidget()._slider
        assert skin_slider.value() == 0
        win.tab_limbs.chk_dismembered.setChecked(False)
        assert win.tab_limbs.spin_skin.value() == 100.0
        assert win.tab_limbs.spin_muscle.value() == 100.0
        assert skin_slider.value() == 1000

        # Dismembered + peo restores 100% skin/muscle + unchecks chk_dismembered immediately
        set_limb_dismembered(win.data["limbs"], 3, True)
        win.tab_limbs.load_data(win.data)
        win.tab_limbs.table.selectRow(5)
        win.tab_limbs._on_selection_changed()
        win.tab_limbs.combo_prosthetic.setCurrentIndex(3)  # peo
        assert win.data["limbs"][4]["skinHealth"] == 100.0
        assert win.data["limbs"][5]["muscleHealth"] == 100.0
        assert win.tab_limbs.chk_dismembered.isChecked() is False
        assert win.tab_limbs.spin_skin.value() == 100.0
        assert skin_slider.value() == 1000

        # 6. Slider click jumps directly to clicked track position
        from PyQt6.QtTest import QTest
        from PyQt6.QtCore import Qt, QPoint
        skin_slider.resize(200, 24)
        QTest.mouseClick(skin_slider, Qt.MouseButton.LeftButton, pos=QPoint(40, 12))
        assert 100 <= skin_slider.value() <= 350















