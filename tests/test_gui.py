import json
import os
import tempfile
import pytest
from PyQt6.QtWidgets import QApplication

from core import save_sv, load_sv, dump_sv_bytes, load_sv_bytes
from core.config import set_save_directory
from core.item_meta import WATER_COMP_KEY, SPLINT_COMP_KEY, get_orphaned_indices
from core.modifier import set_limb_dismembered
from gui.main_window import MainWindow
from gui.items_orphans import build_safe_orphan_destinations, apply_orphan_destination


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    return app if app is not None else QApplication([])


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


def test_main_window_load_heal_and_dirty_check(qapp, sample_save_data):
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

        win._on_quick_heal()
        assert win.data["body"]["bloodOxygen"] == 100.0
        assert win.data["limbs"][0]["broken"] is False

        idx = win.combo_save_slot.findData(p2)
        assert idx >= 0
        win.combo_save_slot.setCurrentIndex(idx)
        assert win.data["biome"] == 7
        assert win._has_unsaved_changes() is False
        assert win.data["body"]["dirtyness"] == 28.22222222222222

        win.tab_raw_json.editor.setPlainText('{"bad": ')
        assert win.tab_raw_json.apply_text_to_data() is False


def test_items_liquids_and_orphan_blocker(qapp, sample_save_data):
    with tempfile.TemporaryDirectory() as tmpdir:
        sv_path = os.path.join(tmpdir, "save.sv")
        data = json.loads(json.dumps(sample_save_data))
        data["items"] = [
            {"id": "bigpack", "condition": 1.0, "slot": -1, "wearSlot": "back"},
            {"id": "lrd", "condition": 0.0, "slot": -1, "wearSlot": "back"},
            {"id": "splint", "condition": 1.0, "slot": -1, "wearSlot": None},
        ]
        data["itemComponents"] = [{}, {WATER_COMP_KEY: {"stack": []}}, {}]
        save_sv(data, sv_path, backup=False)

        win = MainWindow()
        win.load_file(sv_path, skip_confirm=True)
        t = win.tab_items
        assert t._nodes_by_idx[1].parent() is t._nodes_by_idx[0]

        t._select_item_by_index(1)
        t._on_table_selection_changed()
        t._on_ins_refill_default()
        assert "lrdserum (75.0 / 75 ml)" in t._nodes_by_idx[1].text(3)

        # Save is blocked until orphan splint is moved into a valid destination
        win.data["biome"] = 99
        win._on_save()
        assert load_sv(sv_path)["biome"] == sample_save_data["biome"]
        assert "Save blocked" in win.status.currentMessage()

        orphans = get_orphaned_indices(win.data["items"])
        dests = build_safe_orphan_destinations(win.data, orphans)
        pack_dest = next(d for d in dests if d.get("mode") == "container")
        assert apply_orphan_destination(win.data, orphans, pack_dest) == []
        win._on_save()
        assert load_sv(sv_path)["biome"] == 99


def test_limbs_splints_prosthetics_and_tourniquet(qapp):
    win = MainWindow()
    win.apply_preferences({"theme": "dark", "input_mode": "both", "tab_animations": False, "confirm_actions": False})
    limbs = [{"skinHealth": 100.0, "muscleHealth": 100.0, "broken": False, "dislocated": False} for _ in range(15)]
    limbs[3]["bleedAmount"] = 35.0
    comps = [{} for _ in range(15)]
    win.tab_limbs.load_data({"items": [], "itemComponents": [], "limbs": limbs, "limbComponents": comps, "body": {}})
    tl = win.tab_limbs

    tl.table.selectRow(0)
    assert tl.chk_dismembered.isEnabled() is False

    tl.table.selectRow(3)
    tl.combo_splint.setCurrentIndex(2)
    assert comps[3][SPLINT_COMP_KEY]["item"] == "carcasssplint"

    set_limb_dismembered(limbs, 3, True)
    tl.load_data(tl.data)
    tl.table.selectRow(5)
    tl.combo_prosthetic.setCurrentIndex(3)
    assert limbs[4]["skinHealth"] == 100.0 and tl.chk_dismembered.isChecked() is False

    limbs[3]["bleedAmount"] = 35.0
    pd = tl.paperdoll
    assert not any("bleed" in f for f, _ in pd._collect_wound_icons(limbs[3], has_tourniquet=True))
    assert any("strongbleed.png" == f for f, _ in pd._collect_wound_icons(limbs[3], has_tourniquet=False))


def test_overview_layer_and_upload_only(qapp, sample_save_data):
    win = MainWindow(upload_only=True)
    assert win.upload_only is True
    assert win.windowIcon().isNull() is False
    assert win.combo_save_slot.isHidden() is True
    assert win.btn_save.isHidden() is True

    data = json.loads(json.dumps(sample_save_data))
    data["biome"] = 4
    data["runSettings"] = [{"Item1": "unchipped", "Item2": "True"}]
    win.load_bytes(dump_sv_bytes(data), "remote_save.sv", skip_confirm=True)

    assert win.tab_overview.combo_biome.count() == 11
    assert win.tab_overview.combo_biome.findData(11) == -1
    assert "Layer Overgrown Depths" in win.lbl_file_meta.text()
    assert win.lbl_chipped_meta.text() == "| Chipped: False"
    assert win.lbl_layer_icon.isHidden() is False

    exported = win.export_bytes()
    assert exported is not None
    assert load_sv_bytes(exported)["biome"] == 4
