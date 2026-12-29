# Changelog

All notable changes to **Klipper Build Plate Manager** will be documented in this file.

## [Unreleased]

### Added
- **Moonraker / Mainsail Update Manager Support:**
  - Added [`examples/moonraker_conf_snippet.cfg`](examples/moonraker_conf_snippet.cfg) (`[update_manager klipper-build-plate-manager]`) for one-click updates in Mainsail, Fluidd, and KlipperScreen (`managed_services: klipper`).
  - Added [`config/build_plates_user.cfg.example`](config/build_plates_user.cfg.example) and automatic optional `[include build_plates_user.cf[g]]` at the end of `config/build_plates.cfg` so user plate definitions, Z-offset mode, and default filament offsets stay outside Git and survive updates.

### Changed
- **`install.sh` & `vision/install-auto-detect.sh`:**
  - Switched from copying (`cp`) to symlinking (`ln -sfn`) `config/build_plates.cfg`, KlipperScreen add-ons, and `vision/detect_plate.py` so Moonraker `git pull` updates apply immediately.
  - Added automatic migration of custom `variable_offset_mode`, `variable_filament_offsets`, `variable_plates`, and `variable_plate_order` from legacy copy-based `build_plates.cfg` files into `macros/build_plates_user.cfg` (with backup and Klipper-syntax validation).
  - `install.sh` now prompts to register `[update_manager klipper-build-plate-manager]` in `moonraker.conf` (with backup) and supports `-y`/`--yes`, `--moonraker`, `--moonraker-conf`, and `--skip-mainsail-panel`.
  - Set executable git file mode (`100755`) on `install.sh` so running it never dirties the repo under Moonraker.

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
