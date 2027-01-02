#!/usr/bin/env python3
"""
Generate Brother P-touch 12 mm TZe Build Plate Manager Labels (PT-P710BT Ready)
-------------------------------------------------------------------------------
Zero-dependency generator creating exact 1:1 scale 12 mm TZe tape labels for
all 15 Build Plate Manager binary strip tags (Tag #01 .. Tag #15) in two
variations:

  1. number_only/      -> Binary strip + "#01" .. "#15"
  2. name_and_number/  -> Binary strip + "#01 Textured PEI" .. "#07 Black Textured PEI"
                          (from config/macros/build_plates.cfg) + "#08 Plate 08" .. "#15 Plate 15"

Each variation outputs:
  - A multi-page 1:1 vector PDF (54.0 x 12.0 mm per page, 15 pages) for direct
    printing via Brother P-touch Editor / Windows / macOS / CUPS on 12 mm tape
  - Individual 180 dpi 1-bit monochrome PNGs (383 x 70 px = exact PT-P710BT
    printable band on 12 mm TZe tape) for `ptouch-print` or P-touch Editor
  - Individual 1:1 vector SVGs (54.0 x 12.0 mm)

Camera-detection safe vertical geometry (12.0 mm tape):
  - 0.0 .. 1.8 mm  : Top white quiet zone (includes ~1.06 mm unprintable tape edge)
  - 1.8 .. 6.8 mm  : 10 x (5.0 x 5.0 mm) binary blocks (15.0% .. 56.7% of 12 mm)
  - 6.8 .. 8.5 mm  : 1.7 mm clean white separator gap
  - 8.5 .. 10.7 mm : Crisp human-readable label (70.8% .. 89.2% — completely outside
                     detect_plate.py's upper (15..45%) AND center (30..70%) scan bands!)
  - 10.7 .. 12.0 mm: Bottom white margin (includes ~1.06 mm unprintable tape edge)
"""

import argparse
import ast
import configparser
from pathlib import Path
import re
import struct
import zlib
from typing import Dict, List, Optional, Tuple

# Exact mm dimensions matching vision/detect_plate.py
SLOT_W = 5.0
SLOT_H = 5.0
MARGIN_X = 2.0
STRIP_W = 10 * SLOT_W + 2 * MARGIN_X  # 54.0 mm
TAPE_H = 12.0                         # 12.0 mm TZe tape height

BLOCKS_Y0 = 1.8                       # 1.8 .. 6.8 mm (15.0% .. 56.7%)
TEXT_Y_TOP = 8.5                      # 8.5 .. 10.7 mm (70.8% .. 89.2%)
TEXT_H_MM = 2.2

MM_TO_PT = 72.0 / 25.4
DPI = 180.0
PX_PER_MM = DPI / 25.4                # 7.086614 px/mm

# PT-P710BT native printable height on 12 mm TZe tape is 70 px (~9.88 mm centered)
PNG_W = int(round(STRIP_W * PX_PER_MM))  # 383 px
PNG_H = 70                               # 70 px printable vertical band
UNPRINTABLE_TOP_MM = (TAPE_H - (PNG_H / PX_PER_MM)) / 2.0  # ~1.061 mm

# Generic default plate names (override via --config or --plates)
DEFAULT_PLATE_NAMES: Dict[int, Tuple[str, str]] = {
    1: ("Textured PEI", "textured_pei"),
    2: ("Smooth PEI", "smooth_pei"),
    3: ("Satin PEI", "satin_pei"),
    4: ("PEO/PEY Carbon", "peo_pey"),
    5: ("Garolite / G10", "garolite_g10"),
    6: ("CryoGrip / Cool Plate", "cryogrip_cool"),
    7: ("Glass", "glass"),
}


def slugify(text: str) -> str:
    """Turn a display name into a filesystem-safe slug."""
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return s or "plate"


def parse_tags(spec: str) -> List[int]:
    """Parse tag spec like '1-15' or '1,3,5-7' into a sorted unique list in 1..15."""
    tags = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a.strip()), int(b.strip())
            if lo > hi:
                lo, hi = hi, lo
            for t in range(lo, hi + 1):
                if 1 <= t <= 15:
                    tags.add(t)
        else:
            t = int(part)
            if 1 <= t <= 15:
                tags.add(t)
    if not tags:
        raise ValueError(f"No valid tag IDs in 1..15 found in: {spec!r}")
    return sorted(tags)


def load_plates_from_config(cfg_path: Path) -> Dict[int, Tuple[str, str]]:
    """Load plate display names/order from a build_plates_user.cfg or build_plates.cfg."""
    cp = configparser.RawConfigParser(strict=False, inline_comment_prefixes=("#", ";"))
    read = cp.read(cfg_path, encoding="utf-8")
    if not read:
        raise FileNotFoundError(f"Config file not found: {cfg_path}")
    section = "gcode_macro _BUILD_PLATES"
    if not cp.has_section(section) or not cp.has_option(section, "variable_plates"):
        raise ValueError(f"{cfg_path} does not define [{section}] variable_plates")
    raw_plates = cp.get(section, "variable_plates")
    plates = ast.literal_eval(raw_plates)
    if cp.has_option(section, "variable_plate_order"):
        order = ast.literal_eval(cp.get(section, "variable_plate_order"))
    else:
        order = list(plates.keys())
    result: Dict[int, Tuple[str, str]] = {}
    for idx, key in enumerate(order, start=1):
        if idx > 15:
            break
        info = plates.get(key, {})
        name = str(info.get("name", key))
        result[idx] = (name, slugify(str(key)))
    return result


def parse_inline_plates(spec: str) -> Dict[int, Tuple[str, str]]:
    """Parse '1:Textured PEI,2:Smooth PEI' into a tag -> (name, slug) mapping."""
    result: Dict[int, Tuple[str, str]] = {}
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError(f"Invalid --plates entry {item!r}; expected 'ID:Name'")
        id_str, name = item.split(":", 1)
        tid = int(id_str.strip())
        if not 1 <= tid <= 15:
            raise ValueError(f"Tag ID {tid} out of range (1..15)")
        display = name.strip()
        result[tid] = (display, slugify(display))
    return result

# Crisp 5x7 uppercase/symbol bitmap font for zero-blur 1-bit 180 dpi PNGs
FONT_5X7: Dict[str, List[str]] = {
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "#": ["01010", "01010", "11111", "01010", "11111", "01010", "01010"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
}


def tag_slots(tag_id: int) -> List[int]:
    """Return 10-slot binary strip pattern for Tag ID 1..15 with even parity."""
    b3 = (tag_id >> 3) & 1
    b2 = (tag_id >> 2) & 1
    b1 = (tag_id >> 1) & 1
    b0 = tag_id & 1
    parity = (b3 + b2 + b1 + b0) % 2
    return [1, 1, 0, b3, b2, b1, b0, parity, 0, 1]


def pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_multipage_pdf(path: Path, labels: List[Tuple[int, str]]):
    """Write a multi-page 1:1 mm vector PDF (54.0 x 12.0 mm per page)."""
    w_pt = STRIP_W * MM_TO_PT
    h_pt = TAPE_H * MM_TO_PT

    def x_pt(x_mm: float) -> float:
        return x_mm * MM_TO_PT

    def y_pt(y_mm: float) -> float:
        return (TAPE_H - y_mm) * MM_TO_PT

    # Object layout:
    # 1: Catalog
    # 2: Pages
    # 3: Font Helvetica-Bold (/F1)
    # Then for each page i: (4 + 2*i) = Page, (5 + 2*i) = Contents
    num_pages = len(labels)
    page_ids = [4 + 2 * i for i in range(num_pages)]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)

    objects: List[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids_str}] /Count {num_pages} >>".encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
    ]

    for idx, (tag_id, text_label) in enumerate(labels):
        content_id = 5 + 2 * idx
        ops: List[str] = []
        # White background
        ops.append(f"1.000 g 0.000 0.000 {w_pt:.3f} {h_pt:.3f} re f")

        # 10 binary slots (5.0 x 5.0 mm each) at y = BLOCKS_Y0 .. BLOCKS_Y0 + SLOT_H
        for slot_i, bit in enumerate(tag_slots(tag_id)):
            if bit == 1:
                bx = x_pt(MARGIN_X + slot_i * SLOT_W)
                by = y_pt(BLOCKS_Y0 + SLOT_H)
                bw = SLOT_W * MM_TO_PT
                bh = SLOT_H * MM_TO_PT
                ops.append(f"0.000 g {bx:.3f} {by:.3f} {bw:.3f} {bh:.3f} re f")

        # Human-readable label centered horizontally in bottom band (8.5 .. 10.7 mm)
        font_pt = 6.2
        # Approximate Helvetica-Bold average glyph width (~0.62 * font_pt) to center text cleanly
        est_w_pt = len(text_label) * font_pt * 0.58
        tx = max(x_pt(MARGIN_X), (w_pt - est_w_pt) / 2.0)
        # Baseline at ~10.45 mm from top (cap height ~4.5 pt = 1.59 mm -> 8.86..10.45 mm)
        ty = y_pt(10.45)
        ops.append(f"BT 0.000 g /F1 {font_pt:.2f} Tf {tx:.3f} {ty:.3f} Td ({pdf_escape(text_label)}) Tj ET")

        stream = ("\n".join(ops) + "\n").encode("latin-1")
        page_obj = (
            f"<< /Type /Page /Parent 2 0 R "
            f"/MediaBox [0 0 {w_pt:.3f} {h_pt:.3f}] "
            f"/Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        content_obj = (
            b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream"
        )
        objects.append(page_obj)
        objects.append(content_obj)

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj_num, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{obj_num} 0 obj\n".encode("ascii"))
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

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(out))


def write_svg(path: Path, tag_id: int, text_label: str):
    """Write an individual exact 54.0 x 12.0 mm vector SVG."""
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{STRIP_W}mm" height="{TAPE_H}mm" '
        f'viewBox="0 0 {STRIP_W} {TAPE_H}">',
        f'  <rect x="0" y="0" width="{STRIP_W}" height="{TAPE_H}" fill="#ffffff"/>',
    ]
    for slot_i, bit in enumerate(tag_slots(tag_id)):
        if bit == 1:
            sx = MARGIN_X + slot_i * SLOT_W
            lines.append(
                f'  <rect x="{sx:.2f}" y="{BLOCKS_Y0:.2f}" width="{SLOT_W:.2f}" height="{SLOT_H:.2f}" fill="#000000"/>'
            )
    esc = text_label.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    lines.append(
        f'  <text x="{STRIP_W / 2.0:.2f}" y="10.45" text-anchor="middle" '
        f'font-family="Helvetica, Arial, sans-serif" font-weight="bold" font-size="2.15" fill="#000000">{esc}</text>'
    )
    lines.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    chunk = chunk_type + data
    return struct.pack(">I", len(data)) + chunk + struct.pack(">I", zlib.crc32(chunk) & 0xFFFFFFFF)


def write_png_180dpi(path: Path, tag_id: int, text_label: str):
    """Write a crisp 180 dpi monochrome PNG (383 x 70 px) for Brother PT-P710BT 12 mm tape."""
    # Start with all-white (255) buffer
    buf = [bytearray([255] * PNG_W) for _ in range(PNG_H)]

    def fill_rect(x0: int, y0: int, x1: int, y1: int):
        for y in range(max(0, y0), min(PNG_H, y1)):
            row = buf[y]
            for x in range(max(0, x0), min(PNG_W, x1)):
                row[x] = 0

    # Draw 10 binary blocks mapped into the 70-px printable band
    y_block_0 = int(round((BLOCKS_Y0 - UNPRINTABLE_TOP_MM) * PX_PER_MM))
    y_block_1 = int(round((BLOCKS_Y0 + SLOT_H - UNPRINTABLE_TOP_MM) * PX_PER_MM))
    for slot_i, bit in enumerate(tag_slots(tag_id)):
        if bit == 1:
            x0 = int(round((MARGIN_X + slot_i * SLOT_W) * PX_PER_MM))
            x1 = int(round((MARGIN_X + (slot_i + 1) * SLOT_W) * PX_PER_MM))
            fill_rect(x0, y_block_0, x1, y_block_1)

    # Render crisp 2x scaled 5x7 bitmap text (10x14 px per glyph, 2 px spacing)
    upper = text_label.upper()
    scale = 2
    glyph_w = 5 * scale
    glyph_h = 7 * scale
    spacing = 2
    total_w = len(upper) * (glyph_w + spacing) - spacing if upper else 0
    # If text is very wide, drop spacing to 1 px
    if total_w > PNG_W - 16:
        spacing = 1
        total_w = len(upper) * (glyph_w + spacing) - spacing

    start_x = max(4, (PNG_W - total_w) // 2)
    # Place text starting at TEXT_Y_TOP (8.5 mm -> ~53 px inside 70 px band; 53..67 px)
    start_y = min(PNG_H - glyph_h - 1, int(round((TEXT_Y_TOP - UNPRINTABLE_TOP_MM) * PX_PER_MM)))

    cur_x = start_x
    for ch in upper:
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for gy, row_bits in enumerate(glyph):
            for gx, bit_ch in enumerate(row_bits):
                if bit_ch == "1":
                    fill_rect(
                        cur_x + gx * scale,
                        start_y + gy * scale,
                        cur_x + (gx + 1) * scale,
                        start_y + (gy + 1) * scale,
                    )
        cur_x += glyph_w + spacing

    # Encode 8-bit grayscale PNG with pHYs = 180 dpi (7087 px/m)
    raw = bytearray()
    for row in buf:
        raw.append(0)  # filter type 0 (None)
        raw.extend(row)

    ihdr = struct.pack(">IIBBBBB", PNG_W, PNG_H, 8, 0, 0, 0, 0)
    ppm = int(round(DPI / 0.0254))  # 7087 pixels per meter
    phys = struct.pack(">IIB", ppm, ppm, 1)
    idat = zlib.compress(bytes(raw), level=9)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"pHYs", phys)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def resolve_plate_names(config_path: Optional[Path], inline_spec: Optional[str]) -> Dict[int, Tuple[str, str]]:
    names = dict(DEFAULT_PLATE_NAMES)
    if config_path is not None:
        names = load_plates_from_config(config_path)
    if inline_spec:
        names.update(parse_inline_plates(inline_spec))
    return names


def main():
    parser = argparse.ArgumentParser(
        description="Generate 12 mm Brother P-touch TZe Build Plate Manager labels (PDF, PNG, SVG)."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path.home() / "build_plate_labels_12mm",
        help="Where to write generated labels (default: ~/build_plate_labels_12mm so the repo stays clean for Moonraker updates).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional path to build_plates_user.cfg or build_plates.cfg to read your plate names and order.",
    )
    parser.add_argument(
        "--plates",
        type=str,
        default=None,
        help='Inline plate names, e.g. "1:Textured PEI,2:Smooth PEI,3:Satin PEI". Overrides --config/defaults.',
    )
    parser.add_argument(
        "--tags",
        type=str,
        default="1-15",
        help='Tag IDs to generate (1..15), e.g. "1-15" or "1,2,5-7" (default: 1-15).',
    )
    args = parser.parse_args()

    base_dir = args.output_dir.expanduser().resolve()
    plate_names = resolve_plate_names(args.config.expanduser() if args.config else None, args.plates)
    tag_ids = parse_tags(args.tags)

    # Variation 1: Number only (#01 .. #15)
    num_dir = base_dir / "number_only"
    num_labels: List[Tuple[int, str]] = []
    for tag_id in tag_ids:
        text = f"#{tag_id:02d}"
        num_labels.append((tag_id, text))
        write_png_180dpi(num_dir / "png_180dpi" / f"tag_{tag_id:02d}.png", tag_id, text)
        write_svg(num_dir / "svg" / f"tag_{tag_id:02d}.svg", tag_id, text)
    write_multipage_pdf(num_dir / "all_15_tags_12mm_number_only.pdf", num_labels)

    # Variation 2: Plate name + number
    named_dir = base_dir / "name_and_number"
    named_labels: List[Tuple[int, str]] = []
    for tag_id in tag_ids:
        if tag_id in plate_names:
            display, slug = plate_names[tag_id]
        else:
            display, slug = f"Plate {tag_id:02d}", f"plate_{tag_id:02d}"
        text = f"#{tag_id:02d} {display}"
        named_labels.append((tag_id, text))
        write_png_180dpi(named_dir / "png_180dpi" / f"tag_{tag_id:02d}_{slug}.png", tag_id, text)
        write_svg(named_dir / "svg" / f"tag_{tag_id:02d}_{slug}.svg", tag_id, text)
    write_multipage_pdf(named_dir / "all_15_tags_12mm_name_and_number.pdf", named_labels)

    print(f"Generated {len(tag_ids)} 12 mm P-touch labels in: {base_dir}")
    print(f"  - {num_dir / 'all_15_tags_12mm_number_only.pdf'} ({len(tag_ids)} pages, 54x12 mm)")
    print(f"  - {named_dir / 'all_15_tags_12mm_name_and_number.pdf'} ({len(tag_ids)} pages, 54x12 mm)")
    print(f"  - 180 dpi PNGs ({PNG_W}x{PNG_H} px) & 1:1 SVGs in both variations")


if __name__ == "__main__":
    main()
