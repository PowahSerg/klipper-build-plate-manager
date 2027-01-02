# Handoff — Klipper Build Plate Manager

> **Last Updated:** 2027-01-02 | **Branch:** `main` @ `f6a0209` | **Full History:** [handoff_archive_2027-01-02.md](file:///c:/Users/Sergio/.gemini/antigravity/scratch/purple24/klipper-build-plate-manager/docs/archive/handoff_archive_2027-01-02.md)

## Active State

- PRs #1–#3 and automatic camera plate recognition are merged into `main` (3-mode `variable_offset_mode`, 4 public macros, symlinked Update Manager install, Mainsail panel, KlipperScreen + HelixScreen plugins, pre-scan homing `f6a0209`).
- Reference hardware: Voron 2.4 350mm (`Purple24`), Cartographer V3 Touch, Crowsnest chamber cam.

## Open TODOs

- [ ] Live-test pre-scan homing (`f6a0209`) on Purple24 (`SCAN_PLATE` from unhomed and front-parked states).
- [ ] Keep `[!WARNING]` untested disclaimers on `bed_temp_offset` (CryoGrip) and alternative probe templates (Beacon, Voron Tap, Dockable Probes) until verified on real hardware.
- [ ] Delete legacy remote branch `experimental/automatic-plate-recognition` on GitHub.
- [ ] Update `CHANGELOG.md` and tag next release (`v1.1.0` / `v2.0.0`).
