-- SPDX-License-Identifier: GPL-3.0-or-later
-- build-plates: Live Build Plate Manager home tile for HelixScreen.
-- Subscribes to Klipper's save_variables and gcode_macro _BUILD_PLATES so the
-- tile always displays the active plate name and its saved Z-offset in real
-- time. Tapping the tile runs SELECT_PLATE to open the plate picker modal.

local plate_name = helix.subject.string("plate_name", "No Plate")
local z_offset   = helix.subject.string("z_offset", "Z: --")
local sub_info   = helix.subject.string("sub_info", "Tap to switch")
local wide       = helix.subject.int("wide", 0)
local show_hdr   = helix.subject.int("show_hdr", 1)

local cached_vars   = {}
local cached_plates = {}
local cached_mode   = "plate_only"

local function prettify_key(key)
    if type(key) ~= "string" or key == "" then
        return "No Plate"
    end
    local s = key:gsub("_", " ")
    s = s:gsub("(%a)([%w']*)", function(a, b)
        return a:upper() .. b:lower()
    end)
    s = s:gsub("Pei", "PEI"):gsub("Peo", "PEO"):gsub("Pey", "PEY"):gsub("Pek", "PEK"):gsub("Up ", "UP ")
    return s
end

local function refresh()
    local active = cached_vars["active_plate"]
    if type(active) ~= "string" or active == "" then
        plate_name:set("No Plate")
        z_offset:set("Z: --")
        sub_info:set("Tap to select")
        return
    end

    local display = prettify_key(active)
    local pinfo = cached_plates[active]
    if type(pinfo) == "table" and type(pinfo.name) == "string" and pinfo.name ~= "" then
        display = pinfo.name
    end
    plate_name:set(display)

    local off_key = "plate_offset_" .. active
    local off_val = tonumber(cached_vars[off_key])
    if off_val ~= nil then
        z_offset:set(string.format("Z: %+.3f mm", off_val))
    else
        z_offset:set("Z: +0.000 mm")
    end

    if cached_mode == "per_plate" then
        sub_info:set("Mode: Per-Plate")
    elseif cached_mode == "blanket" then
        sub_info:set("Mode: Blanket")
    else
        sub_info:set("Tap to switch plate")
    end
end

local sub = helix.moonraker.subscribe({
    ["save_variables"] = {"variables"},
    ["gcode_macro _BUILD_PLATES"] = {"plates", "offset_mode"},
}, function(status)
    if type(status) ~= "table" then
        return
    end
    local sv = status["save_variables"]
    if type(sv) == "table" and type(sv.variables) == "table" then
        cached_vars = sv.variables
    end
    local bp = status["gcode_macro _BUILD_PLATES"]
    if type(bp) == "table" then
        if type(bp.plates) == "table" then
            cached_plates = bp.plates
        end
        if type(bp.offset_mode) == "string" then
            cached_mode = bp.offset_mode
        end
    end
    refresh()
end)

helix.ui.on("open", function()
    local ok, err = helix.gcode("SELECT_PLATE")
    if not ok then
        helix.ui.toast("SELECT_PLATE failed: " .. tostring(err), "error")
    end
end)

helix.widget("tile", {
    on_size = function(cols, rows, w, h)
        wide:set((cols >= 3 or (w and w >= 180)) and 1 or 0)
        show_hdr:set((rows >= 2 or (h and h >= 85)) and 1 or 0)
    end,
})
