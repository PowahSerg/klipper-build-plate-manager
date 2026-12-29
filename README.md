# Klipper Build Plate Manager (Voron / Mainsail / KlipperScreen)

[![License: MIT](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)
[![Release](https://img.shields.io/badge/Release-v1.0.0-blue.svg)](CHANGELOG.md)
[![Klipper / Kalico](https://img.shields.io/badge/Firmware-Klipper%20%7C%20Kalico-orange.svg)](https://www.klipper3d.org/)
[![Mainsail](https://img.shields.io/badge/UI-Mainsail-00b4d8.svg)](https://docs.mainsail.xyz/)
[![KlipperScreen](https://img.shields.io/badge/Touch-KlipperScreen-10b981.svg)](https://klipperscreen.readthedocs.io/)

A complete, Prusa-style **multi-build-plate manager** for **Klipper / Kalico** printers (built and battle-tested on a **Voron 2.4 350mm** with **Cartographer V3 Touch**, **Mainsail**, and **KlipperScreen**).

It gives every physical build sheet its own persisted Z-offset, validates filament and bed-temperature compatibility *before* your print begins, optionally shifts bed temperatures for CryoGrip / cool plates, and integrates natively into **Mainsail** and **KlipperScreen** with dedicated UI panels.

### Why I Built This

Mostly to **protect me from myself**.

1. **Don't cancel my print — I'm an adult (and also impatient).**
   I wanted the printer to check whether my filament actually belongs on the build plate currently sitting on the bed. If I'm about to print ABS at 110°C on my PEK Rainbow plate, by all means pop up a giant warning telling me I'm an idiot — *but still let me hit **Override and Print Anyway*** if I insist on making questionable life choices.
2. **"Doesn't OrcaSlicer already have build plate types?"**
   Yes! And Orca bakes that plate's Z-offset straight into the `.gcode` file. Which is great right up until you want to reprint that exact same sliced file on a *different* build plate without going back to the slicer. Keeping per-plate offsets (and CryoGrip temp offsets) on the printer means any G-code file works on any compatible plate.
3. **Cartographer Touch finds Z=0, not your preferred squish.**
   I run Cartographer with Touch, so it handles Z-homing on its own — *except* different surfaces still want different amounts of first-layer squish (Smooth PEI vs. Textured PEI vs. PEO/PEK vs. CryoGrip).
4. **No more first-layer-test tax every time I swap sheets.**
   I used to dread swapping build plates because it meant running a first-layer test and babystepping all over again every single time. Now I only have to dial in a plate **the first time I use it**, tap **Save**, and swap plates whenever I feel like it.

### Table of Contents
- [Why I Built This](#why-i-built-this)
- [Visual Overview](#visual-overview)
- [Attribution & Credits](#attribution--credits)
- [How It Works](#how-it-works)
- [Installation on Another Voron / Klipper Printer](#installation-on-another-voron--klipper-printer)
- [Updating via Moonraker / Mainsail (One-Click Updates)](#updating-via-moonraker--mainsail-one-click-updates)
- [Probe-Specific Setup (Cartographer, Beacon, Voron Tap & Dockable Probes)](#probe-specific-setup-cartographer-beacon-voron-tap--dockable-probes)
- [Customizing Your Build Plates](#customizing-your-build-plates)
- [Z-Offset Modes (3 Options — One Variable)](#z-offset-modes-3-options--one-variable)
- [CryoGrip & Cool Plate Automatic Bed Temp Offsets](#cryogrip--cool-plate-automatic-bed-temp-offsets)
- [Migrating an Existing Probe Z-Offset](#migrating-an-existing-probe-z-offset-cartographer-touch--beacon--tap)
- [User Macros Reference](#user-macros-reference)
- [Troubleshooting & FAQ](#troubleshooting--faq)

---

## Visual Overview

### How It Works
![Klipper Build Plate Manager Workflow](docs/images/workflow-diagram.jpg)

### Mainsail Dashboard Panel & Pre-Print Compatibility Prompts
![Mainsail Build Plates Panel and Pre-Print Modals](docs/images/mainsail-prompts.jpg)

### KlipperScreen Native Build Plates Panel
![KlipperScreen Build Plates Panel](docs/images/klipperscreen-panel.jpg)

---

## Attribution & Credits

This project builds on ideas from the Klipper and Voron community:

- **Original Build Sheet Manager Concept:** Inspired by **garethky's** pioneering [Build Sheet Manager & Adjust Live Z](https://klipper.discourse.group/t/build-sheet-manager-adjust-live-z/4013) (`garethky/klipper-voron2.4-config`) and community derivatives such as [Basdiani/Buildplatemanager](https://github.com/Basdiani/Buildplatemanager).
- **Automatic Plate Recognition (Camera Add-On):** Live-tested on a working Voron 2.4 using laser-printed paper labels covered with clear tape — blame **@shorty_au** for making me do this; see [`vision/README.md`](vision/README.md) for 5 global paper-size PDFs, `.3mf` clips, OpenCV detector, and zero-config tag registration.
- **Ecosystem Projects:** Built for [Klipper](https://github.com/Klipper3d/klipper) / [Kalico](https://github.com/KalicoCrew/kalico), [Mainsail](https://github.com/mainsail-crew/mainsail), [KlipperScreen](https://github.com/KlipperScreen/KlipperScreen) (using its official `addons/` loader), and [Cartographer3D](https://cartographer3d.com/) / Beacon / Voron Tap touch probes.

### What Has Been Changed & Improved in This Version

| Area | Original Community Macros | This Version |
|---|---|---|
| **Pre-Print Plate Confirmation** | Passive — relies on remembering to swap the active sheet before starting a print | **Interactive pre-print modal** (`action:prompt_*`) pauses `PRINT_START` while the bed pre-heats and asks you to confirm the installed plate across Mainsail, KlipperScreen, and Mobileraker |
| **Filament & Bed-Temp Safety** | Not checked | **Automatic material & max-bed-temp validation**: normalizes slicer filament names (`PLA+`, `PETG-CF`, `ABS-GF`, `PAHT-CF`, `TPU 95A`, etc.) and flags **Caution** (e.g. PETG/TPU on Smooth PEI needing glue stick) or **Incompatible** (e.g. ABS at `110°C` on an `85°C` PEO/PEK plate) with Swap / Override / Cancel actions |
| **3 Z-Offset Modes (1 Variable)** | Only one Z-offset per plate | Switch between **`'plate_only'`** *(default)*, **`'blanket'`** (one shared filament offset across all plates), or **`'per_plate'`** (unique filament offset per plate) by changing one value (`variable_offset_mode`) — with **zero extra Mainsail macro buttons** |
| **CryoGrip / Cool Plate Temp Offsets** | Requires separate slicer filament profiles or re-slicing | **Optional per-filament `bed_temp_offset`** (e.g. `{'PLA': -20, 'PETG': -20}`): automatically shifts the bed target before `max_bed_temp` validation and `M140`/`M190` so the same PEI-sliced G-code runs cool on CryoGrip plates |
| **KlipperScreen UI** | Relies on raw macros or static `[menu]` entries | **Native GTK `Build Plates` panel add-on** (`addons/build_plates.py`) that dynamically reads your plate registry and `saved_variables`, shows Active Plate / Saved Z / Live Z, and provides Mainsail-style `0.005 / 0.01 / 0.025 / 0.05 mm` Z nudge buttons + one-tap **Save Live Z** — without modifying any KlipperScreen core files |
| **KlipperScreen Fine Tuning** | Stock KlipperScreen only allows 2 Z-babystep intervals (`0.01`, `0.05`) | **Optional `fine_tune_z.py` add-on** expands Fine Tuning to **4 Mainsail-style intervals** (`0.005`, `0.01`, `0.025`, `0.05 mm`) and adds a one-tap **Save to Plate** button right next to `Z+` / `Z-` |
| **Mainsail Integration** | Macros mixed into the general Macros list | **Dedicated `Build Plates` dashboard card** (`scripts/setup-mainsail-panel.py`) with the 4 build plate macros hidden from your general Macros panel |
| **Touch / Tap Probe Safety** | Defaults uncalibrated sheets to `0.000 mm` | **Automatic `SET_GCODE_OFFSET Z=0` safety reset** before homing and before applying the plate offset, **safe `+0.050 mm` default** for any uncalibrated plate (babystep *down* instead of scraping the nozzle), plus documented Cartographer/Beacon sign conversion |
| **Pause / Cancel Safety** | Standard `RESUME` / `CANCEL_PRINT` | **Guarded `RESUME` and `CANCEL_PRINT`**: pressing Resume before picking a plate re-opens the picker; pressing Cancel before picking a plate aborts cleanly without running `PRINT_END` on unhomed axes |
| **Restart-Free Persistence** | Uses `[save_variables]` | Persists `active_plate`, `plate_offset_<key>`, and filament Z-offsets in `saved_variables.cfg` — **no Klipper restart required** when updating offsets |

---

## How It Works

```mermaid
flowchart LR
    A["Slicer Start G-Code<br/>(BED, EXTRUDER, FILAMENT)"] --> B["PRINT_START<br/>M140 heats bed + PAUSE_BASE"]
    B --> C["Interactive Plate Picker<br/>(Mainsail / KlipperScreen)"]
    C --> D{"Compatible &<br/>Effective Bed <= Max?"}
    D -- "Caution / Incompatible" --> E["Warning Modal<br/>Swap / Override / Cancel"]
    E -- "Swap" --> C
    E -- "Override" --> F
    D -- "OK" --> F["_PLATE_CONFIRM<br/>Saves plate + CLEAR_PAUSE + M24<br/>(UI switches to Printing)"]
    F --> G["_PRINT_START_CONTINUE<br/>QGL + Bed Mesh + Touch Home"]
    G --> H["SET_GCODE_OFFSET Z=0<br/>then Z=plate_offset + Purge"]
    H --> I["Print + Live Babystepping"]
    I --> J["SAVE_PLATE_OFFSET<br/>saved_variables.cfg"]
```

### Repository Layout

```text
klipper-build-plate-manager/
├── config/
│   ├── build_plates.cfg                # Core Klipper macros & defaults (symlinked)
│   └── build_plates_user.cfg.example   # User plate & Z-offset mode override template
├── klipperscreen/
│   ├── KlipperScreen.conf.example      # Menu entries & hidden macro list
│   └── addons/
│       ├── build_plates.py             # Native KlipperScreen Build Plates panel
│       └── fine_tune_z.py              # Optional 4-step Fine Tuning Z + Save to Plate
├── examples/
│   ├── printer_cfg_snippet.cfg         # Required [include], [save_variables], [respond]
│   ├── print_start_snippet.cfg         # PRINT_START + _PRINT_START_CONTINUE pattern
│   ├── pause_resume_snippet.cfg        # Guarded RESUME & CANCEL_PRINT macros
│   └── moonraker_conf_snippet.cfg      # Moonraker / Mainsail Update Manager config
├── scripts/
│   └── setup-mainsail-panel.py         # Automated Mainsail dashboard panel setup
├── docs/images/                        # UI mockups & workflow diagram
└── install.sh                          # Safe symlink installer & Moonraker updater setup
```

---

## Installation on Another Voron / Klipper Printer

### Prerequisites
- **Klipper** or **Kalico** with `[save_variables]` and `[respond]` enabled
- **Mainsail** (v2.10+) and/or **KlipperScreen** (recent version with `enable_addons` support)
- `mainsail.cfg` (or `fluidd.cfg`) loaded so `PAUSE_BASE`, `RESUME_BASE`, and `CANCEL_PRINT_BASE` exist

---

### Option A — Quick Install Script (Recommended)

SSH into your printer host (e.g. Raspberry Pi) and run:

```bash
cd ~
git clone https://github.com/PowahSerg/klipper-build-plate-manager.git
cd klipper-build-plate-manager
./install.sh
```

The installer safely:
1. Symlinks `config/build_plates.cfg` to `~/printer_data/config/macros/build_plates.cfg` and creates an update-safe `~/printer_data/config/macros/build_plates_user.cfg` (automatically migrating custom plates if upgrading from a copy-based install, with a timestamped backup).
2. Symlinks `build_plates.py` (and optionally `fine_tune_z.py`) into `~/KlipperScreen/addons/` (gitignored by KlipperScreen so it survives updates).
3. Upgrades an existing copied `detect_plate.py` (if present) to a symlink.
4. Optionally adds `[update_manager klipper-build-plate-manager]` to `~/printer_data/config/moonraker.conf` for one-click updates in Mainsail / Fluidd / KlipperScreen.
5. Optionally runs `scripts/setup-mainsail-panel.py` to create the dedicated **Build Plates** dashboard card in Mainsail.

Then complete **Steps 2–7** below to wire up your `printer.cfg`, `PRINT_START`, `PAUSE`/`RESUME`/`CANCEL_PRINT`, slicer, and `KlipperScreen.conf`.

---

### Option B — Manual Installation (Step by Step)

#### Step 1: Symlink `build_plates.cfg` & Copy `build_plates_user.cfg`
For Moonraker/Mainsail updates, symlink the core macro file and copy the user override template:

```bash
mkdir -p ~/printer_data/config/macros
ln -sfn ~/klipper-build-plate-manager/config/build_plates.cfg ~/printer_data/config/macros/build_plates.cfg
cp ~/klipper-build-plate-manager/config/build_plates_user.cfg.example ~/printer_data/config/macros/build_plates_user.cfg
```

*(Copy-based installs without `build_plates_user.cfg` also continue to work — `build_plates.cfg` keeps sensible defaults and silently skips `build_plates_user.cfg` if absent.)*

#### Step 2: Update `printer.cfg`
Add the following to `~/printer_data/config/printer.cfg` (see [`examples/printer_cfg_snippet.cfg`](examples/printer_cfg_snippet.cfg)):

```ini
# Load build_plates.cfg BEFORE print_start.cfg and pause_resume.cfg
[include macros/build_plates.cfg]

[save_variables]
filename: ~/printer_data/config/saved_variables.cfg

[respond]
default_type: echo
```

*(If `[save_variables]` or `[respond]` already exist in your `printer.cfg`, keep your existing ones — do not duplicate them.)*

#### Step 3: Split `PRINT_START` into `PRINT_START` + `_PRINT_START_CONTINUE`
See [`examples/print_start_snippet.cfg`](examples/print_start_snippet.cfg) for the full template.

1. `PRINT_START` captures `BED`, `EXTRUDER`, `CHAMBER`, and `FILAMENT`, starts bed heating (`M140`), sets `awaiting_plate = True`, pauses the virtual SD card with `PAUSE_BASE`, and calls `_PLATE_PROMPT_SHOW`.
2. `_PLATE_CONFIRM` automatically runs `SET_GCODE_OFFSET Z=0` before calling `_PRINT_START_CONTINUE` (and updates `pending_bed` / `M140` if your plate has a `bed_temp_offset`).
3. `_PRINT_START_CONTINUE` runs your normal homing, heatsoak (`M190 S{target_bed}` using `params.BED|default(bp.pending_bed)|int`), `QUAD_GANTRY_LEVEL` (or `Z_TILT_ADJUST`), `BED_MESH_CALIBRATE`, and final Z0 homing (`CARTOGRAPHER_TOUCH_HOME` / Beacon Contact / Voron Tap).
4. Right after your final Z0 homing (and before purging), force the G-code Z-offset to `0` and then apply the plate's offset:

```gcode
SET_GCODE_OFFSET Z=0
SET_GCODE_OFFSET Z={plate_offset} MOVE=0
RESPOND MSG='{"📏 Applied %s Z offset: %+.4fmm" % (plate_name, plate_offset)}'
```

> **Safety note:** Forcing `SET_GCODE_OFFSET Z=0` before homing and right before applying `{plate_offset}` ensures leftover live babystepping or slicer Z-offsets can never accidentally stack with your plate's saved offset. If you also have a saved probe `z_offset` in `printer.cfg` (e.g. `[cartographer touch_model default]`), see [Migrating an Existing Probe Z-Offset](#migrating-an-existing-probe-z-offset-cartographer-touch--beacon--tap) below.

#### Step 4: Guard `RESUME` and `CANCEL_PRINT`
Add the `awaiting_plate` checks from [`examples/pause_resume_snippet.cfg`](examples/pause_resume_snippet.cfg) to your `RESUME` and `CANCEL_PRINT` macros:
- **`RESUME`:** If `awaiting_plate` is `True`, re-opens `_PLATE_PROMPT_SHOW` instead of resuming without a confirmed plate.
- **`CANCEL_PRINT`:** If `awaiting_plate` is `True`, closes the modal (`action:prompt_end`), turns off heaters, and calls `CANCEL_PRINT_BASE` cleanly without running `PRINT_END` (avoiding moves on unhomed axes).

#### Step 5: Update Slicer Machine Start G-Code
Make sure your slicer passes `FILAMENT` to `PRINT_START`:

- **OrcaSlicer / Bambu Studio:**
  ```gcode
  M104 S0
  M140 S[bed_temperature_initial_layer_single]
  M141 S0
  PRINT_START EXTRUDER=[nozzle_temperature_initial_layer] BED=[bed_temperature_initial_layer_single] CHAMBER=[chamber_temperature] CHAMBER_MINIMAL=[chamber_minimal_temperature] FILAMENT=[filament_type]
  ```
- **PrusaSlicer / SuperSlicer:**
  ```gcode
  M104 S0
  M140 S[first_layer_bed_temperature]
  PRINT_START EXTRUDER=[first_layer_temperature] BED=[first_layer_bed_temperature] CHAMBER=[chamber_temperature] FILAMENT=[filament_type]
  ```

#### Step 6: Set Up Mainsail Dedicated Dashboard Panel
Run the included zero-dependency helper script against your printer's Moonraker URL:

```bash
python3 scripts/setup-mainsail-panel.py --moonraker http://127.0.0.1:7125
```

Or configure it manually in Mainsail:
1. Go to **Settings → Macros → Management** and switch Mode to **Expert**.
2. Create a group named **`Build Plates`** (color: `primary`) and add: `SELECT_PLATE`, `SAVE_PLATE_OFFSET`, `SET_PLATE_OFFSET`, `LIST_PLATES`.
3. Put your remaining everyday macros in a separate **`Macros`** group (excluding those 4 macros).
4. Under **Settings → Dashboard**, place **Build Plates** where you want it.

#### Step 7: Set Up KlipperScreen Native Panel & Optional 4-Step Z Fine Tuning
1. Symlink [`klipperscreen/addons/build_plates.py`](klipperscreen/addons/build_plates.py) (and optionally [`klipperscreen/addons/fine_tune_z.py`](klipperscreen/addons/fine_tune_z.py)) into `~/KlipperScreen/addons/`:
   ```bash
   mkdir -p ~/KlipperScreen/addons
   ln -sfn ~/klipper-build-plate-manager/klipperscreen/addons/build_plates.py ~/KlipperScreen/addons/build_plates.py
   ln -sfn ~/klipper-build-plate-manager/klipperscreen/addons/fine_tune_z.py ~/KlipperScreen/addons/fine_tune_z.py
   ```
2. Enable add-ons in KlipperScreen: **Settings → Enable Add-ons** (sets `enable_addons = True` in `KlipperScreen.conf`).
3. Add the menu entries from [`klipperscreen/KlipperScreen.conf.example`](klipperscreen/KlipperScreen.conf.example) **above** the `#~# --- Do not edit below this line ---` marker in `~/printer_data/config/KlipperScreen.conf`:
   ```ini
   [menu __main build_plates]
   name: Build Plates
   icon: bed-level
   panel: build_plates

   [menu __print build_plates]
   name: Build Plates
   icon: bed-level
   panel: build_plates
   ```
4. Hide the 4 raw macros under `[displayed_macros Printer]` in `KlipperScreen.conf`:
   ```ini
   #~# select_plate = False
   #~# save_plate_offset = False
   #~# set_plate_offset = False
   #~# list_plates = False
   ```
5. Restart **Klipper** and **KlipperScreen**.

---

## Updating via Moonraker / Mainsail (One-Click Updates)

`install.sh` sets up symlinks and offers to register this repository with Moonraker's `[update_manager]` so you can update directly from **Mainsail → Settings → Update Manager**, **Fluidd**, or **KlipperScreen**.

### Manual `moonraker.conf` Entry
Add the snippet from [`examples/moonraker_conf_snippet.cfg`](examples/moonraker_conf_snippet.cfg) to `~/printer_data/config/moonraker.conf` and restart Moonraker:

```ini
[update_manager klipper-build-plate-manager]
type: git_repo
channel: dev
path: ~/klipper-build-plate-manager
origin: https://github.com/PowahSerg/klipper-build-plate-manager.git
primary_branch: main
managed_services: klipper
```

- **Channels:** Use `channel: dev` (default) to receive every commit pushed to `main`, or switch to `channel: beta` / `channel: stable` to only update on tagged releases (e.g. `v1.0.0`).
- **Automatic restarts:** Moonraker pulls the latest commit through the symlinks and automatically restarts **Klipper** to reload macros. If a release updates the KlipperScreen add-ons, restart **KlipperScreen** from the Power menu afterward.
- **Migrating an older copy-based install:** Simply run:
  ```bash
  cd ~/klipper-build-plate-manager
  git pull
  ./install.sh
  ```
  The installer backs up your existing `macros/build_plates.cfg`, automatically migrates your custom `variable_offset_mode`, `variable_filament_offsets`, `variable_plates`, and `variable_plate_order` into `macros/build_plates_user.cfg`, switches your files to symlinks, and registers the Moonraker update entry.

---

## Probe-Specific Setup (Cartographer, Beacon, Voron Tap & Dockable Probes)

> [!WARNING]
> **Untested Alternative Probe Configurations:** This macro suite has **only been live-tested on a Voron 2.4 with Cartographer V3 Touch**. The **Beacon**, **Voron Tap**, and **Dockable Probe (Klicky / Euclid / Unklicky)** configurations below are **untested** and provided as starting templates — please watch your first homing/probing sequence and first layer closely (finger on E-stop!) and open an issue or PR if any adjustments are needed.

The core build plate macros work with any Klipper probe — only the homing/probing block inside `_PRINT_START_CONTINUE` (see [`examples/print_start_snippet.cfg`](examples/print_start_snippet.cfg)) and how you handle your baseline probe `z_offset` differ.

### Option 1: Cartographer V3 (Touch + Scan)
- **`_PRINT_START_CONTINUE` sequence:**
  ```gcode
  M109 S150
  QUAD_GANTRY_LEVEL           # Or Z_TILT_ADJUST
  G28 Z
  BED_MESH_CALIBRATE ADAPTIVE=1
  CARTOGRAPHER_TOUCH_HOME
  SET_GCODE_OFFSET Z=0
  SET_GCODE_OFFSET Z={plate_offset} MOVE=0
  ```
- **Baseline `z_offset`:** Set `[cartographer touch_model default]` `z_offset = 0.0` (remember Cartographer's inverted sign — see [Migrating an Existing Probe Z-Offset](#migrating-an-existing-probe-z-offset-cartographer-touch--beacon--tap) below) so all per-plate squish lives in `saved_variables.cfg`.

### Option 2: Beacon (Contact & Proximity Scan)
- **`_PRINT_START_CONTINUE` sequence (Beacon Contact — recommended):**
  ```gcode
  M109 S150
  G28 Z METHOD=CONTACT CALIBRATE=1
  QUAD_GANTRY_LEVEL           # Or Z_TILT_ADJUST
  BED_MESH_CALIBRATE ADAPTIVE=1
  G28 Z METHOD=CONTACT CALIBRATE=0
  SET_GCODE_OFFSET Z=0
  SET_GCODE_OFFSET Z={plate_offset} MOVE=0
  ```
- **Baseline `z_offset`:**
  - **Beacon Contact:** Remove any hardcoded thermal-expansion `SET_GCODE_OFFSET Z_ADJUST=...` from `PRINT_START` (or bake it into each plate's saved offset) so per-plate offsets live cleanly in `saved_variables.cfg`.
  - **Beacon Proximity / Scan-only (no Contact):** Calibrate your baseline Beacon model on your primary sheet (`BEACON_CALIBRATE`), then store per-plate differences (including steel/coating thickness differences) in each plate's saved Z-offset.

### Option 3: Voron Tap
- **`_PRINT_START_CONTINUE` sequence:**
  ```gcode
  M109 S150                   # Required: keep nozzle <= 150C so Tap doesn't damage the bed
  QUAD_GANTRY_LEVEL           # Or Z_TILT_ADJUST
  G28 Z
  BED_MESH_CALIBRATE ADAPTIVE=1
  SET_GCODE_OFFSET Z=0
  SET_GCODE_OFFSET Z={plate_offset} MOVE=0
  ```
- **Baseline `z_offset` (Important!):** **Keep your normal calibrated `[probe] z_offset` in `printer.cfg`** (typically negative on Tap, representing optical switch travel — do **not** set `[probe] z_offset` to `0.0`). Your per-plate `plate_offset_<key>` then acts as the small fine-tuning squish delta (e.g. `-0.030` to `+0.050 mm`) on top of Tap's baseline.

### Option 4: Dockable Probes (Klicky / Euclid / Unklicky / MagProbe)
- **`_PRINT_START_CONTINUE` sequence:**
  ```gcode
  Attach_Probe_Lock           # Or ATTACH_PROBE
  QUAD_GANTRY_LEVEL           # Or Z_TILT_ADJUST
  G28 Z
  BED_MESH_CALIBRATE ADAPTIVE=1
  # CALIBRATE_Z               # Only if using klipper_z_calibration (see note below)
  Dock_Probe_Unlock           # Or DOCK_PROBE
  SET_GCODE_OFFSET Z=0
  SET_GCODE_OFFSET Z={plate_offset} MOVE=0
  ```
- **Baseline `z_offset`:**
  - **Standard Z-endstop or probe-as-Z-endstop (without `klipper_z_calibration`):** Keep your normal `[stepper_z] position_endstop` or `[probe] z_offset` in `printer.cfg`, and apply `SET_GCODE_OFFSET Z=0` followed by `SET_GCODE_OFFSET Z={plate_offset} MOVE=0` after docking the probe. *(Note: if using a fixed physical Z-endstop pin instead of probe-as-Z-endstop, any thickness difference between build plates is simply captured in each plate's saved `plate_offset_<key>`.)*
  - **If using `klipper_z_calibration` (`CALIBRATE_Z`):** `CALIBRATE_Z` itself sets the live G-code Z-offset (`homing_origin.z`). Do **not** run `SET_GCODE_OFFSET Z=0` *after* `CALIBRATE_Z` (it is already cleared before `G28`). Instead, replace the final two `SET_GCODE_OFFSET` lines with `SET_GCODE_OFFSET Z_ADJUST={plate_offset} MOVE=0` so the plate's delta stacks cleanly on top of `CALIBRATE_Z`, and adjust per-plate deltas with `SET_PLATE_OFFSET` rather than `SAVE_PLATE_OFFSET`.

---

## Customizing Your Build Plates

Every build plate lives inside `[gcode_macro _BUILD_PLATES]` in `macros/build_plates_user.cfg` (or `build_plates.cfg` on legacy copy-based installs) in two variables:
1. **`variable_plates`** — a dictionary mapping each plate's unique lowercase key (e.g. `'cryogrip_frostbite'`) to its rules.
2. **`variable_plate_order`** — a list of those exact keys controlling the order buttons appear in Mainsail and KlipperScreen.

> **Important:** Whenever you add a new plate to `variable_plates`, make sure you also add its key to `variable_plate_order` — otherwise it won't show up in the picker or `LIST_PLATES`.

### Plate Entry Fields

| Field | Required? | Description |
|---|---|---|
| `name` | Yes | Friendly display name shown on Mainsail prompt buttons and KlipperScreen tiles (e.g. `'CryoGrip Frostbite'`). |
| `max_bed_temp` | Yes | Maximum safe bed temperature in `°C`. If the effective bed temp exceeds this, the printer flags **Incompatible**. |
| `compatible` | Yes | List of filament families that print cleanly with no special prep. |
| `caution` | Yes | Dictionary of `{'FAMILY': 'Warning message'}` for materials that need glue stick, release agent, or extra care (use `{}` if none). |
| `bed_temp_offset` | Optional | Dictionary of `{'FAMILY': delta_C}` to automatically shift the slicer's bed temp for cool/CryoGrip plates (e.g. `{'PLA': -20, 'PETG': -20}`). Omit or use `{}` for standard plates. |

**How filament family names work:** Slicer filament names are automatically normalized before checking `compatible`, `caution`, and `bed_temp_offset`:
- `PLA`, `PLA+`, `PLA-CF`, `PLA Silk` → **`PLA`**
- `PETG`, `PETG-CF`, `PET` → **`PETG`**
- `ABS`, `ABS+`, `ABS-GF`, `HIPS` → **`ABS`**
- `ASA`, `ASA-CF` → **`ASA`**
- `TPU`, `TPU 95A`, `TPE`, `FLEX` → **`TPU`**
- `PC`, `PC-CF`, `PC-ABS` → **`PC`**
- `PA`, `PA6-CF`, `PA12`, `PAHT-CF`, `NYLON` → **`PA`**
- Any other filament name is matched verbatim (uppercase), so you can add custom families like `'PVB'` or `'PCTG'` directly if you print them.
- Any filament family **not** listed in `compatible` or `caution` is automatically flagged as **Incompatible** (with an **Override and Print Anyway** button if you're feeling brave).

### Clear Example: Configuring Different Kinds of Plates

Here is a complete example showing how to configure several popular plate types — Textured PEI, Smooth PEI, BIQU CryoGrip Frostbite, BIQU CryoGrip Glacier, and Holographic PEO/PEK — all side by side:

```ini
variable_plates: {
    'textured_pei': {
        'name': 'Textured PEI',
        'max_bed_temp': 120,
        'compatible': ['PLA', 'PETG', 'ABS', 'ASA', 'TPU', 'PC', 'PA'],
        'caution': {},
    },
    'smooth_pei': {
        'name': 'Smooth PEI',
        'max_bed_temp': 120,
        'compatible': ['PLA', 'ABS', 'ASA'],
        'caution': {
            'PETG': 'PETG can bond permanently to Smooth PEI — apply glue stick/release agent first.',
            'TPU': 'TPU can tear Smooth PEI — apply glue stick/release agent first.',
            'PC': 'PC can over-adhere to Smooth PEI — apply glue stick/release agent first.',
            'PA': 'Nylon/PA needs glue stick on Smooth PEI for reliable adhesion/release.',
        },
    },
    'cryogrip_frostbite': {
        'name': 'CryoGrip Frostbite',
        'max_bed_temp': 70,
        'compatible': ['PLA', 'PETG'],
        'caution': {},
        'bed_temp_offset': {'PLA': -20, 'PETG': -20},
    },
    'cryogrip_glacier': {
        'name': 'CryoGrip Glacier',
        'max_bed_temp': 120,
        'compatible': ['PLA', 'PETG', 'ABS', 'ASA', 'TPU', 'PC', 'PA'],
        'caution': {},
        'bed_temp_offset': {'PLA': -15, 'PETG': -15},
    },
    'pek_rainbow': {
        'name': 'PEK Rainbow',
        'max_bed_temp': 85,
        'compatible': ['PLA', 'PETG', 'TPU'],
        'caution': {},
    },
}
variable_plate_order: ['textured_pei', 'smooth_pei', 'cryogrip_frostbite', 'cryogrip_glacier', 'pek_rainbow']
```

**After editing `build_plates.cfg`:**
1. Save and restart Klipper (`RESTART`).
2. Both the pre-print prompt and the KlipperScreen **Build Plates** panel read `variable_plates` and `variable_plate_order` dynamically — no Python edits needed!
3. Any brand-new plate automatically defaults to a safe **`+0.050 mm`** Z-offset until you run your first test print and tap **Save to Plate** (or set it manually with `SET_PLATE_OFFSET PLATE=cryogrip_frostbite OFFSET=0.020`).

---

## Z-Offset Modes (3 Options — One Variable)

Switch between all **3 Z-offset modes** by changing **one single value** (`variable_offset_mode`) near the top of `[gcode_macro _BUILD_PLATES]` in `build_plates.cfg`:

```ini
# Change this ONE value to switch between the 3 modes:
#   'plate_only' (DEFAULT) | 'blanket' | 'per_plate'
variable_offset_mode: 'plate_only'
```

### Quick Comparison of the 3 Modes

| Mode | What Z-Offset Is Applied? | Best For | Example |
|---|---|---|---|
| **`'plate_only'`** *(Default)* | `plate_offset` only | Most users — simplest setup, one Z-offset per build plate | Textured PEI is always `+0.050 mm` for every filament |
| **`'blanket'`** | `plate_offset + filament_offset[family]` | Wanting one shared nudge for a filament across **all** plates | PETG always adds `+0.020 mm` on Textured PEI, Smooth PEI, and PEO |
| **`'per_plate'`** | `plate_offset + plate_filament_offset[plate][family]` | Wanting a different filament nudge on **each** build plate | PETG adds `+0.020 mm` on Textured PEI, but `+0.040 mm` on Smooth PEI with glue stick |

> **Zero Mainsail Clutter:** All 3 modes use the **exact same 4 macros** (`SELECT_PLATE`, `SAVE_PLATE_OFFSET`, `SET_PLATE_OFFSET`, `LIST_PLATES`). There are no extra filament macro buttons cluttering Mainsail in `plate_only` mode — filament offsets are simply optional `FILAMENT=` parameters on `SET_PLATE_OFFSET` and `SAVE_PLATE_OFFSET`.

### How to Set & Save Offsets in Each Mode

- **In `'plate_only'` mode (default):**
  - Dial in a plate once, then tap **Save Live Z** or run `SAVE_PLATE_OFFSET` (or set manually with `SET_PLATE_OFFSET PLATE=textured_pei OFFSET=0.05`).
- **In `'blanket'` mode:**
  - Set defaults in `variable_filament_offsets` in `build_plates.cfg`, or update live with no restart:
    ```gcode
    SET_PLATE_OFFSET FILAMENT=PETG OFFSET=0.02
    SET_PLATE_OFFSET FILAMENT=TPU OFFSET=0.03
    ```
  - Or babystep during a print and run `SAVE_PLATE_OFFSET FILAMENT=1` to save the live difference (`live Z - base plate Z`) as the blanket offset for the current filament.
- **In `'per_plate'` mode:**
  - Optionally set defaults inside any plate entry in `variable_plates` (`'filament_z_offset': {'PETG': 0.04}`), or update live with no restart:
    ```gcode
    SET_PLATE_OFFSET PLATE=smooth_pei FILAMENT=PETG OFFSET=0.04
    ```
  - Or babystep during a print and run `SAVE_PLATE_OFFSET FILAMENT=1` to save the live difference for that specific plate + filament.
- **No double-counting:** When a filament offset is active during a print, `SAVE_PLATE_OFFSET` (without `FILAMENT=`) automatically subtracts the active filament offset before saving the plate's base Z-offset.

---

## CryoGrip & Cool Plate Automatic Bed Temp Offsets

> [!WARNING]
> **Untested Feature Disclaimer:** Automatic per-plate bed temperature offsets (`bed_temp_offset`) have **not been live-tested on a printer yet** because I do not own a CryoGrip or other low-temp build plate. The macro logic and Jinja2 templates have been validated syntactically, but please keep an eye on your bed target temperature in Mainsail/KlipperScreen on your first print and open an issue if you run into any quirks!

Cool / high-adhesion plates (like **BIQU CryoGrip Pro Frostbite**, **CryoGrip Pro Glacier**, or **Cool Plate SuperTack**) grip PLA and PETG at much lower bed temperatures than standard PEI. With `bed_temp_offset`, you can keep slicing with your normal PEI filament profiles (e.g. PLA at `60°C`, PETG at `80°C`) and still reprint the exact same G-code on a CryoGrip sheet:

- **How it works:**
  1. Add `'bed_temp_offset': {'PLA': -20, 'PETG': -20}` to your CryoGrip plate entry in `variable_plates`.
  2. When you select that plate before a print, `_PLATE_SELECT` computes the effective bed temp (`60°C - 20°C = 40°C` for PLA, `80°C - 20°C = 60°C` for PETG; clamped at `0°C` and skipped if the slicer requested `0°C`).
  3. The `max_bed_temp` safety check validates against the **effective** bed temp — so PETG sliced at `80°C` drops to `60°C` and passes cleanly on a `70°C`-max Frostbite plate, while ABS at `110°C` (no offset) is still flagged as **Incompatible**.
  4. `_PLATE_CONFIRM` immediately sends `M140 S{effective_bed}`, updates `pending_bed`, and passes `BED={effective_bed}` and `BED_OFFSET={bed_offset}` to `_PRINT_START_CONTINUE` so `M190` waits for the lowered temperature.
  5. Filaments not listed in `bed_temp_offset` (e.g. ABS/ASA on a Glacier plate) keep their normal slicer bed temperature untouched.
- **Slicer tip for layer 2+:** Keep **First Layer** and **Other Layers** bed temperatures identical in your slicer filament profile (e.g. `60°C` / `60°C`). If they differ, the slicer emits a second `M140` at Layer 2 that would reset the bed back to the un-offset slicer temperature.

---

## Migrating an Existing Probe Z-Offset (Cartographer Touch / Beacon / Tap)

For **Cartographer Touch** and **Beacon Contact**, your base touch offset should be `0.0` so all per-plate squish lives in `saved_variables.cfg`. *(For **Voron Tap** or **Dockable Probes**, keep your normal calibrated `[probe] z_offset` / `[stepper_z] position_endstop` in `printer.cfg` — see [Probe-Specific Setup](#probe-specific-setup-cartographer-beacon-voron-tap--dockable-probes) above.)*

1. **Important Sign Check (Cartographer Touch):**
   In Cartographer's `touch_mode.py`, `contact_z = trigger_pos - model.z_offset`. That means a Cartographer `touch_model` `z_offset = -0.05` raises the nozzle `+0.05 mm` above physical touch.
   - When setting `[cartographer touch_model default]` `z_offset = 0.0`, save **`+0.050`** to your current plate (`SET_PLATE_OFFSET PLATE=textured_pei OFFSET=0.05`) to keep the exact same physical nozzle height.
2. **Uncalibrated Plates Default to `+0.050 mm`:**
   Any plate without a saved offset defaults to `+0.050 mm` so the first print on a new sheet starts slightly high rather than scraping the surface.
3. **Calibrating a New Sheet:**
   - Start a first-layer test print and select the new sheet in the prompt.
   - Babystep down in Mainsail or KlipperScreen (**Fine Tuning** with `0.005 / 0.01 / 0.025 / 0.05 mm` steps) until the first layer is dialed in.
   - Tap **Save to Plate** (or run `SAVE_PLATE_OFFSET`) — saved immediately with no restart required!

---

## Automatic Build Plate Recognition (Optional Camera Add-On)

> [!TIP]
> **Live-Tested on a Real Voron 2.4:** Verified on a working Voron 2.4 350 mm using a **laser-printed paper label with a piece of clear tape over it** on the front build-plate ear — no multi-color 3D printer required!

Automatic camera-based plate recognition is **100% opt-in** (printers without a camera continue using the standard manual picker with zero extra dependencies):

- **Print a label:** Ready-to-print 1:1 scale laser PDFs for **A4**, **US Letter**, **US Legal**, **JIS B5**, and **A5** live in [`vision/printable/`](vision/printable/) (plus multi-color OrcaSlicer `.3mf` clips in [`vision/models/3mf/`](vision/models/3mf/)).
- **Enable with one command:** Run `./vision/install-auto-detect.sh` on your Klipper host — it installs OpenCV + `gcode_shell_command`, verifies your webcam snapshot URL, auto-discovers your chamber LEDs (or prompts you to enter them if none are found), and wires `PRINT_START` to `_PLATE_START_PICKER`.
- **Toggle ON / OFF anytime (no Klipper restart required):**
  - `AUTO_PLATE_DETECT ENABLE=0` — disables automatic camera scanning immediately (`PRINT_START` reverts to the manual plate picker).
  - `AUTO_PLATE_DETECT ENABLE=1` — re-enables automatic scanning immediately.
  - `AUTO_PLATE_DETECT` — prints current status (`ENABLED`, `DISABLED`, or `NOT INSTALLED`).
  - To hard-disable/remove from Klipper, simply comment out `[include macros/auto_plate_detect.cfg]` in `printer.cfg` (`_PLATE_START_PICKER` falls back to the manual picker with zero errors).
- **Full guide, LED customization, and label sheets:** See [`vision/README.md`](vision/README.md).

---

## User Macros Reference

| Macro | Purpose |
|---|---|
| `SELECT_PLATE` | Opens the interactive plate picker anytime while idle |
| `SAVE_PLATE_OFFSET [PLATE=<key>] [FILAMENT=1\|<type>]` | Saves the current live `homing_origin.z` to the active plate (or add `FILAMENT=1` to save the live delta to the current filament in `'blanket'`/`'per_plate'` mode) |
| `SET_PLATE_OFFSET OFFSET=<mm> [PLATE=<key>] [FILAMENT=<type>]` | Manually sets a plate's base Z-offset (e.g. `SET_PLATE_OFFSET PLATE=smooth_pei OFFSET=0.035`) or a filament Z-offset (e.g. `SET_PLATE_OFFSET FILAMENT=PETG OFFSET=0.02`) |
| `LIST_PLATES` | Prints the active Z-offset mode, all configured plates, saved Z-offsets, bound camera tags, max bed temps, and compatible filaments |
| `AUTO_PLATE_DETECT [ENABLE=0\|1]` | Shows status or toggles automatic camera plate recognition ON/OFF without restarting Klipper |
| `SCAN_PLATE` | Manually triggers a webcam scan (turns on configured chamber lights, reads strip, registers or selects plate) |
| `CLEAR_PLATE_TAG TAG_ID=<N>` | Unbinds a saved camera tag ID so the next scan prompts to register it to a new plate |

---

## Troubleshooting & FAQ

- **KlipperScreen says `Panel build_plates does not exist`:**
  Make sure **Enable Add-ons** is turned on in KlipperScreen (**Settings → Enable Add-ons**, or `enable_addons = True` in `KlipperScreen.conf`), `build_plates.py` is inside `~/KlipperScreen/addons/`, and KlipperScreen has been restarted. Check `~/printer_data/logs/KlipperScreen.log` for `Addon loaded: build_plates`.
- **`Unknown command:"PAUSE_BASE"` or `CANCEL_PRINT_BASE`:**
  Ensure `[include mainsail.cfg]` (or `fluidd.cfg`) is loaded in `printer.cfg` *before* `build_plates.cfg`, `print_start.cfg`, and `pause_resume.cfg`.
- **Will updating KlipperScreen delete the add-ons?**
  No — `~/KlipperScreen/addons/` is gitignored by KlipperScreen specifically for third-party add-ons, and neither add-on modifies any core KlipperScreen file.
- **Will updating `build_plates.cfg` wipe my saved Z-offsets or custom plates?**
  No — offsets live in `~/printer_data/config/saved_variables.cfg` under `plate_offset_<key>`, and your custom plate definitions, order, Z-offset mode, and default filament offsets live in `~/printer_data/config/macros/build_plates_user.cfg` (outside Git). As long as you keep the same plate key (e.g. `textured_pei`), both persist across Moonraker/Mainsail updates and restarts. Note: edit `macros/build_plates_user.cfg`, not the symlinked `macros/build_plates.cfg` (editing the symlinked file dirties the repo and can block Moonraker updates).
- **Can I use this with Fluidd or Mobileraker?**
  Yes! The pre-print `action:prompt_*` modals work natively in Mainsail, Fluidd, KlipperScreen, and Mobileraker. Only `scripts/setup-mainsail-panel.py` is Mainsail-specific.

---

## License

MIT License — see [`LICENSE`](LICENSE).
