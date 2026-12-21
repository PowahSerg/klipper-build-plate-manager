#!/usr/bin/env bash
set -euo pipefail

# Klipper Build Plate Manager Installer
# Copies build_plates.cfg and KlipperScreen add-ons safely without overwriting
# your printer.cfg or existing macros.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${HOME}/printer_data/config"
MACRO_DIR="${CONFIG_DIR}/macros"
KS_DIR="${HOME}/KlipperScreen"
MOONRAKER_URL="${MOONRAKER_URL:-http://127.0.0.1:7125}"

echo "=== Klipper Build Plate Manager Installer ==="

if [ ! -d "${CONFIG_DIR}" ]; then
    echo "Error: Klipper config directory not found at ${CONFIG_DIR}"
    exit 1
fi

# 1. Install build_plates.cfg
mkdir -p "${MACRO_DIR}"
if [ -f "${MACRO_DIR}/build_plates.cfg" ]; then
    BACKUP="${MACRO_DIR}/build_plates.cfg.bak.$(date +%Y%m%d_%H%M%S)"
    cp "${MACRO_DIR}/build_plates.cfg" "${BACKUP}"
    echo "Backed up existing build_plates.cfg -> ${BACKUP}"
fi
cp "${SCRIPT_DIR}/config/build_plates.cfg" "${MACRO_DIR}/build_plates.cfg"
echo "[OK] Installed ${MACRO_DIR}/build_plates.cfg"

# 2. Install KlipperScreen add-ons if KlipperScreen is present
if [ -d "${KS_DIR}" ]; then
    mkdir -p "${KS_DIR}/addons"
    cp "${SCRIPT_DIR}/klipperscreen/addons/build_plates.py" "${KS_DIR}/addons/build_plates.py"
    echo "[OK] Installed ${KS_DIR}/addons/build_plates.py"

    read -r -p "Also install the 4-step Fine Tuning Z-offset add-on (0.005/0.01/0.025/0.05 + Save to Plate)? [Y/n] " ans
    if [[ "${ans:-Y}" =~ ^[Yy]$ ]]; then
        cp "${SCRIPT_DIR}/klipperscreen/addons/fine_tune_z.py" "${KS_DIR}/addons/fine_tune_z.py"
        echo "[OK] Installed ${KS_DIR}/addons/fine_tune_z.py"
    fi
else
    echo "[INFO] KlipperScreen not detected at ${KS_DIR}; skipping KlipperScreen add-ons."
fi

# 3. Optional Mainsail Build Plates dashboard panel setup
read -r -p "Configure a dedicated 'Build Plates' dashboard panel in Mainsail via Moonraker (${MOONRAKER_URL})? [Y/n] " ans
if [[ "${ans:-Y}" =~ ^[Yy]$ ]]; then
    python3 "${SCRIPT_DIR}/scripts/setup-mainsail-panel.py" --moonraker "${MOONRAKER_URL}"
fi

echo ""
echo "=== Next Manual Steps ==="
echo "1. Add '[include macros/build_plates.cfg]', '[save_variables]', and '[respond]' to printer.cfg"
echo "   (see examples/printer_cfg_snippet.cfg)."
echo "2. Integrate PRINT_START / _PRINT_START_CONTINUE and RESUME / CANCEL_PRINT"
echo "   (see examples/print_start_snippet.cfg and examples/pause_resume_snippet.cfg)."
echo "3. Enable KlipperScreen Add-ons (enable_addons = True) and add the menu entries"
echo "   from klipperscreen/KlipperScreen.conf.example."
echo "4. Edit your plate list in ${MACRO_DIR}/build_plates.cfg and restart Klipper + KlipperScreen."
