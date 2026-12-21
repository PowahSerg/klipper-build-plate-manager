# Changelog

All notable changes to **Klipper Build Plate Manager** will be documented in this file.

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
