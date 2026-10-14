# Casualties Unknown Save Editor

A fast, lightweight Python GUI for editing `.sv` save files from **Casualties Unknown** (by Orsoniks).

---

## How `.sv` Files Work

In Casualties Unknown (`SaveSystem.cs`):
1. **Serialization**: Game state (`SaveInfo` class containing player body, limbs, items, world settings, etc.) is serialized to JSON using `Newtonsoft.Json` (`JsonConvert.SerializeObject(saveInfo, Formatting.None)`).
2. **Compression**: The raw JSON string is compressed via **GZip** (`System.IO.Compression.GZipStream`) using `Encoding.ASCII`.
3. **Location**: By default, Windows saves are stored at:
   ```text
   %USERPROFILE%\AppData\LocalLow\Orsoniks\CasualtiesUnknown\save.sv
   ```

To read in Python:
```python
import gzip, json

with open("save.sv", "rb") as f:
    save_dict = json.loads(gzip.decompress(f.read()).decode("ascii"))
```

To write in Python:
```python
with open("save.sv", "wb") as f:
    json_bytes = json.dumps(save_dict, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    f.write(gzip.compress(json_bytes))
```

---

## Features

- **Drag & Drop**: Drag any `.sv` file directly into the window from Explorer.
- **One-Click Active Save**: Click `Load Active Game Save` to automatically find and open your current run's save file.
- **Unmark Cheated**: Toggles `cheatedSave = False` to re-enable Steam achievements and remove the cheated warning.
- **Full Heal**: Instantly restores Blood Volume, Oxygen, Consciousness, Hunger, Thirst, Stamina, Energy, and cures shock/infections.
- **Limb Repair**: Heals skin and muscle, sets fractures and dislocations, stops bleeding, and removes shrapnel across all 15 limbs.
- **Storage Container Tracking**:
  - Automatically traces which items are inside which container (e.g. `Inside bigpack (back)`, `Inside gravbag (Slot 3)`, `Inside belt (belt)`).
  - Visual hierarchy indicators (`↳ Inside bigpack (back)`) and Container filter dropdown to view contents of specific containers.
- **Liquid Container Support (LRD, Syringes, Bottles, Bloodbags)**:
  - Detects liquid containers (`lrd`, `makeshiftlrd`, `waterbottle`, `streptokinase`, `bloodbag`, etc.).
  - Shows liquid type, amount, and capacity (e.g. `lrdserum (75.0 / 75 ml)`) instead of misleading condition percentages.
  - Allows selecting from all 75 game liquids, adjusting liquid amounts, and one-click Refill/Empty buttons.
  - "Repair & Refill All" also refills all liquid containers.
- **Smart Autofill**:
  - Spawning or moving items automatically autofills native wear slots (e.g. `bigpack` -> `back`), default liquid types, and full capacities.
  - Choosing a container destination automatically assigns the correct slot and wear slot.
- **Raw JSON Editor**:
  - Direct formatted text view for editing *any* field in the save file.
  - Search / Find Next.
  - Prettify / Minify buttons.
  - Syntax check before applying changes.
- **Safety First**: Automatically creates a `.bak` backup copy whenever you save. Has a `Restore .bak` button.

---

## Quick Start

### 1. Requirements
- Python 3.10+
- PyQt6

```bash
pip install -r requirements.txt
```

### 2. Run
```bash
python main.py
```
Or open a specific file directly:
```bash
python main.py "C:\path\to\save.sv"
```

### 3. Running Tests
```bash
pytest
```
