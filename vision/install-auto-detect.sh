#!/usr/bin/env bash
set -euo pipefail

# ============================================================================
#  Experimental Automatic Build Plate Recognition — Automated Installer
#  Attribution: Blame @shorty_au for making me build this.
# ============================================================================
#  Configures everything with zero required human input:
#    1. Verifies printer is not currently printing or paused (via Moonraker)
#    2. Installs OpenCV + NumPy (python3-opencv, python3-numpy)
#    3. Installs Klipper's gcode_shell_command extension (from KIAUH or GitHub)
#    4. Installs detect_plate.py and updates build_plates.cfg (preserving custom plates)
#    5. Auto-detects Crowsnest webcam snapshot URL
#    6. Generates macros/auto_plate_detect.cfg with exact host paths
#    7. Safely wires includes into printer.cfg (preserving SAVE_CONFIG)
#    8. Automatically replaces _PLATE_PROMPT_SHOW with SCAN_PLATE in PRINT_START
#    9. Restarts Klipper and runs a quick live camera dry-run test
#
#  Optional flags:
#    --camera-url <url>   Override auto-detected Crowsnest snapshot URL
#    --moonraker <url>    Override Moonraker URL (default: http://127.0.0.1:7125)
#    --roi x,y,w,h        Optional crop region around front build plate ear
#    --no-restart         Skip restarting Klipper after install
# ============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
CONFIG_DIR="${HOME}/printer_data/config"
MACRO_DIR="${CONFIG_DIR}/macros"
SCRIPTS_DIR="${CONFIG_DIR}/scripts"
KLIPPER_DIR="${HOME}/klipper"
KIAUH_DIR="${HOME}/kiauh"

MOONRAKER_URL="${MOONRAKER_URL:-http://127.0.0.1:7125}"
CAMERA_URL=""
ROI=""
DO_RESTART=1
STAMP="$(date +%Y%m%d_%H%M%S)"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --camera-url) CAMERA_URL="$2"; shift 2 ;;
        --moonraker)  MOONRAKER_URL="$2"; shift 2 ;;
        --roi)        ROI="$2"; shift 2 ;;
        --no-restart) DO_RESTART=0; shift ;;
        -h|--help)
            sed -n '4,24p' "$0"
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

echo "=== Automatic Build Plate Recognition Installer (Experimental) ==="
echo "    (Blame @shorty_au for making me build this.)"
echo ""

if [ ! -d "${CONFIG_DIR}" ]; then
    echo "[ERROR] Klipper config directory not found at ${CONFIG_DIR}" >&2
    exit 1
fi

# ----------------------------------------------------------------------------
# 1. Safety Check: Refuse to run while printer is printing or paused
# ----------------------------------------------------------------------------
PRINT_STATE="$(python3 - "${MOONRAKER_URL}" <<'PY' 2>/dev/null || echo "unknown"
import json, sys, urllib.request
url = sys.argv[1].rstrip("/") + "/printer/objects/query?print_stats"
with urllib.request.urlopen(url, timeout=3) as r:
    data = json.loads(r.read().decode())
print(data.get("result", {}).get("status", {}).get("print_stats", {}).get("state", "unknown"))
PY
)"

if [[ "${PRINT_STATE}" == "printing" || "${PRINT_STATE}" == "paused" ]]; then
    echo "[ABORT] Printer is currently '${PRINT_STATE}'. Wait until idle before installing!" >&2
    exit 1
fi
echo "[OK] Printer state: ${PRINT_STATE}"

# ----------------------------------------------------------------------------
# 2. Install Python OpenCV + NumPy dependencies
# ----------------------------------------------------------------------------
if python3 -c "import cv2, numpy" >/dev/null 2>&1; then
    echo "[OK] python3-opencv and python3-numpy already installed"
else
    echo "[INFO] Installing python3-opencv and python3-numpy..."
    if command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update -qq
        sudo apt-get install -y python3-opencv python3-numpy
    else
        pip3 install --break-system-packages opencv-python-headless numpy
    fi
    python3 -c "import cv2, numpy"
    echo "[OK] OpenCV and NumPy installed"
fi

# ----------------------------------------------------------------------------
# 3. Install Klipper gcode_shell_command extension if missing
# ----------------------------------------------------------------------------
SHELL_CMD_TARGET="${KLIPPER_DIR}/klippy/extras/gcode_shell_command.py"
if [ -f "${SHELL_CMD_TARGET}" ]; then
    echo "[OK] Klipper gcode_shell_command extension already installed"
elif [ -d "${KLIPPER_DIR}/klippy/extras" ]; then
    echo "[INFO] Installing gcode_shell_command.py into ${KLIPPER_DIR}/klippy/extras/..."
    if [ -f "${KIAUH_DIR}/kiauh/extensions/gcode_shell_cmd/assets/gcode_shell_command.py" ]; then
        cp "${KIAUH_DIR}/kiauh/extensions/gcode_shell_cmd/assets/gcode_shell_command.py" "${SHELL_CMD_TARGET}"
    elif [ -f "${KIAUH_DIR}/resources/gcode_shell_command.py" ]; then
        cp "${KIAUH_DIR}/resources/gcode_shell_command.py" "${SHELL_CMD_TARGET}"
    else
        URL_NEW="https://raw.githubusercontent.com/dw-0/kiauh/master/kiauh/extensions/gcode_shell_cmd/assets/gcode_shell_command.py"
        URL_OLD="https://raw.githubusercontent.com/dw-0/kiauh/master/resources/gcode_shell_command.py"
        if ! curl -fsSL "${URL_NEW}" -o "${SHELL_CMD_TARGET}" 2>/dev/null; then
            curl -fsSL "${URL_OLD}" -o "${SHELL_CMD_TARGET}"
        fi
    fi
    echo "[OK] Installed ${SHELL_CMD_TARGET}"
else
    echo "[WARN] ${KLIPPER_DIR}/klippy/extras not found — install gcode_shell_command manually via KIAUH."
fi

# ----------------------------------------------------------------------------
# 4. Install detect_plate.py and update build_plates.cfg (preserving user plates)
# ----------------------------------------------------------------------------
mkdir -p "${MACRO_DIR}" "${SCRIPTS_DIR}"
cp "${SCRIPT_DIR}/detect_plate.py" "${SCRIPTS_DIR}/detect_plate.py"
chmod +x "${SCRIPTS_DIR}/detect_plate.py"
echo "[OK] Installed ${SCRIPTS_DIR}/detect_plate.py"

BUILD_PLATES_DST="${MACRO_DIR}/build_plates.cfg"
if [ ! -f "${BUILD_PLATES_DST}" ]; then
    cp "${REPO_DIR}/config/build_plates.cfg" "${BUILD_PLATES_DST}"
    echo "[OK] Installed ${BUILD_PLATES_DST}"
elif ! grep -q "_PLATE_TAG_DETECTED" "${BUILD_PLATES_DST}"; then
    BACKUP="${BUILD_PLATES_DST}.bak.${STAMP}"
    cp "${BUILD_PLATES_DST}" "${BACKUP}"
    cp "${REPO_DIR}/config/build_plates.cfg" "${BUILD_PLATES_DST}"
    # Preserve user's existing variable_plates and variable_plate_order blocks
    python3 - "${BACKUP}" "${BUILD_PLATES_DST}" <<'PY'
import re, sys
old_txt = open(sys.argv[1], "r", encoding="utf-8").read()
new_txt = open(sys.argv[2], "r", encoding="utf-8").read()
m_old = re.search(r"(variable_plates:\s*\{.*?\n\s*\}\nvariable_plate_order:\s*\[.*?\])", old_txt, re.S)
m_new = re.search(r"(variable_plates:\s*\{.*?\n\s*\}\nvariable_plate_order:\s*\[.*?\])", new_txt, re.S)
if m_old and m_new:
    merged = new_txt[:m_new.start()] + m_old.group(1) + new_txt[m_new.end():]
    open(sys.argv[2], "w", encoding="utf-8").write(merged)
    print("[OK] Updated build_plates.cfg and preserved your custom plate list")
else:
    print("[WARN] Updated build_plates.cfg (backup saved at " + sys.argv[1] + ")")
PY
else
    echo "[OK] ${BUILD_PLATES_DST} already includes automatic plate recognition macros"
fi

# ----------------------------------------------------------------------------
# 5. Auto-detect Crowsnest camera snapshot URL
# ----------------------------------------------------------------------------
if [ -z "${CAMERA_URL}" ]; then
    CAMERA_URL="$(python3 - <<'PY'
import urllib.request
candidates = [
    "http://127.0.0.1/webcam/?action=snapshot",
    "http://127.0.0.1:8080/?action=snapshot",
    "http://127.0.0.1/webcam2/?action=snapshot",
    "http://127.0.0.1:8081/?action=snapshot",
]
for url in candidates:
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            head = r.read(2)
            if r.status == 200 and head == b"\xff\xd8":
                print(url)
                raise SystemExit(0)
    except Exception:
        pass
print("http://127.0.0.1/webcam/?action=snapshot")
PY
)"
    echo "[OK] Camera snapshot URL: ${CAMERA_URL}"
else
    echo "[OK] Using specified camera URL: ${CAMERA_URL}"
fi

# ----------------------------------------------------------------------------
# 6. Write macros/auto_plate_detect.cfg
# ----------------------------------------------------------------------------
AUTO_CFG="${MACRO_DIR}/auto_plate_detect.cfg"
ROI_FLAG=""
if [ -n "${ROI}" ]; then
    ROI_FLAG=" --roi ${ROI}"
fi

cat > "${AUTO_CFG}" <<EOF
# Auto-generated by vision/install-auto-detect.sh (${STAMP})
# Experimental Automatic Build Plate Recognition (blame @shorty_au)

[gcode_shell_command _DETECT_BUILD_PLATE_CMD]
command: python3 ${SCRIPTS_DIR}/detect_plate.py --camera-url ${CAMERA_URL} --moonraker ${MOONRAKER_URL}${ROI_FLAG}
timeout: 15.0
verbose: False

[gcode_macro SCAN_PLATE]
description: Scan build plate binary strip via webcam (auto-selects known plate or prompts to register new label)
gcode:
    # Ensure bright, static neutral-white chamber lighting before scanning
    {% set cfg = printer.configfile.settings %}
    {% if 'gcode_macro status_scanning' in cfg %}
        STATUS_SCANNING
        G4 P500
    {% elif 'neopixel daybreak' in cfg %}
        {% set ns = namespace(has_led_effects=false) %}
        {% for k in cfg %}
            {% if k.startswith('led_effect ') %}
                {% set ns.has_led_effects = true %}
            {% endif %}
        {% endfor %}
        {% if ns.has_led_effects %}
            STOP_LED_EFFECTS LEDS="neopixel:Daybreak"
        {% endif %}
        SET_LED LED="Daybreak" RED=0.85 GREEN=0.85 BLUE=0.85 SYNC=0 TRANSMIT=1
        G4 P500
    {% elif 'output_pin caselight' in cfg %}
        SET_PIN PIN=caselight VALUE=1.0
        G4 P500
    {% endif %}
    RESPOND MSG="📷 Scanning build plate label..."
    RUN_SHELL_COMMAND CMD=_DETECT_BUILD_PLATE_CMD
EOF
echo "[OK] Generated ${AUTO_CFG}"

# ----------------------------------------------------------------------------
# 7. Safely wire printer.cfg (preserves #*# <--- SAVE_CONFIG --->)
# ----------------------------------------------------------------------------
PRINTER_CFG="${CONFIG_DIR}/printer.cfg"
if [ -f "${PRINTER_CFG}" ]; then
    cp "${PRINTER_CFG}" "${PRINTER_CFG}.bak.${STAMP}"
    python3 - "${PRINTER_CFG}" <<'PY'
import re, sys

path = sys.argv[1]
txt = open(path, "r", encoding="utf-8").read()

marker = "#*# <---------------------- SAVE_CONFIG ---------------------->"
if marker in txt:
    head, tail = txt.split(marker, 1)
    tail = marker + tail
else:
    head, tail = txt, ""

additions = []
if not re.search(r"^\s*\[include\s+macros/build_plates\.cfg\]", head, re.M):
    additions.append("[include macros/build_plates.cfg]")
if not re.search(r"^\s*\[include\s+macros/auto_plate_detect\.cfg\]", head, re.M):
    additions.append("[include macros/auto_plate_detect.cfg]")
if not re.search(r"^\s*\[save_variables\]", head, re.M):
    additions.append("[save_variables]\nfilename: ~/printer_data/config/saved_variables.cfg")
if not re.search(r"^\s*\[respond\]", head, re.M):
    additions.append("[respond]\ndefault_type: echo")

if additions:
    block = "\n# --- Added by Automatic Build Plate Recognition installer ---\n" + "\n\n".join(additions) + "\n\n"
    head = head.rstrip() + "\n" + block
    open(path, "w", encoding="utf-8").write(head + tail)
    print(f"[OK] Updated {path} ({len(additions)} section(s) added above SAVE_CONFIG)")
else:
    print(f"[OK] {path} already has all required includes and sections")
PY
else
    echo "[WARN] ${PRINTER_CFG} not found — add '[include macros/auto_plate_detect.cfg]' manually."
fi

# ----------------------------------------------------------------------------
# 8. Auto-wire PRINT_START (_PLATE_PROMPT_SHOW -> SCAN_PLATE)
# ----------------------------------------------------------------------------
python3 - "${CONFIG_DIR}" "${STAMP}" <<'PY'
import pathlib, re, shutil, sys

cfg_dir = pathlib.Path(sys.argv[1])
stamp = sys.argv[2]

candidates = list(cfg_dir.glob("*.cfg")) + list((cfg_dir / "macros").glob("*.cfg"))
wired = False

for path in candidates:
    if path.name in ("build_plates.cfg", "auto_plate_detect.cfg") or ".bak." in path.name:
        continue
    try:
        txt = path.read_text(encoding="utf-8")
    except Exception:
        continue
    m = re.search(r"(^\[gcode_macro\s+PRINT_START\b.*?)(\n\[|\Z)", txt, re.M | re.S)
    if not m:
        continue
    section = m.group(1)
    if "SCAN_PLATE" in section:
        print(f"[OK] PRINT_START in {path} is already wired to SCAN_PLATE")
        wired = True
        break
    if "_PLATE_PROMPT_SHOW" in section:
        backup = path.with_name(f"{path.name}.bak.{stamp}")
        shutil.copy2(path, backup)
        new_section = section.replace("_PLATE_PROMPT_SHOW", "SCAN_PLATE", 1)
        new_txt = txt[:m.start(1)] + new_section + txt[m.end(1):]
        path.write_text(new_txt, encoding="utf-8")
        print(f"[OK] Updated PRINT_START in {path} (_PLATE_PROMPT_SHOW -> SCAN_PLATE; backup: {backup.name})")
        wired = True
        break

if not wired:
    print("[INFO] Could not find _PLATE_PROMPT_SHOW inside [gcode_macro PRINT_START].")
    print("       Replace _PLATE_PROMPT_SHOW with SCAN_PLATE in your PRINT_START macro.")
PY

# ----------------------------------------------------------------------------
# 9. Restart Klipper & run quick camera dry-run check
# ----------------------------------------------------------------------------
if [ "${DO_RESTART}" -eq 1 ]; then
    echo "[INFO] Restarting Klipper to load gcode_shell_command and auto_plate_detect.cfg..."
    if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files | grep -q "^klipper\.service"; then
        sudo systemctl restart klipper
        echo "[OK] Klipper service restarted"
    else
        curl -fsS -X POST "${MOONRAKER_URL}/printer/restart" >/dev/null 2>&1 || true
        echo "[OK] Requested Klipper restart via Moonraker"
    fi
else
    echo "[INFO] Skipping Klipper restart (--no-restart passed)."
fi

echo ""
echo "[INFO] Running quick camera dry-run test..."
python3 "${SCRIPTS_DIR}/detect_plate.py" --camera-url "${CAMERA_URL}" --attempts 2 --confirm-frames 1 --test || true

echo ""
echo "=== Installation Complete! ==="
echo "Next steps:"
echo "  1. Drag any file from vision/models/3mf/ into OrcaSlicer and print in Matte White + Matte Black ASA."
echo "  2. Clip the strip onto your build plate's front edge and start a print (or run SCAN_PLATE)."
echo "  3. On the first scan of a new tag, Klipper will ask:"
echo "       'New plate label detected (Tag #N) — which plate is this?'"
echo "     Tap your plate once — it's remembered forever!"
