# Save file discovery and user editor preferences
import os
import json
from .constants import DEFAULT_PREFS, PREF_CHOICES, get_biome_layer_info, safe_int, safe_float
from .save_io import get_default_save_path, load_sv

CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".casu_save_editor.json")


def load_config() -> dict:
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        # Who cares? Shit's fucked if it somehow reaches here. /shrug
        pass


def get_preferences() -> dict:
    cfg = load_config()
    prefs = dict(DEFAULT_PREFS)
    raw = cfg.get("prefs")
    if isinstance(raw, dict):
        if raw.get("theme") in PREF_CHOICES["theme"]:
            prefs["theme"] = raw["theme"]
        if raw.get("input_mode") in PREF_CHOICES["input_mode"]:
            prefs["input_mode"] = raw["input_mode"]
        if isinstance(raw.get("tab_animations"), bool):
            prefs["tab_animations"] = raw["tab_animations"]
        if isinstance(raw.get("confirm_actions"), bool):
            prefs["confirm_actions"] = raw["confirm_actions"]
        if isinstance(raw.get("show_all_limb_fields"), bool):
            prefs["show_all_limb_fields"] = raw["show_all_limb_fields"]
    return prefs


def save_preferences(prefs: dict) -> dict:
    cfg = load_config()
    merged = get_preferences()
    for k in DEFAULT_PREFS:
        if k in prefs:
            merged[k] = prefs[k]
    cfg["prefs"] = merged
    save_config(cfg)
    return merged


def get_save_directory() -> str:
    cfg = load_config()
    custom_dir = cfg.get("save_dir")
    if custom_dir and os.path.isdir(custom_dir):
        return custom_dir
    return os.path.dirname(get_default_save_path())


def set_save_directory(path: str) -> None:
    cfg = load_config()
    cfg["save_dir"] = path
    save_config(cfg)


_CHAR_SHORT_NAMES = {0: "Expie", 1: "Milky", 2: "Dune"}


def _peek_save_label(path: str, fname: str) -> str:
    try:
        if os.path.getsize(path) == 0:
            return fname
        data = load_sv(path)
        if not isinstance(data, dict):
            return fname
        ch = safe_int(data.get("character"), -1)
        ch_name = _CHAR_SHORT_NAMES.get(ch, f"Char {ch}" if ch >= 0 else "Run")
        cid = data.get("cId")
        who = f"{ch_name} #{cid}" if cid is not None else ch_name
        layer_name, _ = get_biome_layer_info(safe_int(data.get("biome"), 0))
        sec = max(0, int(safe_float(data.get("runTime"), 0.0, 0.0)))
        h, rem = divmod(sec, 3600)
        m, s = divmod(rem, 60)
        t_str = f"{h:02d}:{m:02d}:{s:02d}"
        cheat_tag = " [Cheated]" if data.get("cheatedSave") else ""
        return f"{who} - {layer_name} ({t_str}){cheat_tag}"
    except Exception:
        return fname


def list_saves(save_dir: str | None = None) -> list[dict]:
    if not save_dir or not os.path.isdir(save_dir):
        save_dir = get_save_directory()
    if not os.path.isdir(save_dir):
        return []

    # Read QoL slot names if present
    qol_names = {}
    qol_path = os.path.join(save_dir, "qol_slots.json")
    if os.path.isfile(qol_path):
        try:
            with open(qol_path, "r", encoding="utf-8") as f:
                qol_data = json.load(f)
                qol_names = qol_data.get("Names", {})
        except Exception:
            pass

    saves = []
    for fname in os.listdir(save_dir):
        if not fname.lower().endswith(".sv"):
            continue
        full_path = os.path.join(save_dir, fname)
        if not os.path.isfile(full_path):
            continue

        base = fname.lower()
        if base == "save.sv":
            lbl = "save.sv (Active Game)"
        elif base == "autosave.sv":
            lbl = "autosave.sv (Autosave)"
        elif base.startswith("slot_") or base.startswith("save_"):
            num = base.split(".")[0].split("_")[-1]
            custom_name = qol_names.get(num) or qol_names.get(int(num) if num.isdigit() else "")
            lbl = f"{fname} (Slot {num}: {custom_name})" if custom_name else f"{fname} (Slot {num})"
        else:
            lbl = _peek_save_label(full_path, fname)

        saves.append({
            "path": full_path,
            "filename": fname,
            "label": lbl,
            "mtime": os.path.getmtime(full_path),
        })

    def sort_order(s):
        name = s["filename"].lower()
        if name == "save.sv":
            return (0, 0.0, name)
        if name.startswith("slot_"):
            return (1, 0.0, name)
        if name.startswith("save_"):
            return (2, 0.0, name)
        if name == "autosave.sv":
            return (3, 0.0, name)
        return (4, -s["mtime"], name)

    saves.sort(key=sort_order)
    return saves
