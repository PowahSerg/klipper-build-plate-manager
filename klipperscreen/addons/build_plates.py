import logging
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from ks_includes.screen_panel import ScreenPanel


class Panel(ScreenPanel):
    def __init__(self, screen, title):
        title = title or _("Build Plates")
        super().__init__(screen, title)

        self.plates = {}
        self.plate_order = []
        self.active_plate = "textured_pei"
        self.plate_offsets = {}
        self.awaiting_plate = False
        self.live_z = 0.0
        self.plate_buttons = {}
        self.z_steps = ["0.005", "0.01", "0.025", "0.05"]
        self.z_step = "0.01"
        self.step_buttons = {}

        # Status header
        self.status_label = Gtk.Label(
            label="Loading build plates...",
            hexpand=True,
            halign=Gtk.Align.CENTER,
            wrap=True,
        )
        self.status_label.get_style_context().add_class("description")

        # Scrollable 2-column grid for plates
        self.plate_grid = Gtk.Grid(
            column_homogeneous=True,
            row_homogeneous=True,
            column_spacing=8,
            row_spacing=8,
        )
        scroll = self._gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(self.plate_grid)

        # Step selector row (Mainsail-style increments)
        step_box = Gtk.Box(homogeneous=True, spacing=4)
        step_box.set_vexpand(False)
        for step in self.z_steps:
            sbtn = self._gtk.Button(label=f"{step} mm")
            sbtn.set_vexpand(False)
            ctx = sbtn.get_style_context()
            ctx.add_class("horizontal_togglebuttons")
            if step == self.z_step:
                ctx.add_class("horizontal_togglebuttons_active")
            sbtn.connect("clicked", self._select_step, step)
            self.step_buttons[step] = sbtn
            step_box.add(sbtn)

        # Bottom action bar for Z-offset management
        action_box = Gtk.Box(homogeneous=True, spacing=8)
        action_box.set_vexpand(False)

        self.btn_minus = self._gtk.Button("z-closer", f"-{self.z_step}", "color1")
        self.btn_minus.connect("clicked", self._nudge_offset, -1)

        self.btn_plus = self._gtk.Button("z-farther", f"+{self.z_step}", "color2")
        self.btn_plus.connect("clicked", self._nudge_offset, 1)

        btn_save = self._gtk.Button("complete", "Save Live Z", "color3")
        btn_save.connect("clicked", self._save_live_z)

        btn_zero = self._gtk.Button("refresh", "Zero Z", "color4")
        btn_zero.connect("clicked", self._zero_offset)

        for btn in (self.btn_minus, self.btn_plus, btn_save, btn_zero):
            btn.set_vexpand(False)
            action_box.add(btn)

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        main_box.pack_start(self.status_label, False, False, 2)
        main_box.pack_start(scroll, True, True, 0)
        main_box.pack_end(action_box, False, False, 2)
        main_box.pack_end(step_box, False, False, 2)

        self.content.add(main_box)

    def activate(self):
        homing_origin = self._printer.get_stat("gcode_move", "homing_origin")
        if homing_origin and len(homing_origin) >= 3:
            self.live_z = float(homing_origin[2])
        self._refresh_state()

    def process_update(self, action, data):
        if action == "notify_status_update":
            if "gcode_move" in data and "homing_origin" in data["gcode_move"]:
                origin = data["gcode_move"]["homing_origin"]
                if origin and len(origin) >= 3:
                    self.live_z = float(origin[2])
                    self._update_status_label()
        elif action == "notify_gcode_response":
            if any(
                token in data
                for token in (
                    "Active build plate set to",
                    "Saved Z offset",
                    "Set Z offset",
                    "Build plate:",
                )
            ):
                GLib.timeout_add(200, self._refresh_state)

    def _refresh_state(self):
        if self._screen._ws is None:
            return False
        self._screen._ws.send_method(
            "printer.objects.query",
            {
                "objects": {
                    "save_variables": None,
                    "gcode_macro _BUILD_PLATES": None,
                    "gcode_move": ["homing_origin"],
                }
            },
            self._on_state_loaded,
        )
        return False

    def _on_state_loaded(self, result, method, params):
        if method != "printer.objects.query":
            return
        status = (result or {}).get("result", {}).get("status", {})
        bp = status.get("gcode_macro _BUILD_PLATES", {})
        svv = status.get("save_variables", {}).get("variables", {})
        homing_origin = status.get("gcode_move", {}).get("homing_origin")

        if homing_origin and len(homing_origin) >= 3:
            self.live_z = float(homing_origin[2])

        self.plates = bp.get("plates", {})
        self.plate_order = bp.get("plate_order", list(self.plates.keys()))
        self.awaiting_plate = bool(bp.get("awaiting_plate", False))
        self.active_plate = str(svv.get("active_plate", "textured_pei"))

        self.plate_offsets = {}
        for key in self.plate_order:
            try:
                self.plate_offsets[key] = float(svv.get(f"plate_offset_{key}", 0.05))
            except (TypeError, ValueError):
                self.plate_offsets[key] = 0.05

        self._rebuild_grid()
        self._update_status_label()

    def _update_status_label(self):
        info = self.plates.get(self.active_plate, {})
        name = info.get("name", self.active_plate)
        saved_z = self.plate_offsets.get(self.active_plate, 0.05)
        self.status_label.set_markup(
            f"<b>Active:</b> {GLib.markup_escape_text(name)}   |   "
            f"<b>Saved Z:</b> {saved_z:+.3f} mm   |   "
            f"<b>Live Z:</b> {self.live_z:+.3f} mm"
        )

    def _rebuild_grid(self):
        for child in list(self.plate_grid.get_children()):
            self.plate_grid.remove(child)
        self.plate_buttons.clear()

        if not self.plate_order:
            empty = Gtk.Label(label="No build plates configured in _BUILD_PLATES.")
            self.plate_grid.attach(empty, 0, 0, 2, 1)
            self.plate_grid.show_all()
            return

        for idx, key in enumerate(self.plate_order):
            info = self.plates.get(key, {})
            name = info.get("name", key)
            max_bed = info.get("max_bed_temp", 0)
            offset = self.plate_offsets.get(key, 0.05)
            is_active = key == self.active_plate

            prefix = "✓ " if is_active else ""
            label_text = f"{prefix}{name}\nZ: {offset:+.3f} mm  |  Max {max_bed}°C"

            btn = self._gtk.Button(None, label_text, "color3" if is_active else "color4")
            if is_active:
                btn.get_style_context().add_class("button_active")
            btn.connect("clicked", self._on_plate_clicked, key)
            self.plate_buttons[key] = btn

            col = idx % 2
            row = idx // 2
            self.plate_grid.attach(btn, col, row, 1, 1)

        self.plate_grid.show_all()

    def _on_plate_clicked(self, widget, key):
        macro = "_PLATE_SELECT" if self.awaiting_plate else "_PLATE_SET_IDLE"
        self._screen._send_action(
            widget,
            "printer.gcode.script",
            {"script": f"{macro} PLATE={key}"},
        )
        GLib.timeout_add(350, self._refresh_state)

    def _select_step(self, widget, step):
        if self.z_step in self.step_buttons:
            self.step_buttons[self.z_step].get_style_context().remove_class(
                "horizontal_togglebuttons_active"
            )
        self.z_step = step
        widget.get_style_context().add_class("horizontal_togglebuttons_active")
        self.btn_minus.set_label(f"-{self.z_step}")
        self.btn_plus.set_label(f"+{self.z_step}")

    def _nudge_offset(self, widget, sign):
        current = self.plate_offsets.get(self.active_plate, 0.05)
        new_offset = round(current + (sign * float(self.z_step)), 4)
        self._screen._send_action(
            widget,
            "printer.gcode.script",
            {"script": f"SET_PLATE_OFFSET PLATE={self.active_plate} OFFSET={new_offset:.4f}"},
        )
        GLib.timeout_add(350, self._refresh_state)

    def _save_live_z(self, widget):
        self._screen._send_action(
            widget,
            "printer.gcode.script",
            {"script": f"SAVE_PLATE_OFFSET PLATE={self.active_plate}"},
        )
        GLib.timeout_add(350, self._refresh_state)

    def _zero_offset(self, widget):
        self._screen._send_action(
            widget,
            "printer.gcode.script",
            {"script": f"SET_PLATE_OFFSET PLATE={self.active_plate} OFFSET=0"},
        )
        GLib.timeout_add(350, self._refresh_state)


def init(screen):
    orig_load_panel = screen._load_panel

    def _custom_load_panel(panel):
        if panel == "build_plates":
            return sys.modules[__name__]
        return orig_load_panel(panel)

    screen._load_panel = _custom_load_panel
    logging.info("Build Plates panel add-on registered")
