import gzip
import json
import os
import shutil


def get_default_save_path() -> str:
    userprofile = os.environ.get("USERPROFILE", "")
    return os.path.join(
        userprofile, "AppData", "LocalLow", "Orsoniks", "CasualtiesUnknown", "save.sv"
    )


def load_sv(path: str) -> dict:
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Save file not found: {path}")

    with open(path, "rb") as f:
        raw_bytes = f.read()

    decompressed = gzip.decompress(raw_bytes)
    text = decompressed.decode("utf-8", errors="replace")
    return json.loads(text)


def save_sv(data: dict, path: str, backup: bool = True) -> str:
    if backup and os.path.isfile(path):
        bak_path = path + ".bak"
        shutil.copy2(path, bak_path)

    # game uses newtonsoft formatting.none + ascii
    json_text = json.dumps(data, separators=(",", ":"), ensure_ascii=True)
    raw_bytes = json_text.encode("ascii")
    compressed = gzip.compress(raw_bytes)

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
