# Automatic Build Plate Recognition (Camera + Binary Strip)

> [!TIP]
> **Live-Tested on Real Hardware:** Verified on a working **Voron 2.4 350 mm** using a **plain laser-printed paper label with a piece of clear tape over it** on the front build-plate ear — no multi-color 3D printer or special sticker media required!
>
> **Attribution:** Blame **@shorty_au** for making me build this.

Automatic plate recognition is **100% opt-in** (manual plate picking remains the default for printers without a camera) and can be toggled ON or OFF anytime with a single command (`AUTO_PLATE_DETECT ENABLE=0` / `ENABLE=1`) — no Klipper restart required.

---

## How the Zero-Config Registration Workflow Works

Instead of hand-editing a mapping table every time you label a plate, just **apply a label strip to your build plate** and start a print (or run `SCAN_PLATE`):

```mermaid
flowchart LR
    A["PRINT_START -> _PLATE_START_PICKER"] --> T{"Auto-Detect<br/>Installed & Enabled?"}
    T -- "No (Disabled / Manual)" --> G["_PLATE_PROMPT_SHOW<br/>Standard Manual Picker"]
    T -- "Yes" --> B["SCAN_PLATE -> detect_plate.py<br/>Turns on neutral-white lights + reads strip"]
    B -- "Tag ID Found" --> C{"Tag ID in<br/>saved_variables.cfg?"}
    C -- "Yes (Known)" --> D["_PLATE_SELECT<br/>Auto-starts if OK<br/>Warns if Incompatible!"]
    C -- "No (New Tag)" --> E["Same Picker Modal:<br/>'New plate label detected<br/>(Tag N) — which plate is this?'"]
    E --> F["User Taps Plate<br/>Saved in saved_variables.cfg"]
    F --> D
    B -- "No Tag / Camera Offline" --> G
```

- **First time you scan a new label:** Klipper opens the same build plate picker with:
  > **"New plate label detected (Tag N) — which plate is this?"**
  Tap the plate once → saved as `plate_tag_<N> = '<plate_key>'` in `saved_variables.cfg` (no Klipper restart needed) and immediately continues your print.
- **Every print after that:**
  - **Compatible plate:** Auto-confirmed with **zero clicks** (`CLEAR_PAUSE` + `M24` flips the UI straight to **Printing**).
  - **Incompatible plate (e.g. ABS on PEK Rainbow):** Still pops up the **Plate Incompatible!** warning modal so you can Swap / Override / Cancel.
  - **No label visible or camera offline:** Cleanly falls back to the standard manual plate picker so a print never stalls.
- **Re-assigning a label later?** Run `CLEAR_PLATE_TAG TAG_ID=<N>` in the console — next scan will prompt to register it again.

---

## 1. Choose Your Labels (Laser Paper or 3D-Printed `.3mf`)

### Option A — Laser-Printable Paper Labels *(Fastest & Live-Tested on Voron 2.4)*

Ready-to-print **1:1 exact millimeter scale** vector PDFs for all major global paper sizes live in [`vision/printable/`](printable/):

| File | Paper Size | Region / Standard | Contents |
|---|---|---|---|
| [`printable/plate_labels_A4.pdf`](printable/plate_labels_A4.pdf) | **A4** (`210 × 297 mm`) | EU, AU, UK, Asia, Global (ISO) | 2 sets of all 15 tags (`#01`–`#15`), 100 mm ruler, crop marks |
| [`printable/plate_labels_Letter.pdf`](printable/plate_labels_Letter.pdf) | **US Letter** (`8.5 × 11 in`) | US, Canada, Mexico | 2 sets of all 15 tags (`#01`–`#15`), 100 mm ruler, crop marks |
| [`printable/plate_labels_Legal.pdf`](printable/plate_labels_Legal.pdf) | **US Legal** (`8.5 × 14 in`) | US / North America | 2 sets of all 15 tags (`#01`–`#15`), 100 mm ruler, crop marks |
| [`printable/plate_labels_JIS_B5.pdf`](printable/plate_labels_JIS_B5.pdf) | **JIS B5** (`182 × 257 mm`) | Japan / East Asia | 2 sets of all 15 tags (`#01`–`#15`), 100 mm ruler, crop marks |
| [`printable/plate_labels_A5.pdf`](printable/plate_labels_A5.pdf) | **A5** (`148 × 210 mm`) | Compact ISO | 1 set of all 15 tags (`#01`–`#15`), 100 mm ruler, crop marks |
| [`printable/plate_labels_A4.svg`](printable/plate_labels_A4.svg) | **A4** (Vector SVG) | Editable vector source | Exact `mm` scale |

- **Print settings:** Print at **100% / Actual Size** (disable *"Fit to Page"*) and verify the `100 mm` ruler at the top of the sheet.
- **How to mount (live-tested on Voron 2.4):** Cut along the outer crop marks (keeping the white border around the black blocks) and stick onto the front build-plate ear with a **piece of clear tape** over the label — or print on matte white laser polyester/vinyl sticker paper for 110–120 °C beds.
- **Regenerate anytime:** `python3 vision/generate_printable_labels.py` (zero external dependencies).

### Option B — Multi-Color 3D-Printed Strips (Ready-to-Print OrcaSlicer `.3mf`)

All **15 front-lip clips** and **15 flat bottom-plate labels** are pre-generated in [`vision/models/3mf/`](models/3mf/) (**Filament 1 = Matte White ASA**, **Filament 2 = Matte Black ASA**):

| File / Folder | What It Is | Footprint |
|---|---|---|
| [`models/3mf/all_15_clips_plate.3mf`](models/3mf/all_15_clips_plate.3mf) | All 15 front-lip U-channel clips on one build plate | `54 × 8 × 3.55 mm` each |
| [`models/3mf/all_15_bottom_labels_plate.3mf`](models/3mf/all_15_bottom_labels_plate.3mf) | All 15 flat adhesive bottom-plate labels on one build plate | `54 × 8 × 1.60 mm` each |
| [`models/3mf/clips/`](models/3mf/clips/) | Individual front-lip clips (`plate_tag_01.3mf` … `plate_tag_15.3mf`) | `54 × 8 × 3.55 mm` |
| [`models/3mf/bottom_labels/`](models/3mf/bottom_labels/) | Individual flat bottom labels (`plate_tag_bottom_01.3mf` … `plate_tag_bottom_15.3mf`) | `54 × 8 × 1.60 mm` |

### Option C — Brother P-touch 12 mm TZe Tape *(Clean, Durable & Ready-to-Print)*

If you have a Brother P-touch printer (tested on a **PT-P710BT** with **12 mm white TZe tape**, e.g. `TZe-M231` matte or `TZe-231` laminated), you can print crisp 54 × 12 mm labels with the binary strip on top and human-readable text underneath. The text sits safely below `detect_plate.py`'s scan bands, so it won't interfere with detection.

Pre-built files for all 15 tags (`#01`–`#15`) are in [`vision/printable/ptouch_12mm/`](printable/ptouch_12mm/):

- **`number_only/`** — `#01` through `#15` (multi-page PDF, 180 dpi PNGs, SVGs).
- **`name_and_number/`** — `#01 Textured PEI`, `#02 Smooth PEI`, etc. (default plate names).
- **`lbx/`** — Native **Brother P-touch Editor 6** `.lbx` files (both combined 15-sheet files and individual tag files) with embedded 1:1 uncompressed strip bitmaps and editable text.

#### Generating Custom Labels (Update-Manager-Safe)

Both scripts have **zero external dependencies** and write to `~/build_plate_labels_12mm/` by default so running them on your Klipper host never leaves untracked files inside the repo (keeping Moonraker Update Manager clean).

```bash
# 1. Generate PDF, 180 dpi PNG, and SVG labels using your own build_plates_user.cfg
python3 vision/generate_ptouch_12mm_labels.py \
  --config ~/printer_data/config/macros/build_plates_user.cfg

# 2. Or pass plate names inline and only generate specific tags
python3 vision/generate_ptouch_12mm_labels.py \
  --plates "1:Textured PEI,2:Smooth PEI,3:Satin PEI" \
  --tags 1-3

# 3. Generate native P-touch Editor 6 (.lbx) files the same way
python3 vision/generate_ptouch_lbx.py \
  --config ~/printer_data/config/macros/build_plates_user.cfg

# Optional: choose a custom output folder
python3 vision/generate_ptouch_12mm_labels.py --output-dir ~/my-labels
```

**Printing tips:**
- Use **white tape with black print** (matte `TZe-M231` reduces glare under chamber LEDs compared to glossy `TZe-231`).
- Stick the label squarely along the front build-plate ear and leave the white border around the black blocks intact.
- When printing from PDF, choose **100% / Actual Size** on 12 mm tape (disable scaling).

---

## 2. One-Command Automated Install

SSH into your Klipper host (Raspberry Pi) and run:

```bash
cd ~/klipper-build-plate-manager
chmod +x vision/install-auto-detect.sh
./vision/install-auto-detect.sh
```

The installer automatically:
1. Checks Moonraker and **aborts safely** if a print is currently running or paused.
2. Installs `python3-opencv` and `python3-numpy` if missing.
3. Installs Klipper's **`gcode_shell_command`** extension (from local KIAUH or GitHub) if missing.
4. Symlinks `detect_plate.py` into `~/printer_data/config/scripts/` (so Moonraker updates keep it current) and ensures `macros/build_plates.cfg` is symlinked and update-safe (migrating any legacy custom `variable_plates` to `macros/build_plates_user.cfg`).
5. **Verifies your Crowsnest webcam snapshot URL** (prompts for a custom URL if no webcam responds on standard ports).
6. **Auto-discovers your chamber LEDs** across your Klipper configs (excluding toolhead/logo/StealthBurner LEDs):
   - 1 light found → auto-configured.
   - Multiple lights found → shows a numbered picker.
   - No light found → asks you to enter your Klipper light section (e.g. `neopixel Daybreak`, `output_pin caselight`, `led chamber_light`, or `macro LIGHTS_ON`) or press **Enter** to skip.
7. Generates `macros/auto_plate_detect.cfg`, adds `[include macros/auto_plate_detect.cfg]` above `SAVE_CONFIG` in `printer.cfg`, wires `PRINT_START` → `_PLATE_START_PICKER`, restarts Klipper, and runs a live camera dry-run test.

*(Optional CLI flags: `--camera-url <url>`, `--moonraker <url>`, `--roi x,y,w,h`, `--light "<type> <name>"`, `--no-light`, `--no-restart`.)*

---

## 3. Enabling, Disabling & Customizing Chamber Lights

### Instant On / Off Toggle (No Klipper Restart Required)

| Console Command | Effect |
|---|---|
| `AUTO_PLATE_DETECT` | Shows whether automatic camera detection is currently **ENABLED**, **DISABLED**, or **NOT INSTALLED** |
| `AUTO_PLATE_DETECT ENABLE=0` | **Disables** automatic scanning immediately — `PRINT_START` reverts to the manual plate picker (saved in `saved_variables.cfg`) |
| `AUTO_PLATE_DETECT ENABLE=1` | **Re-enables** automatic scanning immediately |

- **Hard disable / remove from Klipper:** Simply comment out `[include macros/auto_plate_detect.cfg]` in `printer.cfg` and restart Klipper. Because `PRINT_START` uses `_PLATE_START_PICKER`, commenting out that one include cleanly falls back to the manual picker with zero `Unknown command` errors.

### Accessible Pre-Scan Homing & Chamber Lighting Configuration (No Jinja Edits Needed)

At the top of `macros/auto_plate_detect.cfg`, edit these simple variables to clear the toolhead out of the camera's view and match your printer's lighting:

```ini
[gcode_macro SCAN_PLATE]
# Pre-scan homing (prevents the toolhead from blocking the front plate label)
variable_home_before_scan: "xy"    # "xy" (default: G28 X Y / rear park), "xyz" (full G28 + rear park), or "none"
variable_park_z: 0                 # Only used with "xyz" (e.g. 50 lifts gantry to Z=50mm before scanning)

# Chamber lighting
variable_light_type: "auto"        # "auto", "neopixel", "led", "output_pin", "macro", or "none"
variable_light_name: ""            # e.g. "Daybreak", "caselight", "chamber_lights", or macro name
variable_light_brightness: 0.85    # 0.0 - 1.0 (neutral white for RGB/neopixel/led; PWM duty for output_pin)
variable_light_settle_ms: 500      # Camera auto-exposure settle delay (ms)
```

- **`"xy"` (default):** Runs `G28 X Y` (or moves straight to rear X/Y max if already homed) + `M400` before snapping a photo — pulling the toolhead to the back-right corner without probing Z early.
- **`"xyz"`:** Runs full `G28`, optionally lifts Z to `park_z`, and parks at rear X/Y max + `M400`.
- **`"none"`:** Skips all motion before scanning.
- Set `variable_light_type: "none"` if your printer has no chamber lights (zero errors, zero delay).
- Set `variable_light_type: "macro"` and `variable_light_name: "YOUR_LIGHT_MACRO"` to call any custom lighting macro before scanning.

---

## 4. Manual / Custom Testing

```bash
python3 ~/printer_data/config/scripts/detect_plate.py \
  --camera-url http://127.0.0.1/webcam/?action=snapshot \
  --test \
  --debug-image /tmp/plate_debug.jpg
```

Run `LIST_PLATES` in Mainsail/KlipperScreen anytime to see each plate's saved Z-offset, bed temp offsets, and bound `Tag N`.
