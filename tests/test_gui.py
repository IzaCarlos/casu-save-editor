import json
import os
import tempfile
import time
import pytest
from PyQt6.QtCore import Qt, QPoint, QPointF, QSize, QEvent
from PyQt6.QtGui import QIcon, QPixmap, QWheelEvent, QMouseEvent, QValidator
from PyQt6.QtWidgets import QApplication, QAbstractItemView

from core import save_sv, load_sv
from core.item_meta import (
    WATER_COMP_KEY,
    BATTERY_COMP_KEY,
    PLUSH_COMP_KEY,
    SPLINT_COMP_KEY,
    get_orphaned_indices,
)
from core.modifier import set_limb_dismembered
from gui.main_window import MainWindow
from gui.items_orphans import build_safe_orphan_destinations, apply_orphan_destination
from gui.tab_items import LIQUID_STACK_ROLE
from gui.widgets import (
    NoWheelComboBox,
    NoWheelSlider,
    SmoothScroller,
    float_spin,
    get_item_icon,
    get_liquid_color,
    get_liquid_icon,
)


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


def test_main_window_load_heal_slots_and_dirty_check(qapp, sample_save_data):
    from core.config import set_save_directory

    with tempfile.TemporaryDirectory() as tmpdir:
        p1 = os.path.join(tmpdir, "save.sv")
        p2 = os.path.join(tmpdir, "slot_1.sv")
        save_sv(sample_save_data, p1, backup=False)
        slot_data = json.loads(json.dumps(sample_save_data))
        slot_data["biome"] = 7
        slot_data["body"]["dirtyness"] = 28.22222222222222
        save_sv(slot_data, p2, backup=False)
        set_save_directory(tmpdir)

        win = MainWindow()
        win.load_file(p1)
        assert win.data["biome"] == 3
        assert win.btn_save.isEnabled() is True

        # Quick heal + Raw JSON round-trip sync
        win._on_quick_heal()
        assert win.data["body"]["bloodOxygen"] == 100.0
        assert win.data["limbs"][0]["broken"] is False
        win.tabs.setCurrentIndex(4)
        win.tabs.setCurrentIndex(0)
        assert win.data["body"]["bloodOxygen"] == 100.0

        # Save slot selector loads alternate slot & slider sync keeps floats intact without dirtying save
        idx = win.combo_save_slot.findData(p2)
        assert idx >= 0
        win.combo_save_slot.setCurrentIndex(idx)
        assert win.data["biome"] == 7

        win.apply_preferences({"theme": "dark", "input_mode": "slider", "tab_animations": False, "confirm_actions": False})
        win.tab_overview.apply_data()
        assert win._has_unsaved_changes() is False
        assert win.data["body"]["dirtyness"] == 28.22222222222222


def test_items_hierarchy_liquids_spawner_and_drag_drop(qapp):
    data = {
        "items": [
            {"id": "bigpack", "condition": 1.0, "slot": -1, "wearSlot": "back"},
            {"id": "lrd", "condition": 0.0, "slot": -1, "wearSlot": "back"},
            {"id": "combatpen", "condition": 1.0, "slot": 0, "wearSlot": None},
            {"id": "bandage", "condition": 1.0, "slot": 1, "wearSlot": None},
            {"id": "splint", "condition": 0.5, "slot": 2, "wearSlot": None},
        ],
        "itemComponents": [
            {},
            {WATER_COMP_KEY: {"stack": []}},
            {WATER_COMP_KEY: {"stack": [
                {"liquidId": "highgradestimulant", "amount": 60.0},
                {"liquidId": "epinephrine", "amount": 15.0},
                {"liquidId": "oxyline", "amount": 25.0},
            ]}},
            {},
            {},
        ],
        "limbs": [],
        "body": {},
    }

    win = MainWindow()
    win.data = data
    t = win.tab_items
    t.load_data(data)

    # Hierarchy nesting & multi-liquid role data
    assert t._nodes_by_idx[1].parent() is t._nodes_by_idx[0]
    assert "EMPTY" in t._nodes_by_idx[1].text(3)
    assert t._nodes_by_idx[2].data(3, LIQUID_STACK_ROLE) == [
        ("highgradestimulant", 60.0),
        ("epinephrine", 15.0),
        ("oxyline", 25.0),
    ]

    # Inspector shows only relevant section per item type
    t._select_item_by_index(4)
    t._on_table_selection_changed()
    assert not t.frame_ins_cond.isHidden() and t.frame_ins_liquid.isHidden()

    t._select_item_by_index(1)
    t._on_table_selection_changed()
    assert not t.frame_ins_liquid.isHidden() and t.frame_ins_cond.isHidden()
    t._on_ins_refill_default()
    assert "lrdserum (75.0 / 75 ml)" in t._nodes_by_idx[1].text(3)

    # Drag-drop bandage (3) into bigpack (0) preserves canonical parent/child tree
    t._on_tree_item_dropped(3, 0)
    moved = next(it for it in data["items"] if it["id"] == "bandage")
    assert moved["wearSlot"] == "back"
    b_idx = data["items"].index(moved)
    p_idx = data["items"].index(next(it for it in data["items"] if it["id"] == "bigpack"))
    assert t._nodes_by_idx[b_idx].parent() is t._nodes_by_idx[p_idx]

    # Spawn custom water container stack
    add_lrd = t.combo_add_item.findText("lrd")
    t.combo_add_item.setCurrentIndex(add_lrd)
    t._on_add_item_selection_changed()
    t._set_spawn_liquid_stack([{"liquidId": "saline", "amount": 50.0}])
    t._on_add_item()
    spawned_idx = next(i for i, it in enumerate(data["items"]) if it["id"] == "lrd" and it["slot"] == 3)
    assert data["itemComponents"][spawned_idx][WATER_COMP_KEY]["stack"] == [{"liquidId": "saline", "amount": 50.0}]


def test_magazines_and_guns_inspector(qapp):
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

    win = MainWindow()
    win.data = data
    t = win.tab_items
    t.load_data(data)

    t._select_item_by_index(0)
    t._on_table_selection_changed()
    t.spin_ins_mag_rounds.setValue(10)
    assert "Ammo: 10 / 30" in t._nodes_by_idx[0].text(3)

    t._select_item_by_index(1)
    t._on_table_selection_changed()
    t._on_ins_gun_eject_mag()
    assert t.chk_ins_gun_has_mag.isChecked() is False
    assert "No Mag | Ch: Live" in t._nodes_by_idx[1].text(3)
    t.combo_ins_gun_chamber.setCurrentIndex(1)
    assert "No Mag | Ch: Spent" in t._nodes_by_idx[1].text(3)
    t._on_ins_gun_refill_mag()
    assert "Mag: 30/30" in t._nodes_by_idx[1].text(3)

    t._select_item_by_index(2)
    t._on_table_selection_changed()
    assert t.chk_ins_gun_has_mag.isHidden() is True
    assert "Tube: 6/6" in t._nodes_by_idx[2].text(3)

    # Autofill off spawns unloaded gun
    t.chk_spawn_autofill.setChecked(False)
    t.combo_add_item.setCurrentIndex(t.combo_add_item.findText("rifle"))
    t._on_add_item_selection_changed()
    t._on_add_item()
    assert data["itemComponents"][-1][gun_key]["hasMag"] is False


def test_modded_batteries_plushies_and_untinted_icons(qapp):
    data = {
        "items": [
            {"id": "mod_drill", "condition": 0.5, "slot": 0, "wearSlot": None, "label": "", "favourited": False, "swatch": 3},
            {"id": "plushie", "condition": 1.0, "slot": 1, "wearSlot": None, "label": "", "favourited": False},
            {"id": "waterjug", "condition": 1.0, "slot": 2, "wearSlot": None, "label": "", "favourited": False},
        ],
        "itemComponents": [
            {
                BATTERY_COMP_KEY: {"batteryType": "plasma_cell", "maxCharge": 420.0, "batteryWasFavourited": False},
                "CustomModComp, Assembly-CSharp": {"charge": 42.5},
            },
            {PLUSH_COMP_KEY: {"index": 3}},
            {WATER_COMP_KEY: {"stack": [{"liquidId": "uumatter", "amount": 50.0}]}},
        ],
        "limbs": [],
        "body": {},
    }

    win = MainWindow()
    win.data = data
    t = win.tab_items
    t.load_data(data)

    # Modded battery keeps custom batteryType + maxCharge across edits, and invalid text in components reverts
    t._select_item_by_index(0)
    t._on_table_selection_changed()
    assert t._resolve_inspector_battery_type() == "plasma_cell"
    t.spin_ins_bat_charge.setValue(80.0)
    assert data["itemComponents"][0][BATTERY_COMP_KEY]["batteryType"] == "plasma_cell"
    assert data["itemComponents"][0][BATTERY_COMP_KEY]["maxCharge"] == 420.0

    t.table_components.item(0, 2).setText("not_a_number")
    t._on_component_cell_changed(0, 2)
    assert data["itemComponents"][0]["CustomModComp, Assembly-CSharp"]["charge"] == 42.5

    # Plushie index & modded liquid deterministic MD5 icon/color
    t._select_item_by_index(1)
    t._on_table_selection_changed()
    assert not t.frame_ins_plushie.isHidden()
    assert t.combo_ins_plush.currentIndex() == 4
    assert get_liquid_color("uumatter") != get_liquid_color("hydrochloricacid")
    assert not get_liquid_icon("modded_mystery_liquid").isNull()

    # Selected icon pixmap matches Normal (no blue Fusion selection tint)
    icon = get_item_icon("trashbag")
    assert not icon.isNull()
    assert icon.pixmap(QSize(20, 20), QIcon.Mode.Selected).toImage() == icon.pixmap(QSize(20, 20), QIcon.Mode.Normal).toImage()


def test_orphan_fix_wear_filtering_and_save_blocker(qapp, sample_save_data):
    with tempfile.TemporaryDirectory() as tmpdir:
        sv_path = os.path.join(tmpdir, "save.sv")
        data = json.loads(json.dumps(sample_save_data))
        data["items"] = [
            {"id": "splint", "condition": 1.0, "slot": -1, "wearSlot": None, "label": "", "favourited": False},
            {"id": "bandage", "condition": 1.0, "slot": -1, "wearSlot": "back", "label": "", "favourited": False},
            {"id": "bigpack", "condition": 1.0, "slot": -1, "wearSlot": "back", "label": "", "favourited": False},
        ]
        data["itemComponents"] = [{}, {}, {}]
        save_sv(data, sv_path, backup=False)

        win = MainWindow()
        win.load_file(sv_path, skip_confirm=True)

        # Save is blocked while orphans remain
        win.data["biome"] = 99
        win._on_save()
        assert load_sv(sv_path)["biome"] == sample_save_data["biome"]
        assert "Save blocked" in win.status.currentMessage()

        # Fixing orphans into bigpack places them AFTER bigpack so 0 orphans remain and save succeeds
        orphans = get_orphaned_indices(win.data["items"])
        assert len(orphans) == 2
        dests = build_safe_orphan_destinations(win.data, orphans)
        pack_dest = next(d for d in dests if d.get("mode") == "container")
        assert apply_orphan_destination(win.data, orphans, pack_dest) == []
        win._on_save()
        assert load_sv(sv_path)["biome"] == 99
        assert get_orphaned_indices(load_sv(sv_path)["items"]) == []

        # Non-wearable item cannot pick incompatible wear slot and shows accurate orphan warning
        win.data["items"] = [{"id": "trashbag", "condition": 1.0, "slot": -1, "wearSlot": "belt", "label": "", "favourited": False}]
        win.data["itemComponents"] = [{}]
        win.tab_items.load_data(win.data)
        win.tab_items._select_item_by_index(0)
        win.tab_items._on_table_selection_changed()
        assert "cannot be worn in that slot" in win.tab_items.lbl_ins_orphan_warn.text()
        assert win.tab_items.combo_ins_dest.findText("Worn: Belt") == -1

        # Custom modded container toggle updates destination list
        win.data["items"] = [{"id": "unknowndevice", "condition": 1.0, "slot": 0, "wearSlot": None, "label": "", "favourited": False}]
        win.tab_items.load_data(win.data)
        win.tab_items._select_item_by_index(0)
        win.tab_items._on_table_selection_changed()
        win.tab_items.chk_ins_container.setChecked(True)
        win.tab_items._on_ins_container_toggled()
        assert win.tab_items.combo_ins_dest.findText("Inside unknowndevice", Qt.MatchFlag.MatchContains) >= 0
        win.tab_items.chk_ins_container.setChecked(False)
        win.tab_items._on_ins_container_toggled()


def test_limbs_prosthetics_splints_and_dismember_slider_sync(qapp):
    win = MainWindow()
    win.apply_preferences({"theme": "dark", "input_mode": "both", "tab_animations": False, "confirm_actions": False})
    limbs = [{"skinHealth": 100.0, "muscleHealth": 100.0, "broken": False, "dislocated": False, "boneHealTimer": 0.0, "dislocationTimer": 0.0} for _ in range(15)]
    win.tab_limbs.load_data({"items": [], "itemComponents": [], "limbs": limbs, "limbComponents": [{} for _ in range(15)], "body": {}})
    tl = win.tab_limbs

    # Head (0) blocks dismemberment & prosthetics; broken/dislocated sync timers immediately
    tl.table.selectRow(0)
    tl._on_selection_changed()
    assert tl.chk_dismembered.isEnabled() is False
    tl.chk_broken.setChecked(True)
    assert limbs[0]["boneHealTimer"] == 100.0

    # Splint selector writes real SplintLimb component
    tl.table.selectRow(3)
    tl._on_selection_changed()
    tl.combo_splint.setCurrentIndex(2)  # carcasssplint
    tl.spin_splint_cond.setValue(80.0)
    sp_comp = tl.data["limbComponents"][3][SPLINT_COMP_KEY]
    assert sp_comp["item"] == "carcasssplint" and sp_comp["conditionLossMinute"] == 0.036

    # Amputating upper arm (3) zeros hand (5); un-dismembering OR applying peo restores 100% + syncs sliders & checkboxes
    set_limb_dismembered(limbs, 3, True)
    tl.load_data(tl.data)
    tl.table.selectRow(5)
    tl._on_selection_changed()
    skin_slider = tl.spin_skin.parentWidget()._slider
    assert skin_slider.value() == 0
    tl.chk_dismembered.setChecked(False)
    assert tl.spin_skin.value() == 100.0 and skin_slider.value() == 1000

    set_limb_dismembered(limbs, 3, True)
    tl.load_data(tl.data)
    tl.table.selectRow(5)
    tl._on_selection_changed()
    tl.combo_prosthetic.setCurrentIndex(3)  # peo
    assert limbs[4]["skinHealth"] == 100.0 and limbs[5]["muscleHealth"] == 100.0
    assert tl.chk_dismembered.isChecked() is False
    assert tl.spin_skin.value() == 100.0 and skin_slider.value() == 1000

    # Stump-only edit ("Apply Here & Below" / chk_pros_stump_only) leaves healthy upper arm untouched
    limbs[3]["prostheticInfo"] = {"hasProsthetic": False, "itemId": ""}
    limbs[3]["dismembered"] = False
    limbs[4]["dismembered"] = True
    limbs[5]["dismembered"] = True
    tl.table.selectRow(4)
    tl._on_selection_changed()
    tl.chk_pros_stump_only.setChecked(True)
    tl.txt_pros_id.setText("mod_cyber_forearm")
    assert limbs[3]["prostheticInfo"]["hasProsthetic"] is False
    assert limbs[4]["prostheticInfo"]["itemId"] == "mod_cyber_forearm"
    assert limbs[5]["prostheticInfo"]["itemId"] == "mod_cyber_forearm"


def test_tourniquet_staunches_bleed_and_paperdoll_bounds(qapp):
    win = MainWindow()
    limbs = [{"skinHealth": 100.0, "muscleHealth": 100.0} for _ in range(15)]
    limbs[3]["blockedBleeding"] = True
    limbs[3]["bleedAmount"] = 35.0
    limbs[6]["bleedAmount"] = 35.0
    limb_comps = [{} for _ in range(15)]
    limb_comps[6] = {"TourniquetScript, Assembly-CSharp": {"timeApplied": 270.0, "condition": 0.9}}

    pd = win.tab_limbs.paperdoll
    pd.resize(340, 360)
    pd.set_data(limbs, species=2, selected_limb=0, limb_components=limb_comps)
    pd.render(QPixmap(pd.size()))

    # Tourniquet staunches bleeding icon visually while keeping bleedAmount data intact
    assert limbs[3]["bleedAmount"] == 35.0 and limbs[6]["bleedAmount"] == 35.0
    assert not any("bleed" in f for f, _ in pd._collect_wound_icons(limbs[3], has_tourniquet=True))
    assert any("strongbleed.png" == f for f, _ in pd._collect_wound_icons(limbs[3], has_tourniquet=False))

    # Bandaged toggle sets bandageSlowAmount & switches WoundView icon to *bandaged droplet
    win.tab_limbs.load_data({"items": [], "itemComponents": [], "limbs": limbs, "limbComponents": limb_comps, "body": {}})
    win.tab_limbs.table.selectRow(4)
    win.tab_limbs._on_selection_changed()
    limbs[4]["bleedAmount"] = 12.0
    win.tab_limbs.chk_bandaged.setChecked(True)
    assert limbs[4]["bandageSlowAmount"] > 0.0
    assert any("bleedingbandaged.png" == f for f, _ in pd._collect_wound_icons(limbs[4], has_tourniquet=False))

    # Adaptive species bounds keep Dune head inside canvas with zero 1px joint slivers at fractional scales
    pd.resize(311, 333)
    pd.set_data(limbs, species=2, selected_limb=0, limb_components=limb_comps)
    pd.render(QPixmap(pd.size()))
    head_rect = pd._hit_rects[0]
    assert head_rect.top() >= 0 and head_rect.left() >= 0 and head_rect.right() <= pd.width()
    assert pd._hit_rects[1].bottom() + 1 == pd._hit_rects[2].top()
    assert pd._hit_rects[4].right() + 1 == pd._hit_rects[3].left()


def test_sliders_spinbox_validation_raw_scroll_and_run_tab(qapp):
    # Spinbox validation rejects non-numeric and clamps over-max on fixup
    sp = float_spin(0.0, 200.0, decimals=1)
    sp.setValue(50.0)
    assert sp.validate("300", 3)[0] == QValidator.State.Intermediate
    assert sp.property("invalidInput") is True
    assert sp.fixup("300") == sp.textFromValue(200.0)
    assert sp.fixup("abc") == sp.textFromValue(50.0)

    # Track click triggers fast smooth lerp toward clicked position
    s = NoWheelSlider(Qt.Orientation.Horizontal)
    s.setRange(0, 1000)
    s.resize(200, 24)
    ev_press = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(40, 12),
        QPointF(40, 12),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    qapp.sendEvent(s, ev_press)
    assert s._lerp_timer.isActive() is True
    time.sleep(0.09)
    qapp.processEvents()
    assert 100 <= s.value() <= 350

    # Raw JSON editor scrolling stays ~3 lines per notch even when tall (pageStep > 40)
    from core.recipe_db import RECIPES
    win = MainWindow()
    big_json = {"body": {"dirtyness": 10.0}, "limbs": [{} for _ in range(15)], "items": [{"id": f"item_{i}", "slot": 0} for i in range(60)], "itemComponents": [{} for _ in range(60)], "savedRecipeData": {"saved": [{"Item1": True, "Item2": 5} for _ in range(len(RECIPES) + 3)]}, "runSettings": []}
    win.tab_raw_json.resize(900, 1200)
    win.tab_raw_json.load_data(big_json)
    qapp.processEvents()
    bar = win.tab_raw_json.editor.verticalScrollBar()
    assert bar.maximum() > 20
    start_val = bar.value()
    ev = QWheelEvent(QPointF(20, 20), QPointF(20, 20), QPoint(0, -120), QPoint(0, -120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    qapp.sendEvent(win.tab_raw_json.editor.viewport(), ev)
    scroller = win.tab_raw_json.editor.findChild(SmoothScroller)
    assert scroller is not None
    assert 1.0 <= (scroller._target - start_val) <= 6.0

    # Raw JSON lint blocks invalid JSON apply
    win.tab_raw_json.editor.setPlainText('{"bad": ')
    assert win.tab_raw_json.apply_text_to_data() is False

    # RunTab shows modded entries simply as "Modded" and supports sorting
    win.tab_run.load_data(big_json, force=True)
    last_row = win.tab_run.table_recipes.rowCount() - 1
    assert win.tab_run.table_recipes.item(last_row, 1).text() == "Modded"
    win.tab_run._recipe_sorter._on_header_clicked(1)
    win.tab_run._recipe_sorter._on_header_clicked(1)
    win.tab_run._recipe_sorter._on_header_clicked(1)
    assert win.tab_run._recipe_sorter.sort_col == -1


def test_splint_and_prosthetic_ui_and_limb_timer_readouts(qapp):
    from gui.paperdoll import PaperdollWidget
    from gui.tab_limbs import LimbsTab

    limbs = [{"skinHealth": 100.0, "muscleHealth": 100.0, "broken": False, "dislocated": False} for _ in range(10)]
    limbs[3]["broken"] = True
    limbs[3]["boneHealTimer"] = 100.0
    limbs[3]["dislocated"] = True
    limbs[3]["dislocationTimer"] = 100.0
    comps = [{} for _ in range(10)]
    comps[3][SPLINT_COMP_KEY] = {"condition": 0.9, "conditionLossMinute": 0.015, "item": "splint"}

    pd = PaperdollWidget()
    pd.set_data(limbs, species=0, selected_limb=3, limb_components=comps)
    assert pd._has_splint(3) is True
    # WoundView.cs keeps brokenbone/materialloss visible even when splinted (unlike tourniquet+bleed)
    icons_splinted = [name for name, _ in pd._collect_wound_icons(limbs[3], has_splint=True)]
    assert "brokenbone.png" in icons_splinted
    assert "dislocatedbone_0.png" in icons_splinted

    tl = LimbsTab()
    tl.load_data({"character": 0, "limbs": limbs, "limbComponents": comps})
    tl.table.selectRow(3)
    assert tl.btn_apply_pros_stump.text() == "Apply Here && Below"
    assert "&&" in tl.chk_pros_stump_only.text()
    assert tl.combo_quick_pros.minimumWidth() >= 165
    # Splinted 100% timers at 0.043 * 2.5 and 0.07 * 2.0
    assert tl.lbl_bone_time.text() == "15m 30s (splinted)"
    assert tl.lbl_disloc_time.text() == "11m 54s (splinted)"
    tl.combo_splint.setCurrentIndex(0)
    assert tl.lbl_bone_time.text() == "38m 45s"
    assert tl.lbl_disloc_time.text() == "23m 48s"
    tl.spin_bone_timer.setValue(0.0)
    assert tl.lbl_bone_time.text() == "0m 00s"

    # Prosthetic swaps inspector labels to Material Loss / Bent Limb / Integrity and notes no auto-heal
    tl.spin_bone_timer.setValue(100.0)
    tl.combo_prosthetic.setCurrentIndex(1)
    assert tl.lbl_muscle.text() == "Integrity (Muscle):"
    assert tl.chk_broken.text() == "Material Loss (Broken)"
    assert tl.chk_dislocated.text() == "Bent Limb (Dislocated)"
    assert tl.lbl_bone_time.text() == "Prosthetic (no auto-heal)"
    pros_icons = [name for name, _ in pd._collect_wound_icons(limbs[3], has_splint=False)]
    assert "materialloss.png" in pros_icons and "bentlimb.png" in pros_icons


def test_chilled_disinfection_all_limb_fields_overview_and_epda(qapp):
    from core.item_meta import (
        CHILLED_COMP_KEY,
        ANTIDEPRESSANTS_COMP_KEY,
        SLEEPING_PILLS_COMP_KEY,
        MINDWIPE_COMP_KEY,
        EPDA_COMP_KEY,
    )
    from gui.paperdoll import PaperdollWidget
    from gui.tab_limbs import LimbsTab
    from gui.tab_overview import OverviewTab
    from gui.tab_items import ItemsTab

    limbs = [
        {"skinHealth": 100.0, "muscleHealth": 100.0, "disinfectionTime": 110.0, "skinHealAmount": 12.0, "furBloodAmount": 3.5}
        for _ in range(10)
    ]
    comps = [{} for _ in range(10)]
    comps[3][CHILLED_COMP_KEY] = {"timeLeft": 30.0, "maxTime": 60.0}

    pd = PaperdollWidget()
    pd.set_data(limbs, species=0, selected_limb=3, limb_components=comps)
    chill_tint = pd._chilled_tint(3)
    assert chill_tint is not None
    icons = [name for name, _ in pd._collect_wound_icons(limbs[3], chill_tint=chill_tint)]
    assert "disinfected.png" in icons and "chilled.png" in icons

    tl = LimbsTab()
    tl.load_data({"character": 0, "limbs": limbs, "limbComponents": comps})
    tl.set_show_all_fields(False)
    tl.table.selectRow(3)
    assert tl.spin_disinfection.value() == 110.0
    default_keys = [tl.table_custom.item(r, 0).text() for r in range(tl.table_custom.rowCount())]
    assert "skinHealAmount" in default_keys and "furBloodAmount" in default_keys
    assert "disinfectionTime" not in default_keys

    tl.set_show_all_fields(True)
    all_keys = [tl.table_custom.item(r, 0).text() for r in range(tl.table_custom.rowCount())]
    assert "skinHealth" in all_keys and "disinfectionTime" in all_keys
    assert tl.chk_chilled.isChecked() is True
    assert tl.spin_chill_time.value() == 30.0
    tl.chk_chilled.setChecked(False)
    assert CHILLED_COMP_KEY not in comps[3]
    tl.chk_chilled.setChecked(True)
    assert comps[3][CHILLED_COMP_KEY]["timeLeft"] == 30.0
    tl.spin_chill_time.setValue(45.0)
    assert comps[3][CHILLED_COMP_KEY]["timeLeft"] == 45.0

    ov = OverviewTab()
    data = {
        "cVer": 4,
        "character": 0,
        "body": {"weightOffset": 0.0, "clawHealth": 80.0, "triedRollingLastStand": True, "lastStandTime": 120.0},
        "bodyComponents": {
            ANTIDEPRESSANTS_COMP_KEY: {"amount": 40.0, "currentAmount": 25.0},
            SLEEPING_PILLS_COMP_KEY: {"amount": 15.0},
            MINDWIPE_COMP_KEY: {"active": True},
        },
        "limbs": limbs,
        "limbComponents": comps,
    }
    ov.load_data(data)
    assert ov.spin_cver.value() == 4
    assert ov.lbl_weight_readout.text() == "50.0 kg (110.2 lb)"
    ov.combo_char_type.setCurrentIndex(1)  # Milky = 40.0 kg base
    assert ov.lbl_weight_readout.text().startswith("40.0 kg")
    ov.combo_char_type.setCurrentIndex(2)  # Dune = 60.0 kg base
    assert ov.lbl_weight_readout.text().startswith("60.0 kg")
    ov.combo_char_type.setCurrentIndex(0)
    ov.spin_weight_offset.setValue(-50.0)
    assert "33.0 kg" in ov.lbl_weight_readout.text()
    assert ov.chk_mindwipe.isChecked() is True
    ov.chk_mindwipe.setChecked(False)
    ov.spin_antidep_amt.setValue(75.0)
    ov.spin_max_speed.setValue(12.5)
    ov.apply_data()
    assert data["body"]["weightOffset"] == -50.0
    assert data["body"]["maxSpeed"] == 12.5
    assert data["bodyComponents"][MINDWIPE_COMP_KEY]["active"] is False
    assert data["bodyComponents"][ANTIDEPRESSANTS_COMP_KEY]["amount"] == 75.0

    from core.modifier import reset_last_stand, clear_toxins_and_rads
    reset_last_stand(data)
    assert data["body"]["triedRollingLastStand"] is False
    assert data["body"]["lastStandTime"] == -1000.0
    clear_toxins_and_rads(data)
    assert data["bodyComponents"][ANTIDEPRESSANTS_COMP_KEY]["amount"] == 0.0
    assert data["bodyComponents"][SLEEPING_PILLS_COMP_KEY]["amount"] == 0.0

    # Overview biome dropdown excludes The Lab (11); header drop banner shows normalized Layer + icon + Chipped
    pill_data = {
        "biome": 1,
        "runSettings": [{"Item1": "unchipped", "Item2": "True"}],
        "body": {},
        "limbs": limbs,
        "limbComponents": comps,
    }
    ov.load_data(pill_data)
    assert not hasattr(ov, "status_pill")
    assert ov.combo_biome.count() == 11
    assert ov.combo_biome.itemText(0) == "| Gravel Lands (0)"
    assert ov.combo_biome.findData(11) == -1
    ov.combo_biome.setCurrentIndex(4)
    ov.apply_data()
    assert pill_data["biome"] == 4

    from core import dump_sv_bytes
    from gui.main_window import MainWindow
    mw = MainWindow(upload_only=True)
    mw.load_bytes(dump_sv_bytes(pill_data), "layer_test.sv", skip_confirm=True)
    assert "Layer Overgrown Depths" in mw.lbl_file_meta.text()
    assert mw.lbl_chipped_meta.text() == "| Chipped: False"
    assert mw.lbl_layer_icon.isHidden() is False

    # ePDA read toggle
    item_data = {
        "items": [{"id": "epda", "condition": 1.0, "slot": 0, "wearSlot": None, "favourited": False, "label": "", "swatch": 0}],
        "itemComponents": [{EPDA_COMP_KEY: {"savedIndex": 2, "hasBeenRead": False}}],
    }
    it = ItemsTab()
    it.load_data(item_data)
    node = it._nodes_by_idx[0]
    it.table.setCurrentItem(node)
    assert it.frame_ins_epda.isHidden() is False
    assert it.chk_ins_epda_read.isChecked() is False
    it.chk_ins_epda_read.setChecked(True)
    assert item_data["itemComponents"][0][EPDA_COMP_KEY]["hasBeenRead"] is True


def test_upload_only_b_version_hides_slot_io_and_roundtrips_bytes(qapp, sample_save_data):
    from core import dump_sv_bytes, load_sv_bytes
    from gui.main_window import MainWindow
    from gui.settings_dialog import SettingsDialog

    win = MainWindow(upload_only=True)
    assert win.upload_only is True
    assert hasattr(win, "btn_big_upload")
    assert win.combo_save_slot.isHidden() is True
    assert win.btn_save_dir.isHidden() is True
    assert win.btn_save.isHidden() is True
    assert win.btn_restore.isHidden() is True
    assert win.btn_open.text() == "Upload .sv..."
    assert win.btn_save_as.text() == "Export .sv..."

    raw = dump_sv_bytes(sample_save_data)
    win.load_bytes(raw, "remote_save.sv", skip_confirm=True)
    assert win.current_path is None
    assert win.data["biome"] == 3
    assert "remote_save.sv" in win.lbl_drop.text()
    exported = win.export_bytes()
    assert exported is not None
    assert load_sv_bytes(exported)["biome"] == 3

    dlg = SettingsDialog(win, upload_only=True, persist=False, prefs=win._prefs)
    assert not hasattr(dlg, "lbl_save_dir")



