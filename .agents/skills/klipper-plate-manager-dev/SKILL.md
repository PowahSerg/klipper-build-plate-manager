---
name: klipper-plate-manager-dev
description: >-
  Use this skill when editing, validating, or releasing changes to
  PowahSerg/klipper-build-plate-manager (Klipper macros, vision auto-detect
  scripts, installers, or OrcaSlicer 3MF label generators).
---

# Klipper Build Plate Manager Development & Validation Runbook

Follow this checklist whenever modifying macros, installers, or vision assets in
`PowahSerg/klipper-build-plate-manager`.

## 1. Keep Synced Files Aligned
- **Changes to `SCAN_PLATE`:** Update all three locations together:
  1. `examples/auto_detect_snippet.cfg`
  2. The `SCAN_PLATE` heredoc inside `vision/install-auto-detect.sh`
  3. The variable table in `vision/README.md`
- **Changes to `config/build_plates.cfg`:**
  - Verify public (non-`_`) macros remain minimal (no extra Mainsail buttons for optional modes).
  - Never include `#` inside Klipper G-code strings or `'\''` inside single-quoted `RESPOND MSG='...'`.
  - Keep `config/build_plates_user.cfg.example` and `README.md` in sync.

## 2. Run Automated Validation Before Committing
```bash
# Validate Klipper INI, Python literals, Jinja2 templates, and no '#' in RESPOND strings
python3 -c "
import configparser, jinja2
env = jinja2.Environment()
for path in [
    'config/build_plates.cfg',
    'examples/print_start_snippet.cfg',
    'examples/pause_resume_snippet.cfg',
    'examples/auto_detect_snippet.cfg',
]:
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(path)
    for sec in cp.sections():
        if 'gcode' in cp[sec]:
            code = cp[sec]['gcode']
            env.parse(code)
            for line in code.splitlines():
                if 'RESPOND ' in line and '#' in line:
                    raise AssertionError(f'Inline # in RESPOND ({path} {sec}): {line}')
print('Klipper configs & Jinja2 OK')
"

# Validate shell installers and Python scripts
bash -n install.sh vision/install-auto-detect.sh
python3 -m py_compile vision/detect_plate.py vision/generate_3mf_labels.py scripts/setup-mainsail-panel.py
```

## 3. Update Handoff & Disclaimers
- Add `[!WARNING]` untested disclaimers for any feature not live-tested on Voron 2.4 + Cartographer V3 Touch.
- Refresh `HANDOFF.md` after merging PRs or shipping major features.
