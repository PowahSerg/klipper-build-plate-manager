#!/usr/bin/env python3
"""
Experimental Automatic Build Plate Recognition (Binary Block Strip Detector)
----------------------------------------------------------------------------
Captures snapshots from a Klipper/Crowsnest webcam, locates the ultra-slim
54x8 mm 2-color binary block strip along the front edge of the build plate,
decodes Tag ID (1..15) with even-parity verification, and notifies Klipper
via Moonraker (`_PLATE_TAG_DETECTED TAG_ID=<id>` or `_PLATE_TAG_NOT_FOUND`).

If a brand-new tag ID is detected, Klipper automatically opens the standard
plate picker with "New plate label detected (Tag #N) — which plate is this?"
and remembers the binding in saved_variables.cfg with no restart required.

Attribution: Blame @shorty_au for making me build this.

Dependencies on Raspberry Pi / Klipper host:
    sudo apt install python3-opencv python3-numpy
    (or: pip install opencv-python-headless numpy)
"""

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Optional, Tuple

import cv2
import numpy as np


def fetch_frame(camera_url: str, timeout: float = 5.0) -> Optional[np.ndarray]:
    """Fetch a single JPEG frame from a Crowsnest / mjpg-streamer snapshot URL."""
    try:
        req = urllib.request.Request(camera_url, headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        arr = np.frombuffer(data, dtype=np.uint8)
        return cv2.imdecode(arr, cv2.IMREAD_COLOR)
    except Exception as exc:
        print(f"[detect_plate] Failed to fetch frame from {camera_url}: {exc}", file=sys.stderr)
        return None


def order_quad_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 corner points as [top-left, top-right, bottom-right, bottom-left]."""
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def decode_warped_strip(warped_gray: np.ndarray) -> Optional[int]:
    """
    Decode the 10-slot binary block strip from a perspective-rectified grayscale image.

    Expected layout (matches vision/plate_tag_clip.scad):
      Total width = 54 mm (2 mm left margin + 10 x 5 mm slots + 2 mm right margin)
      Total height = 8 mm (1.5 mm top margin + 5 mm slot height + 1.5 mm bottom margin)
      Slots: [1, 1, 0, b3, b2, b1, b0, parity, 0, 1]
    """
    h, w = warped_gray.shape[:2]
    if w < 100 or h < 12:
        return None

    # Sample the middle 40% vertically (inside the 5 mm pattern band)
    y0 = int(h * 0.30)
    y1 = int(h * 0.70)
    if y1 <= y0:
        return None

    # Map mm coordinates to pixels (margin_x = 2/54, slot_w = 5/54)
    slot_means = []
    for i in range(10):
        # Sample center 50% of each 5 mm slot horizontally to avoid edge blur
        x_start_mm = 2.0 + i * 5.0 + 1.25
        x_end_mm = 2.0 + i * 5.0 + 3.75
        x0 = max(0, int(w * (x_start_mm / 54.0)))
        x1 = min(w, int(w * (x_end_mm / 54.0)))
        if x1 <= x0:
            return None
        slot_means.append(float(np.mean(warped_gray[y0:y1, x0:x1])))

    def try_orientation(means: list) -> Optional[int]:
        # Anchors: slots 0, 1, 9 must be dark (black); spacers: slots 2, 8 must be bright (white)
        black_ref = (means[0] + means[1] + means[9]) / 3.0
        white_ref = (means[2] + means[8]) / 2.0

        # Require clear contrast between black anchors and white spacers
        if (white_ref - black_ref) < 35.0:
            return None

        # Verify individual anchors/spacers sit on the right side of the midpoint
        thresh = (black_ref + white_ref) / 2.0
        if not (means[0] < thresh and means[1] < thresh and means[9] < thresh):
            return None
        if not (means[2] > thresh and means[8] > thresh):
            return None

        # Decode 4 data bits + 1 even-parity bit (dark = 1, bright = 0)
        bits = [1 if means[idx] < thresh else 0 for idx in range(3, 8)]
        data_bits = bits[:4]
        parity_bit = bits[4]

        # Even-parity check
        if (sum(data_bits) % 2) != parity_bit:
            return None

        tag_id = (data_bits[0] << 3) | (data_bits[1] << 2) | (data_bits[2] << 1) | data_bits[3]
        if tag_id < 1 or tag_id > 15:
            return None
        return tag_id

    # Try normal orientation first, then 180-degree flipped orientation
    result = try_orientation(slot_means)
    if result is not None:
        return result
    return try_orientation(list(reversed(slot_means)))


def detect_tag_in_frame(
    frame: np.ndarray,
    roi: Optional[Tuple[int, int, int, int]] = None,
    debug_out: Optional[str] = None,
) -> Optional[int]:
    """Locate the white rectangular binary strip in `frame` and return Tag ID (1..15) or None."""
    if roi is not None:
        rx, ry, rw, rh = roi
        work = frame[ry : ry + rh, rx : rx + rw]
    else:
        work = frame

    if work is None or work.size == 0:
        return None

    gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    # Try both Otsu and adaptive thresholding to handle uneven chamber LED lighting
    _, thresh_otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    thresh_adapt = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, -8
    )

    debug_img = work.copy() if debug_out else None

    for mask in (thresh_otsu, thresh_adapt):
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        # Sort largest contours first
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:25]

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 400:
                continue

            rect = cv2.minAreaRect(cnt)
            (cx, cy), (rw, rh), _angle = rect
            if rw < 1 or rh < 1:
                continue

            long_side = max(rw, rh)
            short_side = min(rw, rh)
            aspect = long_side / short_side

            # True strip is 54/8 = 6.75; allow generous perspective distortion (3.2 .. 12.0)
            if not (3.2 <= aspect <= 12.0):
                continue

            box = cv2.boxPoints(rect)
            ordered = order_quad_points(box)

            # Ensure the long axis is horizontal in the warped image (270 x 40 px)
            width_top = np.linalg.norm(ordered[1] - ordered[0])
            height_left = np.linalg.norm(ordered[3] - ordered[0])
            if height_left > width_top:
                ordered = np.roll(ordered, -1, axis=0)

            dst = np.array([[0, 0], [269, 0], [269, 39], [0, 39]], dtype="float32")
            matrix = cv2.getPerspectiveTransform(ordered, dst)
            warped = cv2.warpPerspective(gray, matrix, (270, 40))

            tag_id = decode_warped_strip(warped)
            if tag_id is not None:
                if debug_img is not None:
                    cv2.drawContours(debug_img, [box.astype(int)], 0, (0, 255, 0), 2)
                    cv2.putText(
                        debug_img,
                        f"Tag #{tag_id}",
                        (int(cx) - 30, max(20, int(cy) - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 0),
                        2,
                    )
                    cv2.imwrite(debug_out, debug_img)
                return tag_id

    if debug_img is not None and debug_out:
        cv2.imwrite(debug_out, debug_img)
    return None


def send_gcode(moonraker_url: str, script: str, timeout: float = 5.0, async_delay: float = 0.15) -> bool:
    """
    Send a G-code command to Klipper via Moonraker.

    When invoked from Klipper's RUN_SHELL_COMMAND, Klipper blocks its G-code queue
    until this process exits, while Moonraker's /printer/gcode/script blocks until
    Klipper executes the script. Spawning a detached child with closed stdio lets
    detect_plate.py exit immediately so Klipper can run the callback with zero stall.
    """
    url = f"{moonraker_url.rstrip('/')}/printer/gcode/script"
    if async_delay > 0:
        helper = (
            "import json, sys, time, urllib.request; "
            "time.sleep(float(sys.argv[3])); "
            "data = json.dumps({'script': sys.argv[2]}).encode('utf-8'); "
            "req = urllib.request.Request(sys.argv[1], data=data, "
            "headers={'Content-Type': 'application/json'}, method='POST'); "
            "urllib.request.urlopen(req, timeout=float(sys.argv[4])).read()"
        )
        try:
            subprocess.Popen(
                [sys.executable, "-c", helper, url, script, str(async_delay), str(timeout)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
            return True
        except Exception as exc:
            print(f"[detect_plate] Async Moonraker dispatch failed ({script}): {exc}", file=sys.stderr)
            return False

    payload = json.dumps({"script": script}).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except urllib.error.URLError as exc:
        print(f"[detect_plate] Moonraker request failed ({script}): {exc}", file=sys.stderr)
        return False


def parse_roi(roi_str: Optional[str]) -> Optional[Tuple[int, int, int, int]]:
    if not roi_str:
        return None
    parts = [int(p.strip()) for p in roi_str.split(",")]
    if len(parts) != 4:
        raise ValueError("ROI must be formatted as x,y,w,h (e.g. 200,500,600,200)")
    return parts[0], parts[1], parts[2], parts[3]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Detect 3D-printed binary block strip build plate tag via webcam."
    )
    parser.add_argument(
        "--camera-url",
        default="http://127.0.0.1/webcam/?action=snapshot",
        help="Crowsnest / mjpg-streamer snapshot URL",
    )
    parser.add_argument(
        "--moonraker",
        default="http://127.0.0.1:7125",
        help="Moonraker base URL",
    )
    parser.add_argument(
        "--roi",
        default=None,
        help="Optional crop region x,y,w,h around the front build plate ear",
    )
    parser.add_argument(
        "--attempts",
        type=int,
        default=5,
        help="Maximum frames to inspect before falling back to manual picker",
    )
    parser.add_argument(
        "--confirm-frames",
        type=int,
        default=2,
        help="Consecutive matching frames required to confirm a tag ID",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.2,
        help="Seconds between snapshot attempts",
    )
    parser.add_argument(
        "--image",
        default=None,
        help="Optional local image path to test decoding offline instead of fetching from camera",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Dry-run mode: print detected Tag ID without sending G-code to Moonraker",
    )
    parser.add_argument(
        "--debug-image",
        default=None,
        help="Optional path to save annotated debug image",
    )
    args = parser.parse_args()

    roi = parse_roi(args.roi)

    detected_id: Optional[int] = None

    if args.image:
        frame = cv2.imread(args.image)
        if frame is None:
            print(f"[detect_plate] Could not read image: {args.image}", file=sys.stderr)
            return 1
        detected_id = detect_tag_in_frame(frame, roi=roi, debug_out=args.debug_image)
    else:
        last_id: Optional[int] = None
        streak = 0
        for _ in range(max(1, args.attempts)):
            frame = fetch_frame(args.camera_url)
            if frame is not None:
                found = detect_tag_in_frame(frame, roi=roi, debug_out=args.debug_image)
                if found is not None and found == last_id:
                    streak += 1
                elif found is not None:
                    last_id = found
                    streak = 1
                else:
                    last_id = None
                    streak = 0

                if streak >= args.confirm_frames:
                    detected_id = last_id
                    break
            time.sleep(args.delay)

    if detected_id is not None:
        print(f"[detect_plate] Confirmed Tag #{detected_id}")
        if not args.test:
            send_gcode(args.moonraker, f"_PLATE_TAG_DETECTED TAG_ID={detected_id}")
        return 0

    print("[detect_plate] No plate tag detected.")
    if not args.test:
        send_gcode(args.moonraker, "_PLATE_TAG_NOT_FOUND")
    return 0


if __name__ == "__main__":
    sys.exit(main())
