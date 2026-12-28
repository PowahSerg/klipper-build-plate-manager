#!/usr/bin/env bash
set -euo pipefail

# Klipper Build Plate Manager Installer
# Symlinks core files into Klipper / KlipperScreen so Moonraker / Mainsail
# one-click updates apply automatically, while keeping user plate definitions
# in macros/build_plates_user.cfg (never overwritten on updates).
#
# Usage:
#   ./install.sh [options]
#
# Options:
#   -y, --yes                  Non-interactive mode (accept default answers)
#   --moonraker <url>          Moonraker base URL (default: http://127.0.0.1:7125)
#   --moonraker-conf <path>    Path to moonraker.conf
#   --skip-mainsail-panel      Skip Mainsail Build Plates dashboard panel setup
#   -h, --help                 Show this help message and exit

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${CONFIG_DIR:-${HOME}/printer_data/config}"
MACRO_DIR="${CONFIG_DIR}/macros"
SCRIPTS_DIR="${CONFIG_DIR}/scripts"
KS_DIR="${KS_DIR:-${HOME}/KlipperScreen}"
MOONRAKER_URL="${MOONRAKER_URL:-http://127.0.0.1:7125}"
MOONRAKER_CONF="${MOONRAKER_CONF:-}"
AUTO_YES=0
SKIP_MAINSAIL_PANEL=0
STAMP="$(date +%Y%m%d_%H%M%S)"

while [[ $# -gt 0 ]]; do
    case "$1" in
        -y|--yes)
            AUTO_YES=1
            shift
            ;;
        --moonraker)
            MOONRAKER_URL="$2"
            shift 2
            ;;
        --moonraker-conf)
            MOONRAKER_CONF="$2"
            shift 2
            ;;
        --skip-mainsail-panel)
            SKIP_MAINSAIL_PANEL=1
            shift
            ;;
        -h|--help)
            sed -n '4,17p' "$0" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

if [ -z "${MOONRAKER_CONF}" ]; then
    if [ -f "${CONFIG_DIR}/moonraker.conf" ]; then
        MOONRAKER_CONF="${CONFIG_DIR}/moonraker.conf"
    elif [ -f "${HOME}/klipper_config/moonraker.conf" ]; then
        MOONRAKER_CONF="${HOME}/klipper_config/moonraker.conf"
    else
        MOONRAKER_CONF="${CONFIG_DIR}/moonraker.conf"
    fi
fi

prompt_yes_no() {
    local prompt="$1"
    if [ "${AUTO_YES}" -eq 1 ]; then
        return 0
    fi
    if [ ! -t 0 ]; then
        return 1
    fi
    local ans=""
    read -r -p "${prompt} [Y/n] " ans
    [[ "${ans:-Y}" =~ ^[Yy]$ ]]
}

migrate_user_cfg() {
    local backup_cfg="$1"
    local engine_cfg="$2"
    local example_cfg="$3"
    local user_cfg="$4"

    python3 - "${backup_cfg}" "${engine_cfg}" "${example_cfg}" "${user_cfg}" <<'PY'
import ast
import configparser
import io
import re
import sys

backup_path, engine_path, example_path, user_path = sys.argv[1:5]
USER_VARS = (
    "variable_offset_mode",
    "variable_filament_offsets",
    "variable_plates",
    "variable_plate_order",
)

def make_parser():
    return configparser.RawConfigParser(strict=False, inline_comment_prefixes=(";", "#"))

def strip_hash_comments(data):
    lines = []
    for line in data.replace("\r\n", "\n").split("\n"):
        pos = line.find("#")
        if pos >= 0:
            line = line[:pos]
        lines.append(line)
    return "\n".join(lines)

def load_klipper_cfg(path, parser=None):
    if parser is None:
        parser = make_parser()
    with open(path, "r", encoding="utf-8") as f:
        data = f.read()
    parser.read_file(io.StringIO(strip_hash_comments(data)), path)
    return parser

def extract_option_block(section_text, key):
    # Match a single or multi-line Klipper option block inside [gcode_macro _BUILD_PLATES]
    lines = section_text.splitlines()
    start = None
    pat = re.compile(rf"^{re.escape(key)}\s*[:=]")
    for idx, line in enumerate(lines):
        if pat.match(line):
            start = idx
            break
    if start is None:
        return None
    end = start + 1
    while end < len(lines):
        nxt = lines[end]
        if nxt.startswith((" ", "\t")) or nxt.strip() == "":
            # Peek: stop if blank line is followed by non-indented content
            if nxt.strip() == "":
                peek = end + 1
                while peek < len(lines) and lines[peek].strip() == "":
                    peek += 1
                if peek >= len(lines) or not lines[peek].startswith((" ", "\t")):
                    break
            end += 1
        else:
            break
    while end > start + 1 and lines[end - 1].strip() == "":
        end -= 1
    return "\n".join(lines[start:end])

try:
    with open(backup_path, "r", encoding="utf-8") as f:
        backup_raw = f.read()
    old_cfg = make_parser()
    old_cfg.read_file(io.StringIO(strip_hash_comments(backup_raw)), backup_path)
    if not old_cfg.has_section("gcode_macro _BUILD_PLATES"):
        sys.exit(2)

    m_sec = re.search(
        r"^\[gcode_macro\s+_BUILD_PLATES\][ \t]*\n(.*?)(?=^\[|\Z)",
        backup_raw.replace("\r\n", "\n"),
        re.M | re.S,
    )
    sec_text = m_sec.group(1) if m_sec else ""

    extracted_blocks = []
    for var in USER_VARS:
        if not old_cfg.has_option("gcode_macro _BUILD_PLATES", var):
            continue
        raw_block = extract_option_block(sec_text, var)
        if raw_block is not None:
            extracted_blocks.append(raw_block)
        else:
            val = old_cfg.get("gcode_macro _BUILD_PLATES", var)
            extracted_blocks.append(f"{var}: {val}")

    if not extracted_blocks:
        sys.exit(2)

    header = (
        "#####################################################################\n"
        "#   Build Plate Manager — User Configuration (Update-Safe Overrides)\n"
        "#####################################################################\n"
        "# Migrated automatically by install.sh from your previous build_plates.cfg.\n"
        "# Edit THIS file to customize your plates, plate order, Z-offset mode,\n"
        "# and default filament Z-offsets. It is NOT tracked by Git.\n"
        "# After editing, run RESTART in Klipper.\n\n"
        "[gcode_macro _BUILD_PLATES]\n"
    )
    candidate_text = header + "\n\n".join(extracted_blocks) + "\n"

    # Validate merged result using Klipper's parser semantics + ast.literal_eval
    merged = load_klipper_cfg(engine_path)
    merged.read_file(io.StringIO(strip_hash_comments(candidate_text)), user_path)
    for var in USER_VARS:
        if not merged.has_option("gcode_macro _BUILD_PLATES", var):
            raise ValueError(f"Missing required variable after merge: {var}")
        ast.literal_eval(merged.get("gcode_macro _BUILD_PLATES", var))

    with open(user_path, "w", encoding="utf-8") as f:
        f.write(candidate_text)
    sys.exit(0)
except Exception as exc:
    print(f"[WARN] Could not auto-migrate custom settings ({exc})", file=sys.stderr)
    sys.exit(1)
PY
}

echo "=== Klipper Build Plate Manager Installer ==="

if [ ! -d "${CONFIG_DIR}" ]; then
    echo "Error: Klipper config directory not found at ${CONFIG_DIR}" >&2
    exit 1
fi

# 1. Symlink build_plates.cfg and create/migrate build_plates_user.cfg
mkdir -p "${MACRO_DIR}"
TARGET_CFG="${MACRO_DIR}/build_plates.cfg"
USER_CFG="${MACRO_DIR}/build_plates_user.cfg"
ENGINE_CFG="${SCRIPT_DIR}/config/build_plates.cfg"
EXAMPLE_USER_CFG="${SCRIPT_DIR}/config/build_plates_user.cfg.example"

if [ -f "${TARGET_CFG}" ] && [ ! -L "${TARGET_CFG}" ]; then
    BACKUP="${TARGET_CFG}.bak.${STAMP}"
    cp "${TARGET_CFG}" "${BACKUP}"
    echo "[OK] Backed up existing build_plates.cfg -> ${BACKUP}"

    if [ ! -f "${USER_CFG}" ]; then
        if migrate_user_cfg "${BACKUP}" "${ENGINE_CFG}" "${EXAMPLE_USER_CFG}" "${USER_CFG}"; then
            echo "[OK] Migrated your custom plates & settings -> ${USER_CFG}"
        else
            cp "${EXAMPLE_USER_CFG}" "${USER_CFG}"
            echo "[WARN] Created default ${USER_CFG}; review ${BACKUP} to copy over any custom plates."
        fi
    else
        echo "[OK] Preserved existing ${USER_CFG}"
    fi
elif [ ! -f "${USER_CFG}" ]; then
    cp "${EXAMPLE_USER_CFG}" "${USER_CFG}"
    echo "[OK] Created ${USER_CFG} (edit your build plates here)"
else
    echo "[OK] Preserved existing ${USER_CFG}"
fi

ln -sfn "${ENGINE_CFG}" "${TARGET_CFG}"
echo "[OK] Symlinked ${TARGET_CFG} -> ${ENGINE_CFG}"

# 2. Symlink KlipperScreen add-ons if KlipperScreen is present
if [ -d "${KS_DIR}" ]; then
    mkdir -p "${KS_DIR}/addons"
    ln -sfn "${SCRIPT_DIR}/klipperscreen/addons/build_plates.py" "${KS_DIR}/addons/build_plates.py"
    echo "[OK] Symlinked ${KS_DIR}/addons/build_plates.py"

    if [ -e "${KS_DIR}/addons/fine_tune_z.py" ] || [ -L "${KS_DIR}/addons/fine_tune_z.py" ]; then
        ln -sfn "${SCRIPT_DIR}/klipperscreen/addons/fine_tune_z.py" "${KS_DIR}/addons/fine_tune_z.py"
        echo "[OK] Symlinked ${KS_DIR}/addons/fine_tune_z.py"
    elif prompt_yes_no "Also install the 4-step Fine Tuning Z-offset add-on (0.005/0.01/0.025/0.05 + Save to Plate)?"; then
        ln -sfn "${SCRIPT_DIR}/klipperscreen/addons/fine_tune_z.py" "${KS_DIR}/addons/fine_tune_z.py"
        echo "[OK] Symlinked ${KS_DIR}/addons/fine_tune_z.py"
    fi
else
    echo "[INFO] KlipperScreen not detected at ${KS_DIR}; skipping KlipperScreen add-ons."
fi

# 3. Upgrade existing copied detect_plate.py to a symlink if present
if [ -f "${SCRIPTS_DIR}/detect_plate.py" ] && [ ! -L "${SCRIPTS_DIR}/detect_plate.py" ]; then
    ln -sfn "${SCRIPT_DIR}/vision/detect_plate.py" "${SCRIPTS_DIR}/detect_plate.py"
    echo "[OK] Upgraded ${SCRIPTS_DIR}/detect_plate.py to symlink"
fi

# 4. Register repository in Moonraker Update Manager (moonraker.conf)
if [[ "${SCRIPT_DIR}" == "${HOME}/"* ]]; then
    REPO_MOONRAKER_PATH="~/${SCRIPT_DIR#"${HOME}/"}"
else
    REPO_MOONRAKER_PATH="${SCRIPT_DIR}"
fi

if [ -f "${MOONRAKER_CONF}" ]; then
    if grep -qiE '^\[update_manager[^]]*klipper-build-plate-manager\]|klipper-build-plate-manager\.git' "${MOONRAKER_CONF}"; then
        echo "[OK] Moonraker update_manager entry already present in ${MOONRAKER_CONF}"
    elif prompt_yes_no "Add klipper-build-plate-manager to Moonraker / Mainsail Update Manager (${MOONRAKER_CONF})?"; then
        MR_BACKUP="${MOONRAKER_CONF}.bak.${STAMP}"
        cp "${MOONRAKER_CONF}" "${MR_BACKUP}"
        # Ensure file ends with a newline before appending the new section
        if [ -s "${MOONRAKER_CONF}" ] && [ -n "$(tail -c 1 "${MOONRAKER_CONF}")" ]; then
            printf '\n' >> "${MOONRAKER_CONF}"
        fi
        cat <<EOF >> "${MOONRAKER_CONF}"

[update_manager klipper-build-plate-manager]
type: git_repo
channel: dev
path: ${REPO_MOONRAKER_PATH}
origin: https://github.com/PowahSerg/klipper-build-plate-manager.git
primary_branch: main
managed_services: klipper
EOF
        echo "[OK] Added [update_manager klipper-build-plate-manager] to ${MOONRAKER_CONF} (backup: ${MR_BACKUP})"
        echo "[INFO] Restart Moonraker to enable the Update Manager card in Mainsail."
    fi
else
    echo "[INFO] moonraker.conf not found at ${MOONRAKER_CONF}; see examples/moonraker_conf_snippet.cfg to enable Moonraker updates."
fi

# 5. Optional Mainsail Build Plates dashboard panel setup
if [ "${SKIP_MAINSAIL_PANEL}" -eq 0 ]; then
    if prompt_yes_no "Configure a dedicated 'Build Plates' dashboard panel in Mainsail via Moonraker (${MOONRAKER_URL})?"; then
        if python3 "${SCRIPT_DIR}/scripts/setup-mainsail-panel.py" --moonraker "${MOONRAKER_URL}"; then
            :
        elif [ "${AUTO_YES}" -eq 1 ]; then
            echo "[WARN] Could not reach Moonraker at ${MOONRAKER_URL}; run scripts/setup-mainsail-panel.py once Moonraker is online."
        else
            exit 1
        fi
    fi
fi

echo ""
echo "=== Next Manual Steps ==="
echo "1. Add '[include macros/build_plates.cfg]', '[save_variables]', and '[respond]' to printer.cfg"
echo "   (see examples/printer_cfg_snippet.cfg)."
echo "2. Integrate PRINT_START / _PRINT_START_CONTINUE and RESUME / CANCEL_PRINT"
echo "   (see examples/print_start_snippet.cfg and examples/pause_resume_snippet.cfg)."
echo "3. Enable KlipperScreen Add-ons (enable_addons = True) and add the menu entries"
echo "   from klipperscreen/KlipperScreen.conf.example."
echo "4. Edit your plate list & Z-offset mode in ${USER_CFG} (NOT build_plates.cfg)"
echo "   and restart Moonraker + Klipper + KlipperScreen."
