---
description: Guardrails and validation workflow for PowahSerg/klipper-build-plate-manager.
---

# Klipper Build Plate Manager — Rules

## Core Guardrails

1. **4 Public Macros Max:** Keep top-level macros in `config/build_plates.cfg` strictly to `SELECT_PLATE`, `SAVE_PLATE_OFFSET`, `SET_PLATE_OFFSET`, `LIST_PLATES` (plus `AUTO_PLATE_DETECT` / `SCAN_PLATE` when vision is enabled). Fold optional params (e.g. `FILAMENT=`) into existing macros.
2. **Single-Variable Modes & Plain Comments:** Default multi-mode features to the simplest mode (`variable_offset_mode: 'plate_only'`), expose settings as top-level `variable_*` entries, and keep comments concise.
3. **Untested Disclaimers:** Mark anything not live-tested on Voron 2.4 350mm + Cartographer V3 Touch (e.g. CryoGrip `bed_temp_offset`, Beacon, Tap, Dockable Probes) with `[!WARNING]`.
4. **Preserve `SAVE_CONFIG` & User Plates:** Install scripts must back up modified files, insert includes above `#*# <--- SAVE_CONFIG --->`, keep user overrides in `build_plates_user.cfg`, and abort if `print_stats.state` is `printing` or `paused`.
5. **Sync `SCAN_PLATE` Templates:** Update all three together: `examples/auto_detect_snippet.cfg`, `vision/install-auto-detect.sh`, and `vision/README.md`.

## Klipper / Jinja2 / 3MF Pitfalls

- Never put literal `#` inside Klipper G-code strings or multi-line `variable_*` dict/list literals (stripped as inline comments).
- Never nest `'\''` inside single-quoted `RESPOND MSG='...'`.
- Force `SET_GCODE_OFFSET Z=0` before homing and before applying `{plate_offset}`; subtract `applied_filament_offset` in `SAVE_PLATE_OFFSET` mid-print.
- Omit `Metadata/project_settings.config` from generated `.3mf` files so OrcaSlicer imports without profile-overwrite prompts.

## Pre-Commit Validation

```bash
python3 -c "import configparser, jinja2; env=jinja2.Environment(); [env.parse(cp[s]['gcode']) for p in ['config/build_plates.cfg','examples/print_start_snippet.cfg','examples/pause_resume_snippet.cfg','examples/auto_detect_snippet.cfg'] for cp in [configparser.ConfigParser(interpolation=None)] if cp.read(p) for s in cp.sections() if 'gcode' in cp[s]]; print('OK')"
bash -n install.sh vision/install-auto-detect.sh
python3 -m py_compile vision/detect_plate.py vision/generate_3mf_labels.py scripts/setup-mainsail-panel.py
```
