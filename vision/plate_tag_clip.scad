// ============================================================================
//  Ultra-Slim Binary Block Strip Clip for Klipper Build Plate Manager
//  Experimental Automatic Plate Recognition (blame @shorty_au!)
// ============================================================================
//  Footprint: 54 mm (X) x 8.0 mm (Y) — minimal Y-axis intrusion along the
//  front handle lip of a spring-steel build plate.
//
//  Encoding (10 slots x 5.0 mm wide x 5.0 mm tall inside 2 mm white margin):
//    Slot 0-1 : Left Anchor  (2 units solid BLACK)
//    Slot 2   : Left Spacer  (1 unit solid WHITE)
//    Slot 3-6 : 4-bit Tag ID (MSB..LSB, valid IDs: 1..15)
//    Slot 7   : Even-Parity  (total black bits across slots 3..7 is even)
//    Slot 8   : Right Spacer (1 unit solid WHITE)
//    Slot 9   : Right Anchor (1 unit solid BLACK)
//
//  Printing Tips:
//    - Print in MATTE WHITE + MATTE BLACK ASA or ABS (110C+ bed safe, low glare).
//    - Single-extruder swap: set part="all" and swap filament at the top 0.4 mm.
//    - Multi-color / MMU: export part="white" and part="black" separately.
// ============================================================================

/* [Tag IDs] */
// Top face tag ID (1..15). Give each build plate face a unique number.
tag_id = 1; // [1:15]
// Optional bottom face tag ID for double-sided plates (0 = single-sided flat back)
bottom_tag_id = 0; // [0:15]

/* [Export Mode] */
// "all" = single STL (filament swap at top layer), "white" = base only, "black" = blocks only
part = "all"; // ["all", "white", "black"]

/* [Mount Style] */
// "stick" = flat 1.6 mm adhesive strip (3M 468MP / RTV), "clip" = U-channel clip for front lip
mount_style = "clip"; // ["clip", "stick"]
// Spring-steel plate thickness (only used when mount_style == "clip")
plate_thickness = 0.8; // [0.4:0.1:2.0]

/* [Dimensions (mm) — keep defaults to match vision/detect_plate.py] */
slot_w = 5.0;
slot_h = 5.0;
margin_x = 2.0;
margin_y = 1.5;
base_h = 1.2;
block_h = 0.4;
clip_wall = 1.0;

total_w = 10 * slot_w + 2 * margin_x;   // 54.0 mm
total_d = slot_h + 2 * margin_y;        // 8.0 mm

function bit_at(val, pos) = floor(val / pow(2, pos)) % 2;

function tag_slots(id) =
    let(
        b3 = bit_at(id, 3),
        b2 = bit_at(id, 2),
        b1 = bit_at(id, 1),
        b0 = bit_at(id, 0),
        parity = (b3 + b2 + b1 + b0) % 2
    )
    // [L-anchor, L-anchor, spacer, b3, b2, b1, b0, parity, spacer, R-anchor]
    [1, 1, 0, b3, b2, b1, b0, parity, 0, 1];

module pattern_blocks(id, z_offset) {
    slots = tag_slots(id);
    for (i = [0:9]) {
        if (slots[i] == 1) {
            translate([margin_x + i * slot_w, margin_y, z_offset])
                cube([slot_w, slot_h, block_h]);
        }
    }
}

module white_body() {
    if (mount_style == "stick") {
        cube([total_w, total_d, base_h]);
    } else {
        // U-channel clip that slides over the front lip of the steel plate
        lip_gap = plate_thickness + 0.15;
        total_clip_h = base_h + lip_gap + clip_wall;
        difference() {
            cube([total_w, total_d, total_clip_h]);
            // Rear slot opening toward the build plate (+Y side)
            translate([-0.5, clip_wall, clip_wall])
                cube([total_w + 1.0, total_d, lip_gap]);
        }
    }
}

clip_top_z = (mount_style == "stick") ? base_h : (base_h + plate_thickness + 0.15 + clip_wall);

if (part == "all" || part == "white") {
    color("White") white_body();
}

if (part == "all" || part == "black") {
    color("Black") {
        pattern_blocks(tag_id, clip_top_z);
        if (mount_style == "clip" && bottom_tag_id > 0) {
            // Mirrored on underside so flipping the plate presents bottom_tag_id right-side up
            translate([0, total_d, -block_h])
                mirror([0, 1, 0])
                    pattern_blocks(bottom_tag_id, 0);
        }
    }
}
