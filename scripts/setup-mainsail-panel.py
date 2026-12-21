#!/usr/bin/env python3
"""
Configure a dedicated "Build Plates" dashboard panel in Mainsail via Moonraker's
database API, while keeping your other macros in a separate "Macros" panel
(with the 4 build plate macros hidden from the general Macros panel).

Usage:
    python3 scripts/setup-mainsail-panel.py --moonraker http://127.0.0.1:7125
"""

import argparse
import json
import sys
import urllib.error
import urllib.request

BUILD_PLATES_GROUP_ID = "4b8e2c1a-7d3f-4e9b-a1c5-2f6d8e9a0b1c"
GENERAL_MACROS_GROUP_ID = "9c3f1a7b-2e5d-4a8c-b6e4-1d9f0a2b3c4d"

BUILD_PLATE_MACROS = [
    ("SELECT_PLATE", True, False, True),
    ("SAVE_PLATE_OFFSET", True, True, True),
    ("SET_PLATE_OFFSET", True, True, True),
    ("LIST_PLATES", True, True, True),
]

EXCLUDED_FROM_GENERAL = {
    "SELECT_PLATE",
    "SAVE_PLATE_OFFSET",
    "SET_PLATE_OFFSET",
    "LIST_PLATES",
    "PRINT_START",
    "PRINT_END",
    "PAUSE",
    "RESUME",
    "CANCEL_PRINT",
    "SET_PRINT_STATS_INFO",
}


def api_get(base_url: str, path: str):
    req = urllib.request.Request(f"{base_url.rstrip('/')}{path}")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def api_post(base_url: str, path: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def discover_public_macros(base_url: str) -> list[str]:
    objs = api_get(base_url, "/printer/objects/list")["result"]["objects"]
    macros = []
    for obj in objs:
        if not obj.startswith("gcode_macro "):
            continue
        name = obj[len("gcode_macro ") :]
        if name.startswith("_") or name.upper() in EXCLUDED_FROM_GENERAL:
            continue
        macros.append(name)
    return sorted(macros, key=str.lower)


def get_existing_db_item(base_url: str, key: str):
    try:
        return api_get(base_url, f"/server/database/item?namespace=mainsail&key={key}")["result"]["value"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def inject_panel(layout: list[dict], bp_panel: str, gen_panel: str) -> list[dict]:
    names = [item.get("name") for item in layout]
    new_layout = [item for item in layout if item.get("name") not in ("macros", bp_panel)]
    insert_idx = next((i for i, item in enumerate(new_layout) if item.get("name") == gen_panel), None)
    if insert_idx is None:
        # Place right after extruder-control if present, otherwise at end
        ext_idx = next((i for i, item in enumerate(new_layout) if item.get("name") == "extruder-control"), -1)
        insert_idx = ext_idx + 1 if ext_idx >= 0 else len(new_layout)
        new_layout.insert(insert_idx, {"name": bp_panel, "visible": True})
        if gen_panel not in names:
            new_layout.insert(insert_idx + 1, {"name": gen_panel, "visible": True})
    else:
        new_layout.insert(insert_idx, {"name": bp_panel, "visible": True})
    return new_layout


def main():
    parser = argparse.ArgumentParser(description="Create a dedicated Mainsail Build Plates dashboard panel.")
    parser.add_argument("--moonraker", default="http://127.0.0.1:7125", help="Moonraker base URL")
    args = parser.parse_args()

    bp_panel = f"macrogroup_{BUILD_PLATES_GROUP_ID}"
    gen_panel = f"macrogroup_{GENERAL_MACROS_GROUP_ID}"

    existing_macros = get_existing_db_item(args.moonraker, "macros") or {}
    macrogroups = existing_macros.get("macrogroups", {})

    # 1. Create / update the Build Plates macro group
    macrogroups[BUILD_PLATES_GROUP_ID] = {
        "name": "Build Plates",
        "color": "primary",
        "colorCustom": "#fff",
        "showInStandby": True,
        "showInPrinting": True,
        "showInPause": True,
        "macros": [
            {
                "pos": idx + 1,
                "name": name,
                "color": "group",
                "showInStandby": s_standby,
                "showInPrinting": s_print,
                "showInPause": s_pause,
            }
            for idx, (name, s_standby, s_print, s_pause) in enumerate(BUILD_PLATE_MACROS)
        ],
    }

    # 2. If switching from simple mode and no other groups exist, preserve user macros in a "Macros" group
    other_group_ids = [gid for gid in macrogroups if gid != BUILD_PLATES_GROUP_ID]
    if not other_group_ids:
        public_macros = discover_public_macros(args.moonraker)
        macrogroups[GENERAL_MACROS_GROUP_ID] = {
            "name": "Macros",
            "color": "secondary",
            "colorCustom": "#fff",
            "showInStandby": True,
            "showInPrinting": True,
            "showInPause": True,
            "macros": [
                {
                    "pos": idx + 1,
                    "name": name,
                    "color": "group",
                    "showInStandby": True,
                    "showInPrinting": True,
                    "showInPause": True,
                }
                for idx, name in enumerate(public_macros)
            ],
        }
    else:
        # Remove build plate macros from any existing user macro groups
        for gid in other_group_ids:
            grp_macros = macrogroups[gid].get("macros", [])
            macrogroups[gid]["macros"] = [
                m for m in grp_macros if m.get("name", "").upper() not in {n for n, *_ in BUILD_PLATE_MACROS}
            ]

    api_post(
        args.moonraker,
        "/server/database/item",
        {
            "namespace": "mainsail",
            "key": "macros",
            "value": {
                "mode": "expert",
                "hiddenMacros": existing_macros.get("hiddenMacros", []),
                "macrogroups": macrogroups,
            },
        },
    )

    # 3. Update dashboard layouts so the Build Plates panel appears automatically
    dashboard = get_existing_db_item(args.moonraker, "dashboard") or {}
    defaults = {
        "mobileLayout": [
            {"name": "webcam", "visible": False},
            {"name": "toolhead-control", "visible": True},
            {"name": "extruder-control", "visible": True},
            {"name": "machine-settings", "visible": True},
            {"name": "miscellaneous", "visible": True},
            {"name": "temperature", "visible": True},
            {"name": "miniconsole", "visible": False},
        ],
        "tabletLayout1": [
            {"name": "webcam", "visible": True},
            {"name": "toolhead-control", "visible": True},
            {"name": "extruder-control", "visible": True},
            {"name": "machine-settings", "visible": True},
            {"name": "miscellaneous", "visible": True},
        ],
        "tabletLayout2": [
            {"name": "temperature", "visible": True},
            {"name": "miniconsole", "visible": True},
        ],
        "desktopLayout1": [
            {"name": "webcam", "visible": True},
            {"name": "toolhead-control", "visible": True},
            {"name": "extruder-control", "visible": True},
            {"name": "machine-settings", "visible": True},
            {"name": "miscellaneous", "visible": True},
        ],
        "desktopLayout2": [
            {"name": "temperature", "visible": True},
            {"name": "miniconsole", "visible": True},
        ],
        "widescreenLayout1": [
            {"name": "toolhead-control", "visible": True},
            {"name": "extruder-control", "visible": True},
            {"name": "miscellaneous", "visible": True},
        ],
        "widescreenLayout2": [
            {"name": "temperature", "visible": True},
            {"name": "machine-settings", "visible": True},
        ],
        "widescreenLayout3": [
            {"name": "webcam", "visible": True},
            {"name": "miniconsole", "visible": True},
        ],
    }

    for key in ("mobileLayout", "tabletLayout1", "desktopLayout1", "widescreenLayout1"):
        current = dashboard.get(key, defaults[key])
        dashboard[key] = inject_panel(current, bp_panel, gen_panel)

    for key in ("tabletLayout2", "desktopLayout2", "widescreenLayout2", "widescreenLayout3"):
        dashboard.setdefault(key, defaults[key])

    api_post(
        args.moonraker,
        "/server/database/item",
        {"namespace": "mainsail", "key": "dashboard", "value": dashboard},
    )

    print("Mainsail 'Build Plates' dashboard panel configured successfully! Refresh your browser.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
