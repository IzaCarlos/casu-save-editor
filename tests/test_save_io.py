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
    from core.item_meta import MINDWIPE_COMP_KEY

    sample_save_data["bodyComponents"] = {MINDWIPE_COMP_KEY: {"active": True}}
    unmark_cheated(sample_save_data)
    assert sample_save_data["cheatedSave"] is False

    full_heal_everything(sample_save_data)
    assert MINDWIPE_COMP_KEY not in sample_save_data["bodyComponents"]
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


def test_uuid_save_discovery_and_default_path(sample_save_data, monkeypatch):
    from core import save_io

    with tempfile.TemporaryDirectory() as tmpdir:
        save_dir = os.path.join(tmpdir, "AppData", "LocalLow", "Orsoniks", "CasualtiesUnknown")
        os.makedirs(save_dir, exist_ok=True)
        monkeypatch.setenv("USERPROFILE", tmpdir)

        old_sv = os.path.join(save_dir, "11111111-1111-1111-1111-111111111111.sv")
        new_sv = os.path.join(save_dir, "22222222-2222-2222-2222-222222222222.sv")
        d1 = dict(sample_save_data, character=0, cId=101, runTime=65.0, cheatedSave=False)
        d2 = dict(sample_save_data, character=2, cId=404, runTime=3661.0, cheatedSave=True)
        save_sv(d1, old_sv, backup=False)
        save_sv(d2, new_sv, backup=False)
        os.utime(old_sv, (1000, 1000))
        os.utime(new_sv, (2000, 2000))

        assert os.path.realpath(save_io.get_default_save_path()) == os.path.realpath(new_sv)

        saves = list_saves(save_dir)
        assert [s["filename"] for s in saves] == [
            "22222222-2222-2222-2222-222222222222.sv",
            "11111111-1111-1111-1111-111111111111.sv",
        ]
        assert "Dune #404 - Wasteland (01:01:01) [Cheated]" == saves[0]["label"]
        assert "Expie #101 - Wasteland (00:01:05)" == saves[1]["label"]
