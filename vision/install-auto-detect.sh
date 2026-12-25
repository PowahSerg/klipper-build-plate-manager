#!/usr/bin/env bash
set -euo pipefail

# ============================================================================
#  Automatic Build Plate Recognition — Automated Installer
#  Live-tested on a Voron 2.4 with laser-printed paper labels + clear tape.
#  Attribution: Blame @shorty_au for making me build this.
# ============================================================================
#  What this script does:
#    1. Verifies printer is not currently printing or paused (via Moonraker)
#    2. Installs OpenCV + NumPy (python3-opencv, python3-numpy)
#    3. Installs Klipper's gcode_shell_command extension (from KIAUH or GitHub)
#    4. Installs detect_plate.py and updates build_plates.cfg (preserving custom plates)
#    5. Auto-detects & verifies Crowsnest webcam snapshot URL (prompts if not found)
#    6. Auto-discovers chamber LEDs in Klipper config (prompts if none found)
#    7. Generates macros/auto_plate_detect.cfg with accessible light variables
#    8. Safely wires includes into printer.cfg (preserving SAVE_CONFIG)
#    9. Wires PRINT_START -> _PLATE_START_PICKER (supports AUTO_PLATE_DETECT ENABLE=0/1)
#   10. Restarts Klipper and runs a quick live camera dry-run test
#
#  Optional flags:
#    --camera-url <url>     Override auto-detected Crowsnest snapshot URL
#    --moonraker <url>      Override Moonraker URL (default: http://127.0.0.1:7125)
#    --roi x,y,w,h          Optional crop region around front build plate ear
#    --light "<type> <name>" Chamber light (e.g. "neopixel Daybreak", "output_pin caselight", "macro LIGHT_ON")
#    --no-light             Disable automatic chamber light control during scanning
#    --no-restart           Skip restarting Klipper after install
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
LIGHT_TYPE=""
LIGHT_NAME=""
NO_LIGHT=0
DO_RESTART=1
STAMP="$(date +%Y%m%d_%H%M%S)"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --camera-url) CAMERA_URL="$2"; shift 2 ;;
        --moonraker)  MOONRAKER_URL="$2"; shift 2 ;;
        --roi)        ROI="$2"; shift 2 ;;
        --light)
            read -r LIGHT_TYPE LIGHT_NAME <<< "$2"
            shift 2
            ;;
        --no-light)   NO_LIGHT=1; LIGHT_TYPE="none"; LIGHT_NAME=""; shift ;;
        --no-restart) DO_RESTART=0; shift ;;
        -h|--help)
            sed -n '4,28p' "$0"
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

echo "=== Automatic Build Plate Recognition Installer ==="
echo "    (Live-tested on Voron 2.4 | Blame @shorty_au)"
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
# 5. Auto-detect & verify Crowsnest camera snapshot URL
# ----------------------------------------------------------------------------
if [ -z "${CAMERA_URL}" ]; then
    DETECTED_CAM="$(python3 - <<'PY'
import urllib.request
candidates = [
    "http://127.0.0.1/webcam/?action=snapshot",
    "http://127.0.0.1:8080/?action=snapshot",
    "http://127.0.0.1:8080/snapshot",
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
PY
)"
    if [ -n "${DETECTED_CAM}" ]; then
        CAMERA_URL="${DETECTED_CAM}"
        echo "[OK] Verified live camera snapshot URL: ${CAMERA_URL}"
    else
        echo "[WARN] No live webcam snapshot responded on standard Crowsnest URLs."
        if [ -t 0 ]; then
            read -r -p "       Enter your webcam snapshot URL (or press Enter to use default http://127.0.0.1/webcam/?action=snapshot): " USER_CAM
            CAMERA_URL="${USER_CAM:-http://127.0.0.1/webcam/?action=snapshot}"
        else
            CAMERA_URL="http://127.0.0.1/webcam/?action=snapshot"
        fi
        echo "[INFO] Using camera URL: ${CAMERA_URL} (if offline at print time, prints safely fall back to manual picker)"
    fi
else
    echo "[OK] Using specified camera URL: ${CAMERA_URL}"
fi

# ----------------------------------------------------------------------------
# 5b. Auto-discover chamber lights in Klipper config (prompt if none found)
# ----------------------------------------------------------------------------
if [ "${NO_LIGHT}" -eq 0 ] && [ -z "${LIGHT_TYPE}" ]; then
    mapfile -t FOUND_LIGHTS < <(python3 - "${CONFIG_DIR}" <<'PY'
import pathlib, re, sys

cfg_dir = pathlib.Path(sys.argv[1])
inc_words = ("daybreak", "caselight", "case_light", "chamber", "enclosure", "disco", "light", "lamp", "strip", "bar")
exc_words = ("toolhead", "sb_led", "stealthburner", "nozzle", "logo", "a4t", "status", "hotend", "neopixel_sb")

seen = set()
results = []
for p in sorted(cfg_dir.rglob("*.cfg")):
    if ".bak." in p.name or "config_backups" in p.parts:
        continue
    try:
        txt = p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        continue
    for m in re.finditer(r"^\s*\[(neopixel|led|output_pin)\s+([^\]]+)\]", txt, re.M):
        ltype = m.group(1).strip().lower()
        lname = m.group(2).strip()
        low = lname.lower()
        if any(w in low for w in inc_words) and not any(w in low for w in exc_words):
            key = (ltype, low)
            if key not in seen:
                seen.add(key)
                results.append(f"{ltype} {lname}")

for r in results:
    print(r)
PY
)

    if [ "${#FOUND_LIGHTS[@]}" -eq 1 ]; then
        read -r LIGHT_TYPE LIGHT_NAME <<< "${FOUND_LIGHTS[0]}"
        echo "[OK] Auto-detected chamber light: ${LIGHT_TYPE} ${LIGHT_NAME}"
    elif [ "${#FOUND_LIGHTS[@]}" -gt 1 ] && [ -t 0 ]; then
        echo ""
        echo "[INFO] Multiple chamber lights detected in your Klipper config:"
        for i in "${!FOUND_LIGHTS[@]}"; do
            echo "  $((i + 1))) ${FOUND_LIGHTS[$i]}"
        done
        echo "  0) Skip / No chamber light control"
        read -r -p "Choose which light to turn on during SCAN_PLATE [1]: " CHOICE
        CHOICE="${CHOICE:-1}"
        if [ "${CHOICE}" = "0" ]; then
            LIGHT_TYPE="none"
            LIGHT_NAME=""
        elif [[ "${CHOICE}" =~ ^[0-9]+$ ]] && [ "${CHOICE}" -ge 1 ] && [ "${CHOICE}" -le "${#FOUND_LIGHTS[@]}" ]; then
            read -r LIGHT_TYPE LIGHT_NAME <<< "${FOUND_LIGHTS[$((CHOICE - 1))]}"
        else
            LIGHT_TYPE="auto"
            LIGHT_NAME=""
        fi
        echo "[OK] Selected chamber light: ${LIGHT_TYPE} ${LIGHT_NAME}"
    elif [ "${#FOUND_LIGHTS[@]}" -eq 0 ] && [ -t 0 ]; then
        echo ""
        echo "[WARN] No chamber light was auto-detected in your Klipper config."
        echo "       Bright, static neutral-white chamber lighting greatly improves plate label contrast."
        echo "       Examples: 'neopixel Daybreak', 'output_pin caselight', 'led chamber_light', or 'macro LIGHTS_ON'"
        read -r -p "       Enter your chamber light (or press Enter to skip): " USER_LIGHT
        if [ -z "${USER_LIGHT}" ]; then
            LIGHT_TYPE="none"
            LIGHT_NAME=""
            echo "[INFO] Chamber light control disabled (you can edit variable_light_type in macros/auto_plate_detect.cfg anytime)."
        else
            read -r LIGHT_TYPE LIGHT_NAME <<< "${USER_LIGHT}"
            if [ -z "${LIGHT_NAME}" ]; then
                # Single token entered -> treat as macro name
                LIGHT_NAME="${LIGHT_TYPE}"
                LIGHT_TYPE="macro"
            fi
            echo "[OK] Configured chamber light: ${LIGHT_TYPE} ${LIGHT_NAME}"
        fi
    else
        LIGHT_TYPE="auto"
        LIGHT_NAME=""
        echo "[INFO] Chamber light mode: auto"
    fi
else
    echo "[OK] Using configured chamber light: ${LIGHT_TYPE} ${LIGHT_NAME}"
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
# Automatic Build Plate Recognition (live-tested on Voron 2.4 | blame @shorty_au)
# Toggle ON/OFF anytime without restarting Klipper:
#   AUTO_PLATE_DETECT ENABLE=1
#   AUTO_PLATE_DETECT ENABLE=0

[gcode_shell_command _DETECT_BUILD_PLATE_CMD]
command: python3 ${SCRIPTS_DIR}/detect_plate.py --camera-url ${CAMERA_URL} --moonraker ${MOONRAKER_URL}${ROI_FLAG}
timeout: 15.0
verbose: False

[gcode_macro SCAN_PLATE]
description: Scan build plate binary strip via webcam (auto-selects known plate or prompts to register new label)
# --- Accessible Chamber Lighting Configuration (no Jinja edits required) ---
#   light_type: "auto", "neopixel", "led", "output_pin", "macro", or "none"
#   light_name: exact Klipper light/pin/macro name (e.g. "Daybreak", "caselight")
variable_light_type: "${LIGHT_TYPE}"
variable_light_name: "${LIGHT_NAME}"
variable_light_brightness: 0.85
variable_light_settle_ms: 500
gcode:
    {% set cfg = printer.configfile.settings %}
    {% set ltype = light_type|string|lower %}
    {% set lname = light_name|string %}
    {% set b = light_brightness|float %}
    {% set settle = light_settle_ms|int %}

    {% set ns = namespace(has_led_effects=false, used_type="", used_name="") %}
    {% for k in cfg %}
        {% if k.startswith('led_effect ') %}
            {% set ns.has_led_effects = true %}
        {% endif %}
    {% endfor %}

    {% if ltype == "none" %}
        # Chamber lighting explicitly disabled
    {% elif ltype == "macro" and lname != "" %}
        {lname}
        {% set ns.used_type = "macro" %}
        {% set ns.used_name = lname %}
    {% elif ltype in ["neopixel", "led"] and lname != "" %}
        {% if ns.has_led_effects %}
            STOP_LED_EFFECTS LEDS="{ltype}:{lname}"
        {% endif %}
        SET_LED LED="{lname}" RED={b} GREEN={b} BLUE={b} SYNC=0 TRANSMIT=1
        {% set ns.used_type = ltype %}
        {% set ns.used_name = lname %}
    {% elif ltype == "output_pin" and lname != "" %}
        SET_PIN PIN="{lname}" VALUE={b}
        {% set ns.used_type = "output_pin" %}
        {% set ns.used_name = lname %}
    {% elif ltype == "auto" %}
        {% if 'gcode_macro status_scanning' in cfg %}
            STATUS_SCANNING
            {% set ns.used_type = "macro" %}
            {% set ns.used_name = "STATUS_SCANNING" %}
        {% else %}
            {% set include_words = ['daybreak', 'caselight', 'case_light', 'chamber', 'enclosure', 'disco', 'light', 'lamp'] %}
            {% set exclude_words = ['toolhead', 'sb_led', 'stealthburner', 'nozzle', 'logo', 'a4t', 'status', 'hotend'] %}
            {% for section in cfg %}
                {% if ns.used_type == "" %}
                    {% for prefix in ['neopixel ', 'led ', 'output_pin '] %}
                        {% if section.startswith(prefix) and ns.used_type == "" %}
                            {% set sname = section[prefix|length:] %}
                            {% set hit = namespace(ok=false, bad=false) %}
                            {% for w in include_words %}
                                {% if w in sname %}{% set hit.ok = true %}{% endif %}
                            {% endfor %}
                            {% for w in exclude_words %}
                                {% if w in sname %}{% set hit.bad = true %}{% endif %}
                            {% endfor %}
                            {% if hit.ok and not hit.bad %}
                                {% set ptype = prefix.strip() %}
                                {% if ptype in ['neopixel', 'led'] %}
                                    {% if ns.has_led_effects %}
                                        STOP_LED_EFFECTS LEDS="{ptype}:{sname}"
                                    {% endif %}
                                    SET_LED LED="{sname}" RED={b} GREEN={b} BLUE={b} SYNC=0 TRANSMIT=1
                                {% else %}
                                    SET_PIN PIN="{sname}" VALUE={b}
                                {% endif %}
                                {% set ns.used_type = ptype %}
                                {% set ns.used_name = sname %}
                            {% endif %}
                        {% endif %}
                    {% endfor %}
                {% endif %}
            {% endfor %}
        {% endif %}
    {% endif %}

    {% if ns.used_type != "" %}
        G4 P{settle}
        RESPOND MSG='{"📷 Scanning build plate label (%s:%s @ %d%%)..." % (ns.used_type, ns.used_name, (b * 100)|int)}'
    {% else %}
        RESPOND MSG="📷 Scanning build plate label..."
    {% endif %}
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
# 8. Auto-wire PRINT_START (_PLATE_PROMPT_SHOW / SCAN_PLATE -> _PLATE_START_PICKER)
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
    if "_PLATE_START_PICKER" in section:
        print(f"[OK] PRINT_START in {path} is already wired to _PLATE_START_PICKER")
        wired = True
        break
    for old_call in ("_PLATE_PROMPT_SHOW", "SCAN_PLATE"):
        if old_call in section:
            backup = path.with_name(f"{path.name}.bak.{stamp}")
            shutil.copy2(path, backup)
            new_section = section.replace(old_call, "_PLATE_START_PICKER", 1)
            new_txt = txt[:m.start(1)] + new_section + txt[m.end(1):]
            path.write_text(new_txt, encoding="utf-8")
            print(f"[OK] Updated PRINT_START in {path} ({old_call} -> _PLATE_START_PICKER; backup: {backup.name})")
            wired = True
            break
    if wired:
        break

if not wired:
    print("[INFO] Could not find _PLATE_PROMPT_SHOW inside [gcode_macro PRINT_START].")
    print("       Replace _PLATE_PROMPT_SHOW with _PLATE_START_PICKER in your PRINT_START macro.")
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
