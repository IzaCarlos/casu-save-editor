# Casualties Unknown Save Editor

Desktop PyQt6 editor for Casualties Unknown (`.sv`) save files. Exposes player vitals, limbs, inventory/containers, world/run settings, and a raw JSON editor with a built-in linter.

## Requirements

- Python 3.10+
- `PyQt6`

```bash
pip install -r requirements.txt
```

## Running

```bash
python main.py
```

You can also pass a save file directly:

```bash
python main.py path/to/save.sv
```

Or launch upload-only mode (no automatic local folder lookup):

```bash
python main.py --upload-only
```
Alternatively:
```bash
python main_upload.pys
```

## Usage

- **Opening saves**: Pick a slot from the top dropdown, drag and drop a `.sv` file onto the window, or click **Open .sv File...**.
  - **Windows**: looks in `%USERPROFILE%\AppData\LocalLow\Orsoniks\CasualtiesUnknown` by default.
  - **Linux (Proton / Wine)**: scans Wine prefixes and Steam `compatdata` folders automatically, or you can point **Settings** / **Saves Folder** to the prefix folder manually.
- **Tabs**:
  - **Overview**: species, stats, vitals, blood/toxins, skills, and current layer.
  - **Limbs**: interactive paperdoll plus per-limb health, fractures, splints, prosthetics, tourniquets, and timers.
  - **Items**: container tree, liquid stacks, batteries, magazines/guns, plushie variants, and item spawner.
  - **Run Settings**: unlocks/recipes and run flags.
  - **Raw JSON**: direct text editor with syntax/schema lint diagnostics, search, prettify, and minify.
- **Saving**: Saving writes a `.bak` copy alongside the original `.sv` file first; **Restore .bak** reverts it.

## Tests

```bash
pytest
```

Look man this isn't a SaaS, okay?