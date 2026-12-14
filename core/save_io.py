# .sv files are gzipped compact ASCII JSON dumped by Unity's Newtonsoft JsonSerializer

import glob
import gzip
import json
import os
import re
import shutil

_CASU_SAVE_SUBPATH = ("AppData", "LocalLow", "Orsoniks", "CasualtiesUnknown")


def _steam_library_roots(home: str) -> list[str]:
    candidates = [
        os.path.join(home, ".local", "share", "Steam"),
        os.path.join(home, ".steam", "steam"),
        os.path.join(home, ".steam", "debian-installation"),
        os.path.join(home, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
        os.path.join(home, "snap", "steam", "common", ".local", "share", "Steam"),
    ]
    roots: list[str] = []
    seen: set[str] = set()

    def _add_root(p: str) -> None:
        if not p or not os.path.isdir(p):
            return
        real = os.path.realpath(p)
        if real not in seen:
            seen.add(real)
            roots.append(p)

    for base in candidates:
        _add_root(base)
        for vdf_rel in (("steamapps", "libraryfolders.vdf"), ("config", "libraryfolders.vdf")):
            vdf_path = os.path.join(base, *vdf_rel)
            if not os.path.isfile(vdf_path):
                continue
            try:
                with open(vdf_path, "r", encoding="utf-8", errors="replace") as f:
                    for extra in re.findall(r'"path"\s+"([^"]+)"', f.read()):
                        _add_root(extra.replace("\\\\", "/"))
            except OSError:
                pass
    return roots


# TODO: untested on an actual Linux/Proton/Wine setup, might miss custom launchers/prefixes
def _discover_unix_save_dirs() -> list[str]:
    home = os.path.expanduser("~")
    drive_cs: list[str] = []

    wineprefix = os.environ.get("WINEPREFIX")
    if wineprefix:
        drive_cs.append(os.path.join(wineprefix, "drive_c"))
    drive_cs.append(os.path.join(home, ".wine", "drive_c"))

    for pattern in (
        os.path.join(home, ".local", "share", "wineprefixes", "*", "drive_c"),
        os.path.join(home, ".var", "app", "com.usebottles.bottles", "data", "bottles", "bottles", "*", "drive_c"),
        os.path.join(home, ".local", "share", "bottles", "bottles", "*", "drive_c"),
    ):
        drive_cs.extend(sorted(glob.glob(pattern)))

    for steam_root in _steam_library_roots(home):
        drive_cs.extend(sorted(glob.glob(os.path.join(steam_root, "steamapps", "compatdata", "*", "pfx", "drive_c"))))

    save_dirs: list[str] = []
    seen: set[str] = set()
    for drive_c in drive_cs:
        users_dir = os.path.join(drive_c, "users")
        if not os.path.isdir(users_dir):
            continue
        try:
            user_entries = sorted(os.listdir(users_dir))
        except OSError:
            continue
        for uname in user_entries:
            if uname.lower() == "public":
                continue
            candidate = os.path.join(users_dir, uname, *_CASU_SAVE_SUBPATH)
            if os.path.isdir(candidate):
                real = os.path.realpath(candidate)
                if real not in seen:
                    seen.add(real)
                    save_dirs.append(candidate)
    return save_dirs


def _pick_newest_save(save_dir: str) -> str:
    if os.path.isdir(save_dir):
        sv_files = [
            os.path.join(save_dir, f)
            for f in os.listdir(save_dir)
            if f.lower().endswith(".sv") and os.path.isfile(os.path.join(save_dir, f))
        ]
        if sv_files:
            return max(sv_files, key=os.path.getmtime)
    return os.path.join(save_dir, "save.sv")


def get_default_save_path() -> str:
    userprofile = os.environ.get("USERPROFILE", "")
    if os.name == "nt" or userprofile:
        base = userprofile or os.path.expanduser("~")
        return _pick_newest_save(os.path.join(base, *_CASU_SAVE_SUBPATH))

    # best-effort Proton/Wine lookup for Linux users (untested live; Browse/Settings overrides it)
    save_dirs = _discover_unix_save_dirs()
    all_sv = [
        os.path.join(d, f)
        for d in save_dirs
        for f in os.listdir(d)
        if f.lower().endswith(".sv") and os.path.isfile(os.path.join(d, f))
    ]
    if all_sv:
        return max(all_sv, key=os.path.getmtime)

    if save_dirs:
        return os.path.join(save_dirs[0], "save.sv")

    wineprefix = os.environ.get("WINEPREFIX")
    if wineprefix or os.path.isdir(os.path.join(os.path.expanduser("~"), ".wine")):
        prefix = wineprefix or os.path.join(os.path.expanduser("~"), ".wine")
        user = os.environ.get("USER") or os.environ.get("LOGNAME") or "steamuser"
        return os.path.join(prefix, "drive_c", "users", user, *_CASU_SAVE_SUBPATH, "save.sv")

    return os.path.join(
        os.path.expanduser("~"),
        ".local",
        "share",
        "Steam",
        "steamapps",
        "compatdata",
        "0",
        "pfx",
        "drive_c",
        "users",
        "steamuser",
        *_CASU_SAVE_SUBPATH,
        "save.sv",
    )


def load_sv_bytes(raw_bytes: bytes) -> dict:
    # errors="replace" keeps busted mod strings from blowing up the whole load
    text = gzip.decompress(raw_bytes).decode("utf-8", errors="replace")
    return json.loads(text)


def dump_sv_bytes(data: dict) -> bytes:
    # game expects compact ASCII JSON with no whitespace
    json_text = json.dumps(data, separators=(",", ":"), ensure_ascii=True)
    return gzip.compress(json_text.encode("ascii"))


def load_sv(path: str) -> dict:
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Save file not found: {path}")

    with open(path, "rb") as f:
        return load_sv_bytes(f.read())


def save_sv(data: dict, path: str, backup: bool = True) -> str:
    if backup and os.path.isfile(path):
        # TODO: keep a couple timestamped backups instead of overwriting .bak every save
        shutil.copy2(path, path + ".bak")

    compressed = dump_sv_bytes(data)

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(compressed)

    return path


def has_backup(path: str) -> bool:
    return os.path.isfile(path + ".bak")


def restore_backup(path: str) -> bool:
    bak_path = path + ".bak"
    if not os.path.isfile(bak_path):
        return False
    shutil.copy2(bak_path, path)
    return True
