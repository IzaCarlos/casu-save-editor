# .sv files are gzipped compact ASCII JSON dumped by Unity's Newtonsoft JsonSerializer

import gzip
import json
import os
import shutil


def get_default_save_path() -> str:
    userprofile = os.environ.get("USERPROFILE", "")
    return os.path.join(
        userprofile, "AppData", "LocalLow", "Orsoniks", "CasualtiesUnknown", "save.sv"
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
