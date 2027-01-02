# Handoff — Klipper Build Plate Manager

**Last Updated:** 2026-12-31  
**Repository:** `PowahSerg/klipper-build-plate-manager` (`https://github.com/PowahSerg/klipper-build-plate-manager`)  
**Current Branch / HEAD:** `main` @ `f6a0209`  
**Reference Hardware:** Voron 2.4 350mm (`Purple24`) with Cartographer V3 Touch, Mainsail, KlipperScreen / HelixScreen, and Crowsnest chamber cam.

---

## 1. Current State of `main`

All major features from PRs #1, #2, #3, and the live-tested camera recognition work are now merged into `main`:

- **Core Build Plate Manager (`config/build_plates.cfg`, `config/build_plates_user.cfg.example`)**
  - Pre-print interactive plate picker (`_PLATE_PROMPT_SHOW`) with filament normalization and `max_bed_temp` safety checks (Caution / Incompatible modals with Swap / Override / Cancel).
  - **3 Z-Offset Modes via one variable (`variable_offset_mode`):** `'plate_only'` *(default)*, `'blanket'`, and `'per_plate'`.
  - **Zero Mainsail clutter:** Kept strictly to 4 public macros (`SELECT_PLATE`, `SAVE_PLATE_OFFSET`, `SET_PLATE_OFFSET`, `LIST_PLATES`); filament offsets are optional `FILAMENT=` parameters on `SET_PLATE_OFFSET` and `SAVE_PLATE_OFFSET`.
  - **Z-offset safety reset:** Automatic `SET_GCODE_OFFSET Z=0` in `_PLATE_CONFIRM` before `_PRINT_START_CONTINUE` and right before applying `{plate_offset}`.
  - **CryoGrip / Cool plate `bed_temp_offset`:** Shifts bed target before `max_bed_temp` checks and `M140`/`M190` *(marked untested — author does not own a cool plate)*.
  - **Update-safe user overrides:** `install.sh` symlinks repo-managed files and preserves user plates in `macros/build_plates_user.cfg` for Moonraker/Mainsail Update Manager (`examples/moonraker_conf_snippet.cfg`).
- **Automatic Build Plate Recognition (`vision/`, `examples/auto_detect_snippet.cfg`)**
  - Live-tested on Voron 2.4 with laser-printed paper labels + clear tape (`vision/printable/` global PDFs for A4, Letter, Legal, JIS B5, A5) plus 32 ready-to-print OrcaSlicer multi-color `.3mf` clips & flat bottom labels (`vision/models/3mf/`).
  - Zero-config registration flow: unknown tag IDs open the standard picker with *"New plate label detected (Tag N) — which plate is this?"* and persist `plate_tag_<N>` in `saved_variables.cfg`.
  - Instant on/off toggle (`AUTO_PLATE_DETECT ENABLE=0|1`) without Klipper restart.
  - Accessible chamber lighting auto-discovery (`variable_light_type` / `variable_light_name` / `variable_light_brightness` / `variable_light_settle_ms`) and daytime high-brightness tag passes (`c9b65e0`).
  - **Pre-scan homing (`f6a0209`):** `variable_home_before_scan: "xy"` *(default: `G28 X Y` or rear X/Y park + `M400`)*, `"xyz"` (with optional `variable_park_z`), or `"none"` to prevent the toolhead from blocking the front plate label.
- **UI Integrations**
  - Mainsail dedicated **Build Plates** dashboard card (`scripts/setup-mainsail-panel.py`).
  - KlipperScreen native GTK panel & 4-step Z fine-tuning add-on (`klipperscreen/addons/`).
  - HelixScreen Lua plugin (`helixscreen/plugins/build-plates/`).
- **Documentation (`README.md`, `vision/README.md`)**
  - Includes "Why I Built This" intro, 3-mode Z-offset comparison table, multi-probe setup guides (Cartographer V3 Touch, Beacon, Voron Tap, Dockable Probes), and `@shorty_au` attribution for camera recognition.

---

## 2. Merged PRs & Branches

| Ref | Status | Summary |
|---|---|---|
| PR #1 (`feat/z-reset-cryogrip-docs`) | Merged (`94c6948`) | Z-offset safety reset, CryoGrip offsets + disclaimer, multi-probe guides, funny intro |
| PR #2 (`feat/per-filament-z-offset`) | Merged (`6d0c142`) | 3-mode `variable_offset_mode` (`plate_only` / `blanket` / `per_plate`), 4-macro clutter-free Mainsail layout |
| PR #3 (`feat/moonraker-update-manager`) | Merged (`10d110b`) | Moonraker/Mainsail Update Manager support, symlinks, `build_plates_user.cfg` |
| `experimental/automatic-plate-recognition` | Legacy remote branch | Merged into `main` at `3f79a61`; safe to delete on GitHub once no longer needed |

---

## 3. Known Untested Areas & Suggested Next Steps

1. **Live-test pre-scan homing (`f6a0209`) on Purple24:** Pull/update via Moonraker Update Manager or re-run `vision/install-auto-detect.sh` and verify `SCAN_PLATE` clears the toolhead cleanly when starting from both unhomed and front-parked states.
2. **Untested features (keep disclaimers until verified on real hardware):**
   - `bed_temp_offset` (CryoGrip / cool plates).
   - Alternative probe templates (Beacon, Voron Tap, Dockable Probes / `CALIBRATE_Z`).
3. **Housekeeping / Release:**
   - Optionally delete the old `experimental/automatic-plate-recognition` branch on GitHub.
   - Update `CHANGELOG.md` and tag a new release (e.g., `v1.1.0` or `v2.0.0`) covering automatic plate recognition, 3-mode Z-offsets, Moonraker Update Manager, HelixScreen plugin, and pre-scan homing.
4. **Update `HANDOFF.md`:** Refresh this file after major merges, hardware tests, or releases.
