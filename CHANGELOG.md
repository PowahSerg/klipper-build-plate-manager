# Changelog

All notable changes to **Klipper Build Plate Manager** will be documented in this file.

## [v1.1.0] - 2027-01-02

### Added
- **Automatic Camera Plate Recognition (`vision/`):**
  - Opt-in webcam binary strip scanner (`detect_plate.py`) with anchor-to-anchor auto-span, multi-band decoding, daytime brightness passes, and zero-config tag registration stored in `saved_variables.cfg`.
  - Instant `AUTO_PLATE_DETECT ENABLE=0|1` toggle (no Klipper restart required).
  - Pre-scan homing (`variable_home_before_scan: "xy"`) and automatic chamber LED discovery in `SCAN_PLATE` so the toolhead clears the label and lighting stays consistent.
  - Ready-to-print global paper PDFs (A4, US Letter, US Legal, JIS B5, A5), OrcaSlicer `.3mf` clips/labels, and **Brother P-touch 12 mm TZe** labels (PDF, 180 dpi PNG, SVG, and native `.lbx` files).
  - Zero-dependency P-touch label generators (`vision/generate_ptouch_12mm_labels.py` and `vision/generate_ptouch_lbx.py`) supporting `--config`, `--plates`, `--tags`, and `--output-dir` (defaulting to `~/build_plate_labels_12mm/` so Moonraker Update Manager stays clean).
- **Moonraker / Mainsail Update Manager Support:**
  - Added [`examples/moonraker_conf_snippet.cfg`](examples/moonraker_conf_snippet.cfg) (`[update_manager klipper-build-plate-manager]`) for one-click updates in Mainsail, Fluidd, and KlipperScreen (`managed_services: klipper`).
  - Added [`config/build_plates_user.cfg.example`](config/build_plates_user.cfg.example) and optional `[include build_plates_user.cf[g]]` so custom plate definitions, Z-offset mode, and default filament offsets survive updates.
- **HelixScreen Plugin:** Added the `build-plates` Lua plugin under `helixscreen/`.
- **Mainsail Prompt Polish:** Added HEX button colors and two-step cancel confirmation in the plate picker.

### Changed
- **`install.sh` & `vision/install-auto-detect.sh`:**
  - Switched from copying (`cp`) to symlinking (`ln -sfn`) `config/build_plates.cfg`, KlipperScreen add-ons, and `vision/detect_plate.py` so Moonraker `git pull` updates apply right away.
  - Added automatic migration of legacy user variables into `macros/build_plates_user.cfg` (with backup and validation).
  - `install.sh` now offers to add `[update_manager klipper-build-plate-manager]` to `moonraker.conf` and supports `-y`/`--yes`, `--moonraker`, `--moonraker-conf`, and `--skip-mainsail-panel`.
  - Tracked `install.sh` as executable (`100755`) so running it doesn't dirty the repo.

## [v1.0.0] - 2026-12-21

### Added
- **Core Klipper Macro Suite (`config/build_plates.cfg`):**
  - Pre-print interactive plate picker (`action:prompt_*`) supporting Mainsail, Fluidd, KlipperScreen, and Mobileraker.
  - Filament family normalization (`PLA+`, `PETG-CF`, `ABS-GF`, `PAHT-CF`, `TPU 95A`, etc.) and max-bed-temperature compatibility checks with **Caution** / **Incompatible** warning modals and Swap / Override / Cancel actions.
  - Per-plate Z-offsets persisted in `saved_variables.cfg` without Klipper restarts, with a safe `+0.050 mm` default for uncalibrated plates.
  - User macros: `SELECT_PLATE`, `SAVE_PLATE_OFFSET`, `SET_PLATE_OFFSET`, and `LIST_PLATES`.
- **Native KlipperScreen Add-ons (`klipperscreen/addons/`):**
  - `build_plates.py`: Dedicated GTK Build Plates panel with live Active Plate / Saved Z / Live Z header, dynamic 2-column plate grid, `0.005 / 0.01 / 0.025 / 0.05 mm` Z step selector, and one-tap **Save Live Z** / **Zero Z**.
  - `fine_tune_z.py`: Optional Fine Tuning panel enhancement adding 4 Mainsail-style Z-babystep intervals (`0.005 / 0.01 / 0.025 / 0.05 mm`) and a one-tap **Save to Plate** button.
- **Mainsail Dashboard Setup (`scripts/setup-mainsail-panel.py`):**
  - Zero-dependency Python helper to configure a dedicated **Build Plates** dashboard card in Mainsail via Moonraker's database API while hiding the raw build plate macros from the general Macros card.
- **Installer & Examples:**
  - `install.sh` for safe one-step file installation on Klipper hosts.
  - Ready-to-use `printer.cfg`, `PRINT_START`, `PAUSE`/`RESUME`/`CANCEL_PRINT`, and `KlipperScreen.conf` integration snippets.
