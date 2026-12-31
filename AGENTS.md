---
description: Project architecture, Klipper macro guardrails, Mainsail UI rules, and validation workflow for klipper-build-plate-manager.
---

# AGENTS.md — Klipper Build Plate Manager

This file defines the workspace conventions, Klipper-specific guardrails, and verification steps for **`PowahSerg/klipper-build-plate-manager`**.

## Repository Map

- `config/build_plates.cfg` — Core Klipper macros (`_BUILD_PLATES`, `_PLATE_PROMPT_SHOW`, `_PLATE_SELECT`, `_PLATE_CONFIRM`, tag registration, and the 4 public user macros).
- `config/build_plates_user.cfg.example` — Update-safe user plate overrides template (symlinked install keeps user edits out of `build_plates.cfg`).
- `examples/` — Integration templates: `print_start_snippet.cfg`, `pause_resume_snippet.cfg`, `printer_cfg_snippet.cfg`, `auto_detect_snippet.cfg`, `moonraker_conf_snippet.cfg`.
- `vision/` — Camera-based automatic plate recognition: `detect_plate.py`, `install-auto-detect.sh`, `plate_tag_clip.scad`, `generate_3mf_labels.py`, `generate_printable_labels.py`, `models/3mf/`, `printable/`, and `vision/README.md`.
- `klipperscreen/` — Native KlipperScreen GTK add-ons (`build_plates.py`, `fine_tune_z.py`) and `KlipperScreen.conf.example`.
- `helixscreen/` — HelixScreen Lua plugin (`plugins/build-plates/`).
- `scripts/setup-mainsail-panel.py` — Configures the dedicated Mainsail **Build Plates** dashboard card via Moonraker DB API.
- `install.sh` — Main installer with Moonraker Update Manager symlink support.

## Core Design & UX Guardrails

1. **Zero Mainsail Clutter (4 Public Macros Max):**
   - Keep public (non-`_`) macros in `config/build_plates.cfg` strictly to: `SELECT_PLATE`, `SAVE_PLATE_OFFSET`, `SET_PLATE_OFFSET`, `LIST_PLATES` (plus optional `AUTO_PLATE_DETECT` / `SCAN_PLATE` only when vision is enabled).
   - Do **not** add extra top-level macro buttons for optional or mode-specific features — fold them into optional parameters on existing macros (e.g., `FILAMENT=` on `SET_PLATE_OFFSET` / `SAVE_PLATE_OFFSET`) and hide unused mode output in `LIST_PLATES`.
2. **Single-Variable Mode Switching:**
   - Multi-mode features must default to the simplest behavior (`variable_offset_mode: 'plate_only'`) and switch via a single, clearly commented variable at the top of the macro.
3. **Plain-English Comments & Accessible Configs:**
   - Write simple, easy-to-understand English comments in all `.cfg` and `.sh` files. Expose user-tunable settings as top-level `variable_*` entries so users never need to edit Jinja2 logic.
4. **Honest Untested Disclaimers:**
   - The author's reference printer is a **Voron 2.4 350mm with Cartographer V3 Touch** and standard PEI/PEO/PEK sheets.
   - Any feature or probe template not live-tested on that hardware (e.g. CryoGrip `bed_temp_offset`, Beacon, Voron Tap, Dockable Probes) **must** carry an explicit `[!WARNING]` untested disclaimer.
5. **Preserve `SAVE_CONFIG` & User Plates:**
   - Install scripts must always back up modified files with timestamps, insert includes **above** `#*# <---------------------- SAVE_CONFIG ---------------------->`, and check Moonraker `print_stats.state` to abort if `printing` or `paused`.
6. **Keep Duplicated Templates in Sync:**
   - Whenever updating `SCAN_PLATE`, update **all three**: `examples/auto_detect_snippet.cfg`, the heredoc in `vision/install-auto-detect.sh`, and `vision/README.md`.

## Klipper / Jinja2 Syntax Pitfalls (Hard-Won Lessons)

- **Never put `#` inside Klipper G-code strings** (e.g. `RESPOND MSG='... Tag #5 ...'`): Klipper strips `#` and everything after it as an inline comment. Write `Tag 5` or `Tag %d` instead.
- **Never nest escaped single quotes (`'\''`) inside single-quoted `RESPOND MSG='...'` strings.**
- **Never put `#` comment lines inside multi-line `variable_*` Python dict/list literals** in `.cfg` files.
- **Prevent double-counting Z-offsets:** Always force `SET_GCODE_OFFSET Z=0` before homing and before applying `{plate_offset}`, and subtract `applied_filament_offset` inside `SAVE_PLATE_OFFSET` when a print is active.
- **OrcaSlicer `.3mf` imports:** Omit `Metadata/project_settings.config` when generating multi-color `.3mf` models so OrcaSlicer imports geometry + `Metadata/model_settings.config` extruder assignments directly onto the user's own printer/filament profiles without profile-overwrite prompts.

## Required Validation Before Committing

Run these checks after editing macros, scripts, or 3MF generators:

```bash
# 1. Validate Klipper INI parsing, Python literals, and Jinja2 syntax
python3 -c "
import configparser, jinja2
env = jinja2.Environment()
for path in ['config/build_plates.cfg', 'examples/print_start_snippet.cfg', 'examples/pause_resume_snippet.cfg', 'examples/auto_detect_snippet.cfg']:
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(path)
    for sec in cp.sections():
        if 'gcode' in cp[sec]:
            env.parse(cp[sec]['gcode'])
print('Klipper configs & Jinja2 OK')
"

# 2. Validate shell scripts and Python scripts
bash -n install.sh vision/install-auto-detect.sh
python3 -m py_compile vision/detect_plate.py vision/generate_3mf_labels.py scripts/setup-mainsail-panel.py
```
