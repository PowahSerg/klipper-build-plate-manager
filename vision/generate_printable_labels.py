#!/usr/bin/env python3
"""
Generate Laser-Printable Cut-Out Build Plate Labels (1:1 Exact mm Scale)
----------------------------------------------------------------------
Zero-dependency pure-Python generator producing ready-to-print vector sheets
for monochrome or color laser printers:

  Outputs under vision/printable/:
    - plate_labels_A4.pdf       (210 x 297 mm — ISO / EU / AU / UK / Global)
    - plate_labels_Letter.pdf   (215.9 x 279.4 mm — US / Canada / Mexico Letter)
    - plate_labels_Legal.pdf    (215.9 x 355.6 mm — US Legal)
    - plate_labels_JIS_B5.pdf   (182 x 257 mm — Japan / East Asia JIS B5)
    - plate_labels_A5.pdf       (148 x 210 mm — Compact ISO A5, 1 set)
    - plate_labels_A4.svg       (Editable vector SVG at exact mm scale)

Each sheet includes:
  - 2 copies of all 15 build plate binary strip tags (Tag #01 .. Tag #15)
  - Exact 54.0 x 8.0 mm geometry matching vision/detect_plate.py:
      2.0 mm left/right white border, 1.5 mm top/bottom white border,
      10 x (5.0 x 5.0 mm) binary slots with even-parity verification
  - External corner crop marks (no dark border inside the white quiet zone!)
    plus an ultra-light gray trim guide so cut strips keep crisp white edges
  - 100 mm scale-verification ruler to confirm 100% / Actual Size printing

Attribution: Blame @shorty_au for making me build this.
"""

from pathlib import Path
from typing import List, Tuple

# Exact mm dimensions matching vision/detect_plate.py & vision/generate_3mf_labels.py
SLOT_W = 5.0
SLOT_H = 5.0
MARGIN_X = 2.0
MARGIN_Y = 1.5
STRIP_W = 10 * SLOT_W + 2 * MARGIN_X  # 54.0 mm
STRIP_H = SLOT_H + 2 * MARGIN_Y       # 8.0 mm

MM_TO_PT = 72.0 / 25.4  # Exact PostScript/PDF points per millimeter


def tag_slots(tag_id: int) -> List[int]:
    """Return 10-slot binary strip pattern for Tag ID 1..15 with even parity."""
    if not (1 <= tag_id <= 15):
        raise ValueError(f"tag_id must be 1..15, got {tag_id}")
    b3 = (tag_id >> 3) & 1
    b2 = (tag_id >> 2) & 1
    b1 = (tag_id >> 1) & 1
    b0 = tag_id & 1
    parity = (b3 + b2 + b1 + b0) % 2
    return [1, 1, 0, b3, b2, b1, b0, parity, 0, 1]


def pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class SimpleVectorPDF:
    """Minimal, zero-dependency PDF 1.4 writer using top-left millimeter coordinates."""

    def __init__(self, width_mm: float, height_mm: float):
        self.w_mm = width_mm
        self.h_mm = height_mm
        self.w_pt = width_mm * MM_TO_PT
        self.h_pt = height_mm * MM_TO_PT
        self.ops: List[str] = []

    def _x(self, x_mm: float) -> float:
        return x_mm * MM_TO_PT

    def _y(self, y_mm: float) -> float:
        return (self.h_mm - y_mm) * MM_TO_PT

    def rect_fill(self, x_mm: float, y_mm: float, w_mm: float, h_mm: float, gray: float = 0.0):
        # PDF rect uses bottom-left corner (x, y_bottom)
        x = self._x(x_mm)
        y = self._y(y_mm + h_mm)
        w = w_mm * MM_TO_PT
        h = h_mm * MM_TO_PT
        self.ops.append(f"{gray:.3f} g {x:.3f} {y:.3f} {w:.3f} {h:.3f} re f")

    def rect_stroke(
        self,
        x_mm: float,
        y_mm: float,
        w_mm: float,
        h_mm: float,
        gray: float = 0.80,
        line_w_mm: float = 0.12,
        dash_mm: Tuple[float, float] = None,
    ):
        x = self._x(x_mm)
        y = self._y(y_mm + h_mm)
        w = w_mm * MM_TO_PT
        h = h_mm * MM_TO_PT
        lw = line_w_mm * MM_TO_PT
        self.ops.append("q")
        self.ops.append(f"{gray:.3f} G {lw:.3f} w")
        if dash_mm:
            d1, d2 = dash_mm[0] * MM_TO_PT, dash_mm[1] * MM_TO_PT
            self.ops.append(f"[{d1:.2f} {d2:.2f}] 0 d")
        self.ops.append(f"{x:.3f} {y:.3f} {w:.3f} {h:.3f} re S")
        self.ops.append("Q")

    def line(
        self,
        x1_mm: float,
        y1_mm: float,
        x2_mm: float,
        y2_mm: float,
        gray: float = 0.0,
        line_w_mm: float = 0.2,
    ):
        lw = line_w_mm * MM_TO_PT
        self.ops.append(
            f"{gray:.3f} G {lw:.3f} w {self._x(x1_mm):.3f} {self._y(y1_mm):.3f} m "
            f"{self._x(x2_mm):.3f} {self._y(y2_mm):.3f} l S"
        )

    def text(
        self,
        x_mm: float,
        y_mm: float,
        txt: str,
        size_pt: float = 8.0,
        bold: bool = False,
        gray: float = 0.0,
    ):
        font = "/F2" if bold else "/F1"
        self.ops.append(
            f"BT {gray:.3f} g {font} {size_pt:.2f} Tf "
            f"{self._x(x_mm):.3f} {self._y(y_mm):.3f} Td ({pdf_escape(txt)}) Tj ET"
        )

    def build_bytes(self) -> bytes:
        stream_data = ("\n".join(self.ops) + "\n").encode("latin-1")

        objects: List[bytes] = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            (
                f"<< /Type /Page /Parent 2 0 R "
                f"/MediaBox [0 0 {self.w_pt:.3f} {self.h_pt:.3f}] "
                f"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> "
                f"/Contents 6 0 R >>"
            ).encode("ascii"),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
            b"<< /Length " + str(len(stream_data)).encode("ascii") + b" >>\nstream\n" + stream_data + b"endstream",
        ]

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for idx, obj in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            out.extend(obj)
            out.extend(b"\nendobj\n")

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        out.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_pos}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(out)


def draw_crop_marks_pdf(pdf: SimpleVectorPDF, x: float, y: float, w: float, h: float):
    """Draw external corner crop marks offset 1.2 mm outside the white strip quiet zone."""
    gap = 1.2
    length = 2.6
    gray = 0.25
    lw = 0.18
    # Top-left
    pdf.line(x - gap - length, y, x - gap, y, gray, lw)
    pdf.line(x, y - gap - length, x, y - gap, gray, lw)
    # Top-right
    pdf.line(x + w + gap, y, x + w + gap + length, y, gray, lw)
    pdf.line(x + w, y - gap - length, x + w, y - gap, gray, lw)
    # Bottom-left
    pdf.line(x - gap - length, y + h, x - gap, y + h, gray, lw)
    pdf.line(x, y + h + gap, x, y + h + gap + length, gray, lw)
    # Bottom-right
    pdf.line(x + w + gap, y + h, x + w + gap + length, y + h, gray, lw)
    pdf.line(x + w, y + h + gap, x + w, y + h + gap + length, gray, lw)


def generate_pdf_sheet(path: Path, width_mm: float, height_mm: float, paper_label: str):
    pdf = SimpleVectorPDF(width_mm, height_mm)

    # Header
    left_margin = 10.0 if width_mm < 190.0 else 14.0
    title_sz = 9.0 if width_mm < 170.0 else (10.0 if width_mm < 195.0 else 11.0)
    sub_sz = 6.2 if width_mm < 170.0 else 7.5
    pdf.text(
        left_margin,
        12.5 if height_mm < 230.0 else 13.5,
        f"Klipper Build Plate Manager - Binary Strip Labels ({paper_label} - 1:1 Scale)",
        size_pt=title_sz,
        bold=True,
    )
    pdf.text(
        left_margin,
        16.8 if height_mm < 230.0 else 18.2,
        "PRINT AT 100% / ACTUAL SIZE (disable Fit to Page). Cut along outer crop marks.",
        size_pt=sub_sz,
        gray=0.25,
    )

    # 100 mm Calibration Ruler
    ruler_x = left_margin
    ruler_y = 20.5 if height_mm < 230.0 else 22.5
    pdf.line(ruler_x, ruler_y, ruler_x + 100.0, ruler_y, gray=0.0, line_w_mm=0.25)
    for mm in range(0, 101, 5):
        tick_h = 3.0 if mm % 10 == 0 else 1.6
        pdf.line(ruler_x + mm, ruler_y, ruler_x + mm, ruler_y + tick_h, gray=0.0, line_w_mm=0.2)
        if mm % 20 == 0:
            pdf.text(ruler_x + mm - (1.0 if mm > 0 else 0.0), ruler_y + 5.6, f"{mm}", size_pt=6.2, gray=0.2)
    ruler_lbl_x = ruler_x + (102.0 if width_mm >= 170.0 else 72.0)
    ruler_lbl_y = ruler_y + (2.4 if width_mm >= 170.0 else 8.8)
    pdf.text(ruler_lbl_x, ruler_lbl_y, "100 mm scale check", size_pt=6.8, bold=True, gray=0.2)

    # Adapt columns & row pitch to page size (2 columns on >=175mm wide, 1 column on compact A5)
    num_cols = 2 if width_mm >= 175.0 else 1
    col_block_w = 74.0 if width_mm < 195.0 else 78.0
    col_gap = 6.0 if width_mm < 195.0 else 12.0
    total_grid_w = num_cols * col_block_w + (num_cols - 1) * col_gap
    grid_x0 = (width_mm - total_grid_w) / 2.0

    start_y = 33.5 if height_mm < 230.0 else 37.5
    footer_reserve = 17.5 if height_mm < 230.0 else 22.0
    avail_h = height_mm - start_y - footer_reserve
    row_pitch = min(14.5, max(10.0, avail_h / 15.0))

    for col in range(num_cols):
        col_x = grid_x0 + col * (col_block_w + col_gap)
        strip_x = col_x + (16.5 if width_mm < 195.0 else 18.0)
        copy_label = "Set A" if col == 0 else "Set B (Spare / Bottom)"
        pdf.text(strip_x, start_y - 4.2, copy_label, size_pt=7.2, bold=True, gray=0.3)

        for row_idx, tag_id in enumerate(range(1, 16)):
            y = start_y + row_idx * row_pitch
            slots = tag_slots(tag_id)
            bit_str = "".join(str(b) for b in slots[3:7])

            # Human-readable Tag ID outside the cut zone
            pdf.text(col_x, y + 3.8, f"Tag #{tag_id:02d}", size_pt=7.5 if width_mm < 195.0 else 8.0, bold=True, gray=0.1)
            pdf.text(col_x, y + 6.9, f"({bit_str})", size_pt=5.8, gray=0.45)

            # White strip background + very faint cut guide + external crop marks
            pdf.rect_fill(strip_x, y, STRIP_W, STRIP_H, gray=1.0)
            pdf.rect_stroke(strip_x, y, STRIP_W, STRIP_H, gray=0.82, line_w_mm=0.10, dash_mm=(1.2, 1.2))
            draw_crop_marks_pdf(pdf, strip_x, y, STRIP_W, STRIP_H)

            # 10 binary slots (5.0 x 5.0 mm each)
            for i, bit in enumerate(slots):
                if bit == 1:
                    sx = strip_x + MARGIN_X + i * SLOT_W
                    sy = y + MARGIN_Y
                    pdf.rect_fill(sx, sy, SLOT_W, SLOT_H, gray=0.0)

    # Footer instructions
    footer_y = height_mm - (13.5 if height_mm < 230.0 else 19.0)
    pdf.line(left_margin, footer_y - 3.0, width_mm - left_margin, footer_y - 3.0, gray=0.7, line_w_mm=0.2)
    tips = (
        [
            "Tested live on a Voron 2.4 using plain laser-printed paper covered with clear tape on the front ear.",
            "Keep full white border around black blocks and use bright neutral-white chamber lighting during scan.",
        ]
        if height_mm < 230.0
        else [
            "Tested live on a Voron 2.4 using plain laser-printed paper with a piece of clear tape over it on the front plate ear.",
            "Alternative: Print on matte white laser polyester/vinyl sticker paper (heat-resistant to 110-120C, low glare).",
            "Detection tip: Keep the full white border around the black blocks (54.0 x 8.0 mm) and use bright neutral-white chamber lighting.",
        ]
    )
    for i, line in enumerate(tips):
        pdf.text(left_margin, footer_y + i * 3.9, line, size_pt=6.0 if width_mm < 170.0 else 7.0, gray=0.25)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pdf.build_bytes())


def generate_svg_sheet(path: Path, width_mm: float = 210.0, height_mm: float = 297.0):
    """Generate an exact 1:1 mm scale SVG sheet (A4) for laser printing or vector editing."""
    lines: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm}mm" height="{height_mm}mm" '
        f'viewBox="0 0 {width_mm} {height_mm}">',
        f'  <rect x="0" y="0" width="{width_mm}" height="{height_mm}" fill="#ffffff"/>',
        '  <style>',
        '    .title { font: bold 3.9px Helvetica, Arial, sans-serif; fill: #000000; }',
        '    .sub { font: 2.6px Helvetica, Arial, sans-serif; fill: #444444; }',
        '    .tag { font: bold 2.8px Helvetica, Arial, sans-serif; fill: #1a1a1a; }',
        '    .bits { font: 2.1px monospace; fill: #777777; }',
        '    .crop { stroke: #404040; stroke-width: 0.18; fill: none; }',
        '    .guide { stroke: #d0d0d0; stroke-width: 0.10; stroke-dasharray: 1.2 1.2; fill: #ffffff; }',
        '  </style>',
    ]

    left_margin = 14.0
    lines.append(
        f'  <text x="{left_margin}" y="13.5" class="title">'
        'Klipper Build Plate Manager - Laser-Printable Binary Strip Labels (A4 - 1:1 Scale)</text>'
    )
    lines.append(
        f'  <text x="{left_margin}" y="18.2" class="sub">'
        'PRINT AT 100% / ACTUAL SIZE. Cut along outer crop marks to preserve the 2.0mm / 1.5mm white border.</text>'
    )

    # 100 mm ruler
    ruler_x, ruler_y = left_margin, 22.5
    lines.append(
        f'  <line x1="{ruler_x}" y1="{ruler_y}" x2="{ruler_x + 100}" y2="{ruler_y}" '
        'stroke="#000000" stroke-width="0.25"/>'
    )
    for mm in range(0, 101, 5):
        tick_h = 3.2 if mm % 10 == 0 else 1.8
        lines.append(
            f'  <line x1="{ruler_x + mm}" y1="{ruler_y}" x2="{ruler_x + mm}" y2="{ruler_y + tick_h}" '
            'stroke="#000000" stroke-width="0.2"/>'
        )
        if mm % 20 == 0:
            lines.append(f'  <text x="{ruler_x + mm}" y="{ruler_y + 6.0}" class="sub">{mm}</text>')
    lines.append(
        f'  <text x="{ruler_x + 103}" y="{ruler_y + 2.5}" class="tag">100 mm scale check</text>'
    )

    col_block_w = 78.0
    col_gap = 12.0
    grid_x0 = (width_mm - (2 * col_block_w + col_gap)) / 2.0
    start_y = 37.5
    row_pitch = 14.3

    for col in range(2):
        col_x = grid_x0 + col * (col_block_w + col_gap)
        strip_x = col_x + 18.0
        copy_label = "Set A" if col == 0 else "Set B (Spare / Bottom)"
        lines.append(f'  <text x="{strip_x}" y="{start_y - 5.2}" class="tag">{copy_label}</text>')

        for row_idx, tag_id in enumerate(range(1, 16)):
            y = start_y + row_idx * row_pitch
            slots = tag_slots(tag_id)
            bit_str = "".join(str(b) for b in slots[3:7])

            lines.append(f'  <g id="tag_{tag_id:02d}_col{col}">')
            lines.append(f'    <text x="{col_x}" y="{y + 3.8}" class="tag">Tag #{tag_id:02d}</text>')
            lines.append(f'    <text x="{col_x}" y="{y + 6.9}" class="bits">({bit_str})</text>')
            lines.append(f'    <rect x="{strip_x}" y="{y}" width="{STRIP_W}" height="{STRIP_H}" class="guide"/>')

            # External crop marks
            gap, length = 1.2, 2.6
            crop_segs = [
                (strip_x - gap - length, y, strip_x - gap, y),
                (strip_x, y - gap - length, strip_x, y - gap),
                (strip_x + STRIP_W + gap, y, strip_x + STRIP_W + gap + length, y),
                (strip_x + STRIP_W, y - gap - length, strip_x + STRIP_W, y - gap),
                (strip_x - gap - length, y + STRIP_H, strip_x - gap, y + STRIP_H),
                (strip_x, y + STRIP_H + gap, strip_x, y + STRIP_H + gap + length),
                (strip_x + STRIP_W + gap, y + STRIP_H, strip_x + STRIP_W + gap + length, y + STRIP_H),
                (strip_x + STRIP_W, y + STRIP_H + gap, strip_x + STRIP_W, y + STRIP_H + gap + length),
            ]
            for x1, y1, x2, y2 in crop_segs:
                lines.append(f'    <line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" class="crop"/>')

            for i, bit in enumerate(slots):
                if bit == 1:
                    sx = strip_x + MARGIN_X + i * SLOT_W
                    sy = y + MARGIN_Y
                    lines.append(
                        f'    <rect x="{sx:.2f}" y="{sy:.2f}" width="{SLOT_W:.2f}" height="{SLOT_H:.2f}" fill="#000000"/>'
                    )
            lines.append('  </g>')

    lines.append('</svg>')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    out_dir = Path(__file__).resolve().parent / "printable"
    specs = [
        ("plate_labels_A4.pdf", 210.0, 297.0, "A4"),
        ("plate_labels_Letter.pdf", 215.9, 279.4, "US Letter"),
        ("plate_labels_Legal.pdf", 215.9, 355.6, "US Legal"),
        ("plate_labels_JIS_B5.pdf", 182.0, 257.0, "JIS B5"),
        ("plate_labels_A5.pdf", 148.0, 210.0, "A5"),
    ]
    for fname, w_mm, h_mm, label in specs:
        generate_pdf_sheet(out_dir / fname, w_mm, h_mm, label)
    a4_svg = out_dir / "plate_labels_A4.svg"
    generate_svg_sheet(a4_svg, 210.0, 297.0)

    print("Generated:")
    for fname, _, _, _ in specs:
        print(f"  - {out_dir / fname}")
    print(f"  - {a4_svg}")


if __name__ == "__main__":
    main()
