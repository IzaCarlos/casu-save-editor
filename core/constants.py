import math
import os
import sys

# CAS:U Save editor constants
VERSION = "4.1.1.0"

INT32_MIN = -2147483648
INT32_MAX = 2147483647


def get_base_dir() -> str:
    # PyInstaller extracts data to sys._MEIPASS
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return meipass
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(root, "assets")):
        return root
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    if os.path.isdir(os.path.join(exe_dir, "assets")):
        return exe_dir
    return root


def resource_path(*parts: str) -> str:
    return os.path.join(get_base_dir(), *parts)

# 11 playable layers (0..10); 11 (The Lab) excluded from layer selector
BIOME_LAYERS = (
    (0, "Gravel Lands", "Gravel_lands_icon.png"),
    (1, "Deeper Gravel Lands", "Deeper_gravel_lands_icon.png"),
    (2, "Dried Desert", "Dried_desert_icon.png"),
    (3, "Wasteland", "Wasteland_icon.png"),
    (4, "Overgrown Depths", "Overgrown_depths_icon.png"),
    (5, "Frozen Chasm", "Frozen_chasm_icon.png"),
    (6, "Fungal Pools", "Fungal_pools_icon.png"),
    (7, "Crystalline Hollow", "Crystalline_hollow_icon.png"),
    (8, "Geothermal Vents", "Geothermal_vents_icon.png"),
    (9, "Where We Must Reach", "Where_we_must_reach_icon.png"),
    (10, "Crimson Ascent", "Crimson_ascent_icon.png"),
)


def get_biome_layer_info(biome_idx: int) -> tuple[str, str]:
    """Returns normalized (english_name, icon_filename) for a save's biome index."""
    for idx, name, icon_file in BIOME_LAYERS:
        if idx == biome_idx:
            return name, icon_file
    if biome_idx == 11:
        return "The Lab", ""
    clamped = max(0, min(10, biome_idx))
    for idx, name, _ in BIOME_LAYERS:
        if idx == clamped:
            return f"Unknown ({biome_idx} -> {name})", ""
    return f"Unknown ({biome_idx})", ""

# Allowed option values for user-selectable editor preferences (shared between desktop & web)
PREF_CHOICES = {
    "theme": ("dark", "light"),
    "input_mode": ("spinbox", "slider", "both"),
    "tab_animations": (True, False),
    "confirm_actions": (True, False),
    "show_all_limb_fields": (True, False),
}

# Portable UI defaults
DEFAULT_PREFS = {
    "theme": "dark",
    "input_mode": "both",
    "tab_animations": True,
    "confirm_actions": True,
    "show_all_limb_fields": True,
}

# Item.ColorSwatches from Item.cs (0 = default white)
SWATCH_COLORS = [
    (255, 255, 255),
    (128, 128, 128),
    (71, 255, 71),
    (245, 171, 43),
    (230, 85, 255),
    (102, 85, 255),
    (51, 255, 255),
    (255, 252, 102),
]

SWATCH_NAMES = [
    "0: Default",
    "1: Gray",
    "2: Green",
    "3: Amber",
    "4: Magenta",
    "5: Indigo",
    "6: Cyan",
    "7: Yellow",
]

# 15 limbs in order from player prefab
LIMB_NAMES = [
    "Head",
    "Thorax",
    "Abdomen",
    "Upper right arm",
    "Right forearm",
    "Right hand",
    "Upper left arm",
    "Left forearm",
    "Left hand",
    "Right thigh",
    "Right crus",
    "Right foot",
    "Left thigh",
    "Left crus",
    "Left foot",
]


def safe_int(val: object, default: int = 0, min_v: int = INT32_MIN, max_v: int = INT32_MAX) -> int:
    if val is None or isinstance(val, bool):
        res = int(val) if isinstance(val, bool) else default
    else:
        try:
            f = float(val)  # type: ignore[arg-type]
            res = default if (math.isnan(f) or math.isinf(f)) else int(f)
        except (ValueError, TypeError):
            res = default
    return max(min_v, min(max_v, res))


def safe_float(val: object, default: float = 0.0, min_v: float | None = None, max_v: float | None = None) -> float:
    if val is None or isinstance(val, bool):
        res = float(val) if isinstance(val, bool) else default
    else:
        try:
            f = float(val)  # type: ignore[arg-type]
            res = default if (math.isnan(f) or math.isinf(f)) else f
        except (ValueError, TypeError):
            res = default
    if min_v is not None:
        res = max(min_v, res)
    if max_v is not None:
        res = min(max_v, res)
    return res


def safe_bool(val: object, default: bool = False) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        s = val.strip().lower()
        if s in ("true", "1", "yes"):
            return True
        if s in ("false", "0", "no", ""):
            return False
    return default


def parse_dynamic_value(text: str, prev_val: object = None) -> object:
    raw = text.strip()
    if isinstance(prev_val, bool):
        return safe_bool(raw, prev_val)
    if isinstance(prev_val, int):
        return safe_int(raw, prev_val)
    if isinstance(prev_val, float):
        return safe_float(raw, prev_val)

    low = raw.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        if "." not in raw and "e" not in low:
            return safe_int(int(raw))
        return safe_float(float(raw))
    except ValueError:
        return raw
