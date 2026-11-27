import json
import os
import tempfile

from core import (
    load_sv,
    save_sv,
    load_sv_bytes,
    dump_sv_bytes,
    restore_backup,
    has_backup,
    unmark_cheated,
    full_heal_everything,
    repair_all_items,
    add_item,
    remove_item,
)
from core.config import list_saves


def test_save_and_load_roundtrip(sample_save_data):
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "test.sv")
        save_sv(sample_save_data, path, backup=False)
        assert os.path.isfile(path)

        loaded = load_sv(path)
        assert loaded["biome"] == 3
        assert loaded["cheatedSave"] is True
        assert loaded["body"]["bloodOxygen"] == 40.0
        assert len(loaded["items"]) == 1


def test_save_bytes_roundtrip(sample_save_data):
    loaded = load_sv_bytes(dump_sv_bytes(sample_save_data))
    assert loaded["biome"] == 3
    assert loaded["items"][0]["id"] == "splint"


def test_backup_and_restore(sample_save_data):
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "test.sv")
        save_sv(sample_save_data, path, backup=False)

        sample_save_data["biome"] = 99
        save_sv(sample_save_data, path, backup=True)
        assert has_backup(path)
        assert load_sv(path)["biome"] == 99

        assert restore_backup(path)
        assert load_sv(path)["biome"] == 3


def test_heal_and_uncheat(sample_save_data):
    unmark_cheated(sample_save_data)
    assert sample_save_data["cheatedSave"] is False

    full_heal_everything(sample_save_data)
    assert sample_save_data["body"]["bloodOxygen"] == 100.0
    assert sample_save_data["body"]["bloodVolume"] == 100.0
    assert sample_save_data["body"]["hunger"] == 100.0
    assert sample_save_data["body"]["shock"] == 0.0

    limb = sample_save_data["limbs"][0]
    assert limb["skinHealth"] == 100.0
    assert limb["muscleHealth"] == 100.0
    assert limb["broken"] is False
    assert limb["bleedAmount"] == 0.0


def test_item_add_and_remove(sample_save_data):
    add_item(sample_save_data, "medkit", condition=1.0, slot=1)
    assert len(sample_save_data["items"]) == 2
    assert len(sample_save_data["itemComponents"]) == 2
    assert sample_save_data["items"][1]["id"] == "medkit"

    repair_all_items(sample_save_data)
    assert sample_save_data["items"][0]["condition"] == 1.0

    remove_item(sample_save_data, 0)
    assert len(sample_save_data["items"]) == 1
    assert sample_save_data["items"][0]["id"] == "medkit"


def test_config_save_discovery():
    with tempfile.TemporaryDirectory() as tmpdir:
        open(os.path.join(tmpdir, "save.sv"), "w").close()
        open(os.path.join(tmpdir, "slot_1.sv"), "w").close()
        open(os.path.join(tmpdir, "not_a_save.txt"), "w").close()
        with open(os.path.join(tmpdir, "qol_slots.json"), "w", encoding="utf-8") as f:
            json.dump({"Names": {"1": "My Campaign"}}, f)

        saves = list_saves(tmpdir)
        assert [s["filename"] for s in saves] == ["save.sv", "slot_1.sv"]
        assert "My Campaign" in saves[1]["label"]
