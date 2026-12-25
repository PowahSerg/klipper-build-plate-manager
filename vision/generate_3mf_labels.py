#!/usr/bin/env python3
"""
Generate OrcaSlicer / Bambu Studio Ready-to-Print Multi-Color 3MF Build Plate Tags
----------------------------------------------------------------------------------
Creates watertight, manifold multi-part .3mf files with pre-assigned filament colors:
  - Extruder 1: Matte White (#FFFFFF) — base strip / clip
  - Extruder 2: Matte Black (#1A1A1A) — binary block pattern

Outputs under vision/models/3mf/:
  - clips/plate_tag_01.3mf .. plate_tag_15.3mf
      54 x 8 mm front-lip U-channel clips (Tag IDs 1..15)
  - bottom_labels/plate_tag_bottom_01.3mf .. plate_tag_bottom_15.3mf
      54 x 8 x 1.6 mm ultra-slim flat adhesive labels for the underside of
      double-sided plates (or flat stick-on mounting on any plate)
  - all_15_clips_plate.3mf
      All 15 front-lip clips arranged neatly on a single build plate
  - all_15_bottom_labels_plate.3mf
      All 15 flat bottom labels arranged neatly on a single build plate

Attribution: Blame @shorty_au for making me build this.
"""

import os
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

# Dimensions (mm) — exact match to vision/plate_tag_clip.scad & vision/detect_plate.py
SLOT_W = 5.0
SLOT_H = 5.0
MARGIN_X = 2.0
MARGIN_Y = 1.5
BASE_H = 1.2
BLOCK_H = 0.4
CLIP_WALL = 1.0
PLATE_THICKNESS = 0.8
LIP_GAP = PLATE_THICKNESS + 0.15  # 0.95 mm

TOTAL_W = 10 * SLOT_W + 2 * MARGIN_X  # 54.0 mm
TOTAL_D = SLOT_H + 2 * MARGIN_Y       # 8.0 mm
CLIP_TOP_Z = CLIP_WALL + LIP_GAP + BASE_H  # 3.15 mm

Vertex = Tuple[float, float, float]
Tri = Tuple[int, int, int]
Mesh = Tuple[List[Vertex], List[Tri]]


def tag_slots(tag_id: int) -> List[int]:
    """Return 10-slot binary strip pattern for Tag ID 1..15 with even parity."""
    if not (1 <= tag_id <= 15):
        raise ValueError(f"tag_id must be 1..15, got {tag_id}")
    b3 = (tag_id >> 3) & 1
    b2 = (tag_id >> 2) & 1
    b1 = (tag_id >> 1) & 1
    b0 = tag_id & 1
    parity = (b3 + b2 + b1 + b0) % 2
    # [L-anchor, L-anchor, spacer, b3, b2, b1, b0, parity, spacer, R-anchor]
    return [1, 1, 0, b3, b2, b1, b0, parity, 0, 1]


def make_box(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> Mesh:
    """Create a watertight axis-aligned cuboid with strictly outward-facing normals."""
    verts: List[Vertex] = [
        (x0, y0, z0),  # 0
        (x1, y0, z0),  # 1
        (x1, y1, z0),  # 2
        (x0, y1, z0),  # 3
        (x0, y0, z1),  # 4
        (x1, y0, z1),  # 5
        (x1, y1, z1),  # 6
        (x0, y1, z1),  # 7
    ]
    tris: List[Tri] = [
        # Bottom (-Z)
        (0, 2, 1), (0, 3, 2),
        # Top (+Z)
        (4, 5, 6), (4, 6, 7),
        # Front (-Y)
        (0, 1, 5), (0, 5, 4),
        # Back (+Y)
        (3, 7, 6), (3, 6, 2),
        # Left (-X)
        (0, 4, 7), (0, 7, 3),
        # Right (+X)
        (1, 2, 6), (1, 6, 5),
    ]
    return verts, tris


def make_clip_body() -> Mesh:
    """Create a watertight C-channel clip body extruded along X in [0, TOTAL_W]."""
    y_in = CLIP_WALL
    z_lo = CLIP_WALL
    z_hi = CLIP_WALL + LIP_GAP
    H = CLIP_TOP_Z
    D = TOTAL_D
    W = TOTAL_W

    # 8 CCW vertices in (Y, Z)
    profile = [
        (0.0, 0.0),   # 0
        (D, 0.0),     # 1
        (D, z_lo),    # 2
        (y_in, z_lo), # 3
        (y_in, z_hi), # 4
        (D, z_hi),    # 5
        (D, H),       # 6
        (0.0, H),     # 7
    ]
    # 0..7 at x=0, 8..15 at x=W
    verts: List[Vertex] = [(0.0, y, z) for (y, z) in profile] + [
        (W, y, z) for (y, z) in profile
    ]

    # Exact non-overlapping CCW triangulation of the 8-gon in (Y, Z)
    cap_tris = [
        (0, 1, 2),
        (0, 2, 3),
        (0, 3, 4),
        (0, 4, 7),
        (7, 4, 5),
        (7, 5, 6),
    ]

    tris: List[Tri] = []
    # Right cap (+X normal): CCW in (Y, Z)
    for a, b, c in cap_tris:
        tris.append((a + 8, b + 8, c + 8))
    # Left cap (-X normal): CW in (Y, Z)
    for a, b, c in cap_tris:
        tris.append((a, c, b))
    # Side walls around perimeter
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        # Quad (i, j, j+8, i+8) -> outward normal
        tris.append((i, j, j + 8))
        tris.append((i, j + 8, i + 8))

    return verts, tris


def merge_meshes(meshes: List[Mesh]) -> Mesh:
    """Merge multiple disjoint meshes into one vertex/triangle list."""
    all_verts: List[Vertex] = []
    all_tris: List[Tri] = []
    for verts, tris in meshes:
        offset = len(all_verts)
        all_verts.extend(verts)
        all_tris.extend((a + offset, b + offset, c + offset) for (a, b, c) in tris)
    return all_verts, all_tris


def make_pattern_mesh(tag_id: int, z_base: float) -> Mesh:
    """Create combined mesh of all matte-black pattern blocks for tag_id."""
    slots = tag_slots(tag_id)
    boxes: List[Mesh] = []
    i = 0
    # Merge adjacent black slots (e.g. left anchor slots 0+1 or adjacent 1-bits)
    # into single clean cuboids so there are zero coincident internal walls!
    while i < len(slots):
        if slots[i] == 1:
            start = i
            while i < len(slots) and slots[i] == 1:
                i += 1
            x0 = MARGIN_X + start * SLOT_W
            x1 = MARGIN_X + i * SLOT_W
            y0 = MARGIN_Y
            y1 = MARGIN_Y + SLOT_H
            boxes.append(make_box(x0, y0, z_base, x1, y1, z_base + BLOCK_H))
        else:
            i += 1
    return merge_meshes(boxes)


def verify_manifold(mesh: Mesh, label: str) -> None:
    """Verify every directed edge has an exact opposite partner and signed volume > 0."""
    verts, tris = mesh
    edge_counts: Dict[Tuple[int, int], int] = {}
    signed_vol = 0.0
    for a, b, c in tris:
        for u, v in ((a, b), (b, c), (c, a)):
            edge_counts[(u, v)] = edge_counts.get((u, v), 0) + 1
        x0, y0, z0 = verts[a]
        x1, y1, z1 = verts[b]
        x2, y2, z2 = verts[c]
        signed_vol += (
            x0 * (y1 * z2 - y2 * z1)
            - y0 * (x1 * z2 - x2 * z1)
            + z0 * (x1 * y2 - x2 * y1)
        ) / 6.0

    for (u, v), cnt in edge_counts.items():
        if cnt != 1 or edge_counts.get((v, u), 0) != 1:
            raise AssertionError(f"Non-manifold edge ({u}, {v}) in {label}")
    if signed_vol <= 0:
        raise AssertionError(f"Inverted normals (signed_vol={signed_vol}) in {label}")


def mesh_to_xml(obj_id: int, name: str, mesh: Mesh, pindex: int) -> str:
    verts, tris = mesh
    v_lines = [f'          <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for (x, y, z) in verts]
    t_lines = [f'          <triangle v1="{a}" v2="{b}" v3="{c}"/>' for (a, b, c) in tris]
    return (
        f'    <object id="{obj_id}" name="{name}" type="model" pid="1" pindex="{pindex}">\n'
        f'      <mesh>\n'
        f'        <vertices>\n'
        + "\n".join(v_lines)
        + "\n        </vertices>\n"
        f'        <triangles>\n'
        + "\n".join(t_lines)
        + "\n        </triangles>\n"
        f'      </mesh>\n'
        f'    </object>'
    )


def write_3mf(
    out_path: Path,
    assemblies: List[Tuple[str, Mesh, Mesh, Tuple[float, float, float]]],
) -> None:
    """
    Write an OrcaSlicer / Bambu Studio multi-color .3mf archive.

    `assemblies` is a list of (name, white_mesh, black_mesh, (tx, ty, tz)).
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)

    objects_xml: List[str] = []
    build_items_xml: List[str] = []
    settings_xml: List[str] = []

    next_id = 2  # id="1" is reserved for <basematerials id="1">

    for name, white_mesh, black_mesh, (tx, ty, tz) in assemblies:
        verify_manifold(white_mesh, f"{name}/White_Base")
        verify_manifold(black_mesh, f"{name}/Black_Pattern")

        white_id = next_id
        black_id = next_id + 1
        assy_id = next_id + 2
        next_id += 3

        objects_xml.append(mesh_to_xml(white_id, f"{name}_White_Base", white_mesh, pindex=0))
        objects_xml.append(mesh_to_xml(black_id, f"{name}_Black_Pattern", black_mesh, pindex=1))
        objects_xml.append(
            f'    <object id="{assy_id}" name="{name}" type="model">\n'
            f'      <components>\n'
            f'        <component objectid="{white_id}"/>\n'
            f'        <component objectid="{black_id}"/>\n'
            f'      </components>\n'
            f'    </object>'
        )

        transform = f"1 0 0 0 1 0 0 0 1 {tx:.4f} {ty:.4f} {tz:.4f}"
        build_items_xml.append(f'    <item objectid="{assy_id}" transform="{transform}"/>')

        settings_xml.append(
            f'  <object id="{assy_id}">\n'
            f'    <metadata key="name" value="{name}"/>\n'
            f'    <metadata key="extruder" value="1"/>\n'
            f'    <part id="{white_id}" subtype="normal_part">\n'
            f'      <metadata key="name" value="White_Base"/>\n'
            f'      <metadata key="extruder" value="1"/>\n'
            f'    </part>\n'
            f'    <part id="{black_id}" subtype="normal_part">\n'
            f'      <metadata key="name" value="Black_Pattern"/>\n'
            f'      <metadata key="extruder" value="2"/>\n'
            f'    </part>\n'
            f'  </object>'
        )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        '  <Default Extension="config" ContentType="text/xml"/>\n'
        '</Types>\n'
    )

    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>\n'
    )

    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
        '  <metadata name="Title">Klipper Build Plate Binary Strip Tags</metadata>\n'
        '  <metadata name="Designer">PowahSerg (blame @shorty_au)</metadata>\n'
        '  <metadata name="Application">Klipper Build Plate Manager</metadata>\n'
        '  <resources>\n'
        '    <basematerials id="1">\n'
        '      <base name="Matte White ASA" displaycolor="#FFFFFFFF"/>\n'
        '      <base name="Matte Black ASA" displaycolor="#1A1A1AFF"/>\n'
        '    </basematerials>\n'
        + "\n".join(objects_xml)
        + "\n  </resources>\n"
        '  <build>\n'
        + "\n".join(build_items_xml)
        + "\n  </build>\n"
        '</model>\n'
    )

    model_settings = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<config>\n'
        + "\n".join(settings_xml)
        + "\n</config>\n"
    )

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
        zf.writestr("Metadata/model_settings.config", model_settings)


def main() -> None:
    root = Path(__file__).resolve().parent / "models" / "3mf"
    clips_dir = root / "clips"
    bottom_dir = root / "bottom_labels"

    clip_white = make_clip_body()
    flat_white = make_box(0.0, 0.0, 0.0, TOTAL_W, TOTAL_D, BASE_H)

    all_clips = []
    all_bottoms = []

    # 3 columns x 5 rows layout for full 15-tag batch plates
    col_pitch = TOTAL_W + 8.0  # 62 mm
    row_pitch = TOTAL_D + 8.0  # 16 mm

    for tag_id in range(1, 16):
        clip_black = make_pattern_mesh(tag_id, CLIP_TOP_Z)
        flat_black = make_pattern_mesh(tag_id, BASE_H)

        # Individual files
        write_3mf(
            clips_dir / f"plate_tag_{tag_id:02d}.3mf",
            [(f"Plate_Tag_{tag_id:02d}_Clip", clip_white, clip_black, (0.0, 0.0, 0.0))],
        )
        write_3mf(
            bottom_dir / f"plate_tag_bottom_{tag_id:02d}.3mf",
            [(f"Plate_Tag_{tag_id:02d}_Bottom", flat_white, flat_black, (0.0, 0.0, 0.0))],
        )

        # Batch plate positions
        idx = tag_id - 1
        col = idx % 3
        row = idx // 3
        pos = (col * col_pitch, row * row_pitch, 0.0)
        all_clips.append((f"Plate_Tag_{tag_id:02d}_Clip", clip_white, clip_black, pos))
        all_bottoms.append((f"Plate_Tag_{tag_id:02d}_Bottom", flat_white, flat_black, pos))

    write_3mf(root / "all_15_clips_plate.3mf", all_clips)
    write_3mf(root / "all_15_bottom_labels_plate.3mf", all_bottoms)

    print(f"Generated 32 manifold multi-color .3mf files under {root}")


if __name__ == "__main__":
    main()
