# Experimental: Automatic Build Plate Recognition

> [!WARNING]
> **Experimental Feature (Untested on Live Hardware):** This branch adds camera-based automatic build plate recognition using a slim 3D-printed binary block strip. It is currently experimental and has not yet been live-tested on a printer — feedback and PRs welcome!
>
> **Attribution:** Blame **@shorty_au** for making me build this.

---

## How the Zero-Config Registration Workflow Works

Instead of hand-editing a mapping table every time you print a new tag, you just **clip the strip onto your build plate** and scan it (or start a print):

```mermaid
flowchart LR
    A["PRINT_START / SCAN_PLATE"] --> B["detect_plate.py<br/>Reads 54x8mm Binary Strip"]
    B -- "Tag ID Found" --> C{"Tag ID in<br/>saved_variables.cfg?"}
    C -- "Yes (Known)" --> D["_PLATE_SELECT<br/>Auto-starts if OK<br/>Warns if Incompatible!"]
    C -- "No (New Tag)" --> E["Same Picker Modal:<br/>'New plate label detected<br/>(Tag #N) — which plate is this?'"]
    E --> F["User Taps Plate<br/>Saved in saved_variables.cfg"]
    F --> D
    B -- "No Tag Detected" --> G["_PLATE_PROMPT_SHOW<br/>Standard Manual Picker"]
```

- **First time you attach a new strip:** Klipper pops up the exact same plate picker screen used in `PRINT_START` with:
  > **"New plate label detected (Tag #N) — which plate is this?"**
  Tap the plate once → it saves `plate_tag_<N> = '<plate_key>'` in `saved_variables.cfg` (no Klipper restart needed) and immediately continues your print (including filament/bed-temp safety checks!).
- **Every print after that:**
  - **Compatible plate:** Auto-confirmed with **zero clicks**.
  - **Incompatible plate (e.g. ABS on PEK Rainbow):** Still pops up the **Plate Incompatible!** warning modal so it can tell you you're an idiot and let you Swap / Override / Cancel.
  - **Camera can't see a tag:** Cleanly falls back to the normal manual plate picker so a print never stalls.
- **Moving a clip to a different sheet later?** Run `CLEAR_PLATE_TAG TAG_ID=<N>` in the console — next scan will prompt to register it again.

---

## 1. Print Your Slim Binary Block Strips (Ready-to-Print OrcaSlicer `.3mf`)

All **15 clip tags** and **15 flat bottom-plate labels** are pre-generated in [`vision/models/3mf/`](models/3mf/) with multi-color extruders already assigned (**Filament 1 = Matte White ASA**, **Filament 2 = Matte Black ASA**):

| File / Folder | What It Is | Footprint |
|---|---|---|
| [`models/3mf/all_15_clips_plate.3mf`](models/3mf/all_15_clips_plate.3mf) | All 15 front-lip U-channel clips on one build plate | `54 × 8 × 3.55 mm` each |
| [`models/3mf/all_15_bottom_labels_plate.3mf`](models/3mf/all_15_bottom_labels_plate.3mf) | All 15 flat adhesive bottom-plate labels on one build plate | `54 × 8 × 1.60 mm` each |
| [`models/3mf/clips/`](models/3mf/clips/) | Individual front-lip clips (`plate_tag_01.3mf` … `plate_tag_15.3mf`) | `54 × 8 × 3.55 mm` |
| [`models/3mf/bottom_labels/`](models/3mf/bottom_labels/) | Individual flat bottom labels (`plate_tag_bottom_01.3mf` … `plate_tag_bottom_15.3mf`) | `54 × 8 × 1.60 mm` |

- **Drag & drop into OrcaSlicer:** Both colors (`White_Base` = Extruder 1, `Black_Pattern` = Extruder 2) load pre-assigned onto your own printer/filament profiles with no profile overwrite prompts.
- **Double-sided build plates:** Clip a top tag (`plate_tag_01.3mf`) onto the front lip and stick a flat bottom label (`plate_tag_bottom_02.3mf`) onto the opposite side of the front ear with 3M 468MP transfer tape or RTV silicone — flipping the sheet automatically presents the other ID.
- **Filament:** Print in **matte white + matte black ASA or ABS** (handles 110°C+ beds and avoids chamber LED glare).
- **Custom plate thickness?** Edit [`plate_tag_clip.scad`](plate_tag_clip.scad) or re-run `python3 vision/generate_3mf_labels.py`.

### Option B — Laser-Printable Cut-Out Labels (No Multi-Color 3D Printer Needed)

Ready-to-print **1:1 exact millimeter scale** sheets for any monochrome or color laser printer live in [`vision/printable/`](printable/):

| File | Paper Size | Contents |
|---|---|---|
| [`printable/plate_labels_A4.pdf`](printable/plate_labels_A4.pdf) | **A4** (`210 × 297 mm`) | 2 copies of all 15 tags (`#01`–`#15`), 100 mm calibration ruler, external crop marks |
| [`printable/plate_labels_Letter.pdf`](printable/plate_labels_Letter.pdf) | **US Letter** (`8.5 × 11 in`) | 2 copies of all 15 tags (`#01`–`#15`), 100 mm calibration ruler, external crop marks |
| [`printable/plate_labels_A4.svg`](printable/plate_labels_A4.svg) | **A4** (Vector SVG) | Editable vector version at exact `mm` scale |

- **Print settings:** Print at **100% / Actual Size** (disable *"Fit to Page"*) and verify the `100 mm` ruler at the top of the sheet.
- **Cutting:** Cut cleanly along the **external corner crop marks** (do not trim into the white quiet zone — `detect_plate.py` expects the full `54.0 × 8.0 mm` white outer rectangle with its `2.0 mm` left/right and `1.5 mm` top/bottom white margins).
- **Recommended media:** **Matte white laser polyester/vinyl sticker paper** (handles 110–120°C beds and avoids chamber LED glare), or plain matte laser paper affixed to the cool front build-plate ear with clear matte tape or Kapton.
- **Regenerate anytime:** `python3 vision/generate_printable_labels.py` (zero external dependencies).

### Chamber Lighting During `PRINT_START`

For reliable camera detection, **turn chamber lights to bright, static neutral white** (e.g. `80–100%` white, no dim/pulsing red or purple heating LED effects) and pause briefly (`G4 P500`) for webcam auto-exposure to settle *before* `SCAN_PLATE` runs. Let your heating/homing LED effects take over inside `_PRINT_START_CONTINUE` once the plate is confirmed.

---

## 2. One-Command Automated Install (Zero Manual Config)

SSH into your Klipper host (Raspberry Pi) and run:

```bash
cd ~/klipper-build-plate-manager
git checkout experimental/automatic-plate-recognition
chmod +x vision/install-auto-detect.sh
./vision/install-auto-detect.sh
```

The installer automatically:
1. Checks Moonraker and **aborts safely** if a print is currently running or paused.
2. Installs `python3-opencv` and `python3-numpy` if missing.
3. Installs Klipper's **`gcode_shell_command`** extension (from local KIAUH or official GitHub) if missing.
4. Copies `detect_plate.py` into `~/printer_data/config/scripts/` and updates `macros/build_plates.cfg` while **preserving your existing custom `variable_plates` list**.
5. Auto-detects your Crowsnest webcam snapshot URL and generates `macros/auto_plate_detect.cfg`.
6. Safely adds required `[include ...]` / `[save_variables]` / `[respond]` entries to `printer.cfg` **above `#*# <--- SAVE_CONFIG --->`** (with timestamped backups).
7. Automatically updates `_PLATE_PROMPT_SHOW` → `SCAN_PLATE` inside your `PRINT_START` macro (with a backup).
8. Restarts Klipper and runs a quick live camera dry-run test.

*(Optional flags: `--camera-url <url>`, `--moonraker <url>`, `--roi x,y,w,h`, `--no-restart`.)*

---

## 3. Manual / Custom Testing

To test framing or tune a Region of Interest (`--roi x,y,w,h`) from SSH:

```bash
python3 ~/printer_data/config/scripts/detect_plate.py \
  --camera-url http://127.0.0.1/webcam/?action=snapshot \
  --test \
  --debug-image /tmp/plate_debug.jpg
```

Run `LIST_PLATES` in Mainsail/KlipperScreen anytime to see each plate's saved Z-offset, bed temp offsets, and bound `Tag: #N`.
