import logging
import re
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from panels import fine_tune as stock_fine_tune


class Panel(stock_fine_tune.Panel):
    z_deltas = ["0.005", "0.01", "0.025", "0.05"]
    z_delta = "0.01"

    def __init__(self, screen, title):
        title = title or _("Fine Tuning")
        # Call ScreenPanel.__init__ directly so we can build the expanded Z grid cleanly
        stock_fine_tune.ScreenPanel.__init__(self, screen, title)

        self.z_deltas = list(self.z_deltas)
        self.z_delta = "0.01" if "0.01" in self.z_deltas else self.z_deltas[0]
        self.speed_deltas = ["5", "25"]
        self.s_delta = self.speed_deltas[-1]
        self.extrude_deltas = ["1", "2"]
        self.e_delta = self.extrude_deltas[-1]
        self.speed = self.extrusion = 100
        self.z_offset = 0.0

        if self.ks_printer_cfg is not None:
            bs = self.ks_printer_cfg.get("z_babystep_values", "")
            if re.match(r"^[0-9,\.\s]+$", bs):
                parsed = [str(i.strip()) for i in bs.split(",") if i.strip()]
                if 2 <= len(parsed) <= 6:
                    self.z_deltas = parsed
                    self.z_delta = "0.01" if "0.01" in self.z_deltas else self.z_deltas[0]

        # 2-column grid for Z deltas so 4 Mainsail-style steps stay large & touch-friendly
        zgrid = Gtk.Grid(column_homogeneous=True, row_homogeneous=True)
        cols = 2 if len(self.z_deltas) > 2 else len(self.z_deltas)
        for j, i in enumerate(self.z_deltas):
            btn = self._gtk.Button(label=i)
            btn.connect("clicked", self.change_percent_delta, "z_offset", i)
            ctx = btn.get_style_context()
            ctx.add_class("horizontal_togglebuttons")
            if i == self.z_delta:
                ctx.add_class("horizontal_togglebuttons_active")
            self.labels[f"zdelta{i}"] = btn
            zgrid.attach(btn, j % cols, j // cols, 1, 1)

        spdgrid = Gtk.Grid()
        for j, i in enumerate(self.speed_deltas):
            btn = self._gtk.Button(label=f"{i}%")
            btn.connect("clicked", self.change_percent_delta, "speed", int(i))
            ctx = btn.get_style_context()
            ctx.add_class("horizontal_togglebuttons")
            if i == self.s_delta:
                ctx.add_class("horizontal_togglebuttons_active")
            self.labels[f"sdelta{i}"] = btn
            spdgrid.attach(btn, j, 0, 1, 1)

        extgrid = Gtk.Grid()
        for j, i in enumerate(self.extrude_deltas):
            btn = self._gtk.Button(label=f"{i}%")
            btn.connect("clicked", self.change_percent_delta, "extrude", int(i))
            ctx = btn.get_style_context()
            ctx.add_class("horizontal_togglebuttons")
            if i == self.e_delta:
                ctx.add_class("horizontal_togglebuttons_active")
            self.labels[f"edelta{i}"] = btn
            extgrid.attach(btn, j, 0, 1, 1)

        grid = Gtk.Grid(column_homogeneous=True)

        self.labels["z+"] = self._gtk.Button("z-farther", "Z+", "color1")
        self.labels["z-"] = self._gtk.Button("z-closer", "Z-", "color1")
        self.labels["zoffset"] = self._gtk.Button(
            "refresh", "  0.000" + _("mm"), "color1", self.bts, Gtk.PositionType.LEFT, 1
        )
        self.labels["save_plate_z"] = self._gtk.Button(
            "complete", _("Save to Plate"), "color2"
        )
        self.labels["speed+"] = self._gtk.Button("speed+", _("Speed +"), "color3")
        self.labels["speed-"] = self._gtk.Button("speed-", _("Speed -"), "color3")
        self.labels["speedfactor"] = self._gtk.Button(
            "refresh", "  100%", "color3", self.bts, Gtk.PositionType.LEFT, 1
        )
        self.labels["extrude+"] = self._gtk.Button("flow+", _("Extrusion +"), "color4")
        self.labels["extrude-"] = self._gtk.Button("flow-", _("Extrusion -"), "color4")
        self.labels["extrudefactor"] = self._gtk.Button(
            "refresh", "  100%", "color4", self.bts, Gtk.PositionType.LEFT, 1
        )

        if self._screen.vertical_mode:
            grid.attach(self.labels["z+"], 0, 0, 1, 1)
            grid.attach(self.labels["z-"], 1, 0, 1, 1)
            grid.attach(self.labels["zoffset"], 2, 0, 1, 1)
            grid.attach(zgrid, 0, 1, 2, 1)
            grid.attach(self.labels["save_plate_z"], 2, 1, 1, 1)
            grid.attach(self.labels["speed-"], 0, 2, 1, 1)
            grid.attach(self.labels["speed+"], 1, 2, 1, 1)
            grid.attach(self.labels["speedfactor"], 2, 2, 1, 1)
            grid.attach(spdgrid, 0, 3, 3, 1)
            grid.attach(self.labels["extrude-"], 0, 4, 1, 1)
            grid.attach(self.labels["extrude+"], 1, 4, 1, 1)
            grid.attach(self.labels["extrudefactor"], 2, 4, 1, 1)
            grid.attach(extgrid, 0, 5, 3, 1)
        else:
            grid.attach(self.labels["zoffset"], 0, 0, 1, 1)
            grid.attach(self.labels["z+"], 0, 1, 1, 1)
            grid.attach(self.labels["z-"], 0, 2, 1, 1)
            grid.attach(zgrid, 0, 3, 1, 1)
            grid.attach(self.labels["save_plate_z"], 0, 4, 1, 1)
            grid.attach(self.labels["speedfactor"], 1, 0, 1, 1)
            grid.attach(self.labels["speed+"], 1, 1, 1, 1)
            grid.attach(self.labels["speed-"], 1, 2, 1, 1)
            grid.attach(spdgrid, 1, 3, 1, 2)
            grid.attach(self.labels["extrudefactor"], 2, 0, 1, 1)
            grid.attach(self.labels["extrude+"], 2, 1, 1, 1)
            grid.attach(self.labels["extrude-"], 2, 2, 1, 1)
            grid.attach(extgrid, 2, 3, 1, 2)

        self.labels["z+"].connect("clicked", self.change_babystepping, "+")
        self.labels["zoffset"].connect("clicked", self.change_babystepping, "reset")
        self.labels["z-"].connect("clicked", self.change_babystepping, "-")
        self.labels["save_plate_z"].connect("clicked", self._save_plate_offset)
        self.labels["speed+"].connect("clicked", self.change_speed, "+")
        self.labels["speedfactor"].connect("clicked", self.change_speed, "reset")
        self.labels["speed-"].connect("clicked", self.change_speed, "-")
        self.labels["extrude+"].connect("clicked", self.change_extrusion, "+")
        self.labels["extrudefactor"].connect("clicked", self.change_extrusion, "reset")
        self.labels["extrude-"].connect("clicked", self.change_extrusion, "-")

        self.content.add(grid)

    def _save_plate_offset(self, widget):
        self._screen._send_action(
            widget, "printer.gcode.script", {"script": "SAVE_PLATE_OFFSET"}
        )

    def change_percent_delta(self, widget, array, delta):
        logging.info(f"### Delta {delta}")
        if array == "z_offset":
            old_key = f"zdelta{self.z_delta}"
            if old_key in self.labels:
                self.labels[old_key].get_style_context().remove_class(
                    "horizontal_togglebuttons_active"
                )
            self.z_delta = str(delta)
        elif array == "speed":
            self.labels[f"sdelta{self.s_delta}"].get_style_context().remove_class(
                "horizontal_togglebuttons_active"
            )
            self.s_delta = delta
        elif array == "extrude":
            self.labels[f"edelta{self.e_delta}"].get_style_context().remove_class(
                "horizontal_togglebuttons_active"
            )
            self.e_delta = delta
        widget.get_style_context().add_class("horizontal_togglebuttons_active")


def init(screen):
    orig_load_panel = screen._load_panel

    def _custom_load_panel(panel):
        if panel == "fine_tune":
            return sys.modules[__name__]
        return orig_load_panel(panel)

    screen._load_panel = _custom_load_panel
    logging.info("Fine Tuning Z-offset add-on registered (0.005, 0.01, 0.025, 0.05)")
