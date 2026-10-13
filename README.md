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
- **Inventory Editor**:
  - Filter/search inventory.
  - Autocomplete dropdown with all 301 game items extracted from game assets.
  - Set condition, slot, wear slot, label.
  - "Repair All Items (100%)" button.
  - Add, duplicate, and delete items (automatically keeping `itemComponents` synced).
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
