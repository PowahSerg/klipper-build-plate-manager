# Experimental: Automatic Build Plate Recognition

> [!WARNING]
> **Experimental Feature (Untested on Live Hardware):** This branch adds camera-based automatic build plate recognition using a slim 3D-printed binary block strip. It is currently experimental and has not yet been live-tested on a printer — feedback and PRs welcome!
>
> **Attribution:** Blame **@shorty_au** for making me build this.

---

## How the Zero-Config Registration Workflow Works

Instead of hand-editing a mapping table every time you print a new tag, you just **clip the strip onto your build plate** and scan it (or start a print):

```mermaid
flowchart LR
    A["PRINT_START / SCAN_PLATE"] --> B["detect_plate.py<br/>Reads 54x8mm Binary Strip"]
    B -- "Tag ID Found" --> C{"Tag ID in<br/>saved_variables.cfg?"}
    C -- "Yes (Known)" --> D["_PLATE_SELECT<br/>Auto-starts if OK<br/>Warns if Incompatible!"]
    C -- "No (New Tag)" --> E["Same Picker Modal:<br/>'New plate label detected<br/>(Tag #N) — which plate is this?'"]
    E --> F["User Taps Plate<br/>Saved in saved_variables.cfg"]
    F --> D
    B -- "No Tag Detected" --> G["_PLATE_PROMPT_SHOW<br/>Standard Manual Picker"]
```

- **First time you attach a new strip:** Klipper pops up the exact same plate picker screen used in `PRINT_START` with:
  > **"New plate label detected (Tag #N) — which plate is this?"**
  Tap the plate once → it saves `plate_tag_<N> = '<plate_key>'` in `saved_variables.cfg` (no Klipper restart needed) and immediately continues your print (including filament/bed-temp safety checks!).
- **Every print after that:**
  - **Compatible plate:** Auto-confirmed with **zero clicks**.
  - **Incompatible plate (e.g. ABS on PEK Rainbow):** Still pops up the **Plate Incompatible!** warning modal so it can tell you you're an idiot and let you Swap / Override / Cancel.
  - **Camera can't see a tag:** Cleanly falls back to the normal manual plate picker so a print never stalls.
- **Moving a clip to a different sheet later?** Run `CLEAR_PLATE_TAG TAG_ID=<N>` in the console — next scan will prompt to register it again.

---

## 1. Print Your Slim Binary Block Strip (`54 mm × 8 mm`)

Open [`plate_tag_clip.scad`](plate_tag_clip.scad) in OpenSCAD:
- **Footprint:** `54 mm` wide (X) × `8.0 mm` deep (Y) — clips flush along the front handle lip without eating into your Y axis or hitting front doors.
- **Settings:**
  - Set `tag_id` to any unique number from `1` to `15`.
  - For **double-sided plates**, set `bottom_tag_id` to a second unique ID (`1`–`15`) — flipping the sheet automatically presents the other ID to the camera.
  - Choose `mount_style = "clip"` (slides onto the front lip) or `"stick"` (flat 1.6 mm strip for 3M 468MP transfer tape / RTV silicone).
  - Export `part = "all"` for a single-extruder filament swap at the top `0.4 mm`, or export `"white"` and `"black"` separately for MMU/multi-color.
- **Filament:** Print in **matte white + matte black ASA or ABS** (handles 110°C+ beds and avoids chamber LED glare).

---

## 2. Install OpenCV & `detect_plate.py` on Your Klipper Host

```bash
sudo apt update
sudo apt install -y python3-opencv python3-numpy

mkdir -p ~/printer_data/config/scripts
cp vision/detect_plate.py ~/printer_data/config/scripts/detect_plate.py
chmod +x ~/printer_data/config/scripts/detect_plate.py
```

Test it from SSH before wiring into `PRINT_START`:

```bash
python3 ~/printer_data/config/scripts/detect_plate.py \
  --camera-url http://127.0.0.1/webcam/?action=snapshot \
  --test \
  --debug-image /tmp/plate_debug.jpg
```

*(Tip: Passing `--roi x,y,w,h` crops around your front build plate ear for faster, cleaner detection.)*

---

## 3. Wire Into Klipper (`SCAN_PLATE`)

1. Ensure you have KIAUH's **`gcode_shell_command`** extension installed.
2. Add the `[gcode_shell_command _DETECT_BUILD_PLATE_CMD]` and `[gcode_macro SCAN_PLATE]` blocks from [`examples/auto_detect_snippet.cfg`](../examples/auto_detect_snippet.cfg).
3. In your `PRINT_START` macro, replace `_PLATE_PROMPT_SHOW` with `SCAN_PLATE`.
4. Run `LIST_PLATES` anytime to see each plate's saved Z-offset, bed temp offsets, and bound `Tag: #N`.
