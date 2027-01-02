#!/usr/bin/env python3
"""
Generate Native Brother P-touch Editor 6 (.lbx) Build Plate Manager Labels
--------------------------------------------------------------------------
Creates native Brother .lbx files configured for Brother PT-P710BT on
12 mm TZe tape (54.0 x 12.0 mm, exact 1:1 mm scale) in two variations:

  1. all_15_tags_12mm_name_and_number.lbx  (15 sheets: #01 Textured PEI .. #15 Plate 15)
  2. all_15_tags_12mm_number_only.lbx      (15 sheets: #01 .. #15)
  3. name_and_number/ & number_only/       (single-sheet .lbx per tag)

Each sheet embeds a crisp 1:1 uncompressed monochrome BMP of the 50.0 x 5.0 mm
binary strip (zero anti-aliasing, 360 dpi) via <image:image> plus editable
native P-touch text placed safely below detect_plate.py's scan bands.
"""

import argparse
import ast
import configparser
from datetime import datetime, timezone
from pathlib import Path
import re
import struct
from typing import Dict, List, Optional, Tuple
import xml.sax.saxutils as sax
import zipfile

MM_TO_PT = 72.0 / 25.4

SLOT_W_MM = 5.0
SLOT_H_MM = 5.0
MARGIN_X_MM = 2.0
STRIP_W_MM = 10 * SLOT_W_MM + 2 * MARGIN_X_MM  # 54.0 mm
TAPE_H_MM = 12.0                                # 12.0 mm
BLOCKS_Y0_MM = 1.8                              # 1.8 .. 6.8 mm
TEXT_Y0_MM = 8.4                                # 8.4 .. 10.85 mm
TEXT_H_MM = 2.45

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
    plates = ast.literal_eval(cp.get(section, "variable_plates"))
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


def tag_slots(tag_id: int) -> List[int]:
    """Return 10-slot binary strip pattern for Tag ID 1..15 with even parity."""
    b3 = (tag_id >> 3) & 1
    b2 = (tag_id >> 2) & 1
    b1 = (tag_id >> 1) & 1
    b0 = tag_id & 1
    parity = (b3 + b2 + b1 + b0) % 2
    return [1, 1, 0, b3, b2, b1, b0, parity, 0, 1]


def mm(val: float) -> str:
    return f"{val * MM_TO_PT:.2f}pt"


def make_strip_bmp(tag_id: int, slot_px: int = 40) -> bytes:
    """Create an uncompressed 24-bit BMP of the 10-slot (50 x 5 mm) binary strip."""
    slots = tag_slots(tag_id)
    w = 10 * slot_px   # 400 px for 50 mm
    h = slot_px        # 40 px for 5 mm
    row_bytes = w * 3
    pad = (4 - (row_bytes % 4)) % 4

    # Build one scanline (all rows identical)
    line = bytearray()
    for bit in slots:
        rgb = b"\x00\x00\x00" if bit == 1 else b"\xff\xff\xff"
        line.extend(rgb * slot_px)
    line.extend(b"\x00" * pad)

    pixel_data = bytes(line) * h
    file_size = 14 + 40 + len(pixel_data)
    ppm = int(round((slot_px / 5.0) * 1000.0))  # 8000 px/m (~203 dpi)

    bmp_header = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, 54)
    dib_header = struct.pack(
        "<IiiHHIIiiII",
        40,              # DIB header size
        w,               # width
        h,               # height (bottom-up)
        1,               # planes
        24,              # bits per pixel
        0,               # BI_RGB (uncompressed)
        len(pixel_data), # image size
        ppm,             # x px/m
        ppm,             # y px/m
        0,               # colors used
        0,               # important colors
    )
    return bmp_header + dib_header + pixel_data


def build_sheet_xml(sheet_name: str, tag_id: int, label_text: str, img_filename: str) -> str:
    """Build a single <style:sheet> for 12 mm TZe tape (54.0 x 12.0 mm)."""
    paper_w = mm(TAPE_H_MM)         # 34.02pt (12 mm tape width)
    paper_h = mm(STRIP_W_MM)        # 153.07pt (54 mm tape length)
    m_tb = "3pt"                    # ~1.06 mm unprintable top/bottom margin on 12 mm tape
    m_lr = mm(MARGIN_X_MM)          # 5.67pt (2.0 mm left/right quiet zone)
    bg_w = mm(STRIP_W_MM - 2 * MARGIN_X_MM)
    bg_h = f"{TAPE_H_MM * MM_TO_PT - 6.0:.2f}pt"

    # Embedded 50.0 x 5.0 mm binary strip BMP
    bx = mm(MARGIN_X_MM)
    by = mm(BLOCKS_Y0_MM)
    bw = mm(10 * SLOT_W_MM)
    bh = mm(SLOT_H_MM)
    img_obj = (
        f'<image:image>'
        f'<pt:objectStyle x="{bx}" y="{by}" width="{bw}" height="{bh}" '
        f'backColor="#FFFFFF" backPrintColorNumber="0" ropMode="COPYPEN" angle="0" anchor="TOPLEFT" flip="NONE">'
        f'<pt:pen style="NULL" widthX="0.5pt" widthY="0.5pt" color="#000000" printColorNumber="1"/>'
        f'<pt:brush style="NULL" color="#000000" printColorNumber="1" id="0"/>'
        f'<pt:expanded objectName="TagStrip_{tag_id:02d}" ID="0" lock="0" templateMergeTarget="LABELLIST" '
        f'templateMergeType="NONE" templateMergeID="0" linkStatus="NONE" linkID="0"/>'
        f'</pt:objectStyle>'
        f'<image:imageStyle originalName="{img_filename}" alignInText="NONE" firstMerge="false" '
        f'fileName="{img_filename}">'
        f'<image:transparent flag="false" color="#FFFFFF"/>'
        f'<image:trimming flag="false" shape="0" trimOrgX="0pt" trimOrgY="0pt" trimOrgWidth="{bw}" trimOrgHeight="{bh}"/>'
        f'<image:orgPos x="{bx}" y="{by}" width="{bw}" height="{bh}"/>'
        f'<image:effect effect="NONE" brightness="50" contrast="50" photoIndex="0"/>'
        f'<image:mono operationKind="BINARY" reverse="0" ditherKind="MESH" threshold="128" gamma="100" '
        f'ditherEdge="0" rgbconvProportionRed="30" rgbconvProportionGreen="59" rgbconvProportionBlue="11" '
        f'rgbconvProportionReversed="0"/>'
        f'</image:imageStyle>'
        f'</image:image>'
    )

    # Human-readable editable text centered below the binary blocks
    tx = mm(MARGIN_X_MM)
    ty = mm(TEXT_Y0_MM)
    tw = mm(10 * SLOT_W_MM)
    th = mm(TEXT_H_MM)
    esc_text = sax.escape(label_text)
    font_sz = "6pt"
    txt_obj = (
        f'<text:text>'
        f'<pt:objectStyle x="{tx}" y="{ty}" width="{tw}" height="{th}" '
        f'backColor="#FFFFFF" backPrintColorNumber="0" ropMode="COPYPEN" angle="0" anchor="TOPLEFT" flip="NONE">'
        f'<pt:pen style="NULL" widthX="0.5pt" widthY="0.5pt" color="#000000" printColorNumber="1"/>'
        f'<pt:brush style="NULL" color="#000000" printColorNumber="1" id="0"/>'
        f'<pt:expanded objectName="PlateLabel" ID="0" lock="0" templateMergeTarget="LABELLIST" '
        f'templateMergeType="NONE" templateMergeID="0" linkStatus="NONE" linkID="0"/>'
        f'</pt:objectStyle>'
        f'<text:ptFontInfo>'
        f'<text:logFont name="Helsinki" width="0" italic="false" weight="700" charSet="0" pitchAndFamily="34"/>'
        f'<text:fontExt effect="NOEFFECT" underline="0" strikeout="0" size="{font_sz}" orgSize="{font_sz}" '
        f'textColor="#000000" textPrintColorNumber="1"/>'
        f'</text:ptFontInfo>'
        f'<text:textControl control="FIXEDFRAME" clipFrame="false" aspectNormal="true" shrink="true" '
        f'autoLF="false" avoidImage="false"/>'
        f'<text:textAlign horizontalAlignment="CENTER" verticalAlignment="CENTER" inLineAlignment="BASELINE"/>'
        f'<text:textStyle vertical="false" nullBlock="false" charSpace="0" lineSpace="0" orgPoint="{font_sz}" '
        f'combinedChars="false"/>'
        f'<pt:data>{esc_text}</pt:data>'
        f'<text:stringItem charLen="{len(label_text)}">'
        f'<text:ptFontInfo>'
        f'<text:logFont name="Helsinki" width="0" italic="false" weight="700" charSet="0" pitchAndFamily="34"/>'
        f'<text:fontExt effect="NOEFFECT" underline="0" strikeout="0" size="{font_sz}" orgSize="{font_sz}" '
        f'textColor="#000000" textPrintColorNumber="1"/>'
        f'</text:ptFontInfo>'
        f'</text:stringItem>'
        f'</text:text>'
    )

    esc_sheet = sax.escape(sheet_name)
    return (
        f'<style:sheet name="{esc_sheet}">'
        f'<style:paper media="0" width="{paper_w}" height="{paper_h}" '
        f'marginLeft="{m_tb}" marginTop="{m_lr}" marginRight="{m_tb}" marginBottom="{m_lr}" '
        f'orientation="landscape" autoLength="false" monochromeDisplay="true" printColorDisplay="false" '
        f'printColorsID="0" paperColor="#FFFFFF" paperInk="#000000" split="1" format="259" '
        f'backgroundTheme="0" printerID="26384" printerName="Brother PT-P710BT"/>'
        f'<style:cutLine regularCut="0pt" freeCut=""/>'
        f'<style:backGround x="{m_lr}" y="{m_tb}" width="{bg_w}" height="{bg_h}" '
        f'brushStyle="NULL" brushId="0" userPattern="NONE" userPatternId="0" '
        f'color="#000000" printColorNumber="1" backColor="#FFFFFF" backPrintColorNumber="0"/>'
        f'<pt:objects>{img_obj}{txt_obj}</pt:objects>'
        f'</style:sheet>'
    )


def write_lbx(path: Path, sheets: List[Tuple[str, int, str]], title: str):
    """Write a complete Brother P-touch Editor .lbx archive with embedded BMP strips."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    first_sheet = sax.escape(sheets[0][0])

    sheet_xml_parts: List[str] = []
    bmp_entries: Dict[str, bytes] = {}
    for name, tid, txt in sheets:
        img_name = f"Object{tid:02d}.bmp"
        if img_name not in bmp_entries:
            bmp_entries[img_name] = make_strip_bmp(tid)
        sheet_xml_parts.append(build_sheet_xml(name, tid, txt, img_name))

    label_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<pt:document '
        'xmlns:pt="http://schemas.brother.info/ptouch/2007/lbx/main" '
        'xmlns:style="http://schemas.brother.info/ptouch/2007/lbx/style" '
        'xmlns:text="http://schemas.brother.info/ptouch/2007/lbx/text" '
        'xmlns:draw="http://schemas.brother.info/ptouch/2007/lbx/draw" '
        'xmlns:image="http://schemas.brother.info/ptouch/2007/lbx/image" '
        'xmlns:barcode="http://schemas.brother.info/ptouch/2007/lbx/barcode" '
        'xmlns:database="http://schemas.brother.info/ptouch/2007/lbx/database" '
        'xmlns:table="http://schemas.brother.info/ptouch/2007/lbx/table" '
        'xmlns:cable="http://schemas.brother.info/ptouch/2007/lbx/cable" '
        'version="1.9" generator="P-touch Editor">'
        f'<pt:body currentSheet="{first_sheet}" direction="LTR">{"".join(sheet_xml_parts)}</pt:body>'
        '</pt:document>'
    )

    prop_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<meta:properties '
        'xmlns:meta="http://schemas.brother.info/ptouch/2007/lbx/meta" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/">'
        '<meta:appName>P-touch Editor</meta:appName>'
        f'<dc:title>{sax.escape(title)}</dc:title>'
        '<dc:subject>Build Plate Manager Labels (12 mm TZe)</dc:subject>'
        '<dc:creator>Brother</dc:creator>'
        '<meta:keyword>Voron,Klipper,BuildPlate</meta:keyword>'
        '<dc:description>1:1 exact 54x12mm binary strip labels for Klipper Build Plate Manager</dc:description>'
        '<meta:template></meta:template>'
        f'<dcterms:created>{now_iso}</dcterms:created>'
        f'<dcterms:modified>{now_iso}</dcterms:modified>'
        '<meta:lastPrinted></meta:lastPrinted>'
        '<meta:modifiedBy>Brother</meta:modifiedBy>'
        '<meta:revision>1</meta:revision>'
        '<meta:editTime>0</meta:editTime>'
        f'<meta:numPages>{len(sheets)}</meta:numPages>'
        '<meta:numWords>0</meta:numWords>'
        '<meta:numChars>0</meta:numChars>'
        '<meta:security>0</meta:security>'
        '</meta:properties>'
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("label.xml", label_xml.encode("utf-8"))
        zf.writestr("prop.xml", prop_xml.encode("utf-8"))
        for fname, bmp_bytes in bmp_entries.items():
            zf.writestr(fname, bmp_bytes)


def resolve_plate_names(config_path: Optional[Path], inline_spec: Optional[str]) -> Dict[int, Tuple[str, str]]:
    names = dict(DEFAULT_PLATE_NAMES)
    if config_path is not None:
        names = load_plates_from_config(config_path)
    if inline_spec:
        names.update(parse_inline_plates(inline_spec))
    return names


def main():
    parser = argparse.ArgumentParser(
        description="Generate native Brother P-touch Editor 6 (.lbx) Build Plate Manager labels for 12 mm TZe tape."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path.home() / "build_plate_labels_12mm" / "lbx",
        help="Where to write generated .lbx files (default: ~/build_plate_labels_12mm/lbx so the repo stays clean for Moonraker updates).",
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

    out_dir = args.output_dir.expanduser().resolve()
    plate_names = resolve_plate_names(args.config.expanduser() if args.config else None, args.plates)
    tag_ids = parse_tags(args.tags)

    # Variation 1: Number only (#01 .. #15)
    num_sheets: List[Tuple[str, int, str]] = []
    for tag_id in tag_ids:
        sheet_name = f"Tag {tag_id:02d}"
        text = f"#{tag_id:02d}"
        num_sheets.append((sheet_name, tag_id, text))
        write_lbx(out_dir / "number_only" / f"tag_{tag_id:02d}.lbx", [(sheet_name, tag_id, text)], f"Tag #{tag_id:02d}")
    write_lbx(out_dir / "all_15_tags_12mm_number_only.lbx", num_sheets, "Build Plate Tags #01-#15 (Number Only)")

    # Variation 2: Plate name + number
    named_sheets: List[Tuple[str, int, str]] = []
    for tag_id in tag_ids:
        if tag_id in plate_names:
            display, slug = plate_names[tag_id]
        else:
            display, slug = f"Plate {tag_id:02d}", f"plate_{tag_id:02d}"
        sheet_name = f"{tag_id:02d} {display}"
        text = f"#{tag_id:02d} {display}"
        named_sheets.append((sheet_name, tag_id, text))
        write_lbx(
            out_dir / "name_and_number" / f"tag_{tag_id:02d}_{slug}.lbx",
            [(sheet_name, tag_id, text)],
            text,
        )
    write_lbx(
        out_dir / "all_15_tags_12mm_name_and_number.lbx",
        named_sheets,
        "Build Plate Tags #01-#15 (Name + Number)",
    )

    print(f"Generated {len(tag_ids)} native P-touch Editor .lbx files in: {out_dir}")


if __name__ == "__main__":
    main()
