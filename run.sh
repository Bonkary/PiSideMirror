#!/bin/bash
# Launches PySideMirror inside labwc (a minimal Wayland compositor) so the
# display can be rotated. Run from the Pi's console (not over SSH), as a user
# in the video, input and render groups. Needs: labwc, wlr-randr.
#
# "portrait" and "flipped" in config.json set the rotation. MIRROR_TRANSFORM replaces the
# wlr-randr transform used for portrait (default 270); "flipped" still turns it around.

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"

MAIN="$SCRIPT_DIR/PiSideMirror/main.py"

# The wlr-randr transform that's 180 degrees from the given one
turnAround() {
    case "$1" in
        normal) echo 180 ;;
        90) echo 270 ;;
        180) echo normal ;;
        270) echo 90 ;;
        flipped) echo flipped-180 ;;
        flipped-90) echo flipped-270 ;;
        flipped-180) echo flipped ;;
        flipped-270) echo flipped-90 ;;
        *) echo "$1" ;;
    esac
}

# Succeeds if a setting in the main config.json is on
isOn() {
    "$PYTHON" -c "import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))['settings'][sys.argv[2]] else 1)" "$CONFIG" "$1" 2>/dev/null
}

PYTHON="python3"
for candidate in "$SCRIPT_DIR/venv/bin/python" "$SCRIPT_DIR/../venv/bin/python"; do
    [ -x "$candidate" ] && PYTHON="$candidate" && break
done

PYTHON="/venv/mirror/bin/python"

# Runs inside the labwc session (labwc starts this script with --inner)
if [ "$1" = "--inner" ]; then
    CONFIG="$(dirname "$MAIN")/config.json"
    # Creates config.json on the first start, so the orientation below can be read from it
    (cd "$(dirname "$MAIN")" && "$PYTHON" -c "import config")
    TRANSFORM=normal
    isOn portrait && TRANSFORM="${MIRROR_TRANSFORM:-270}"
    isOn flipped && TRANSFORM="$(turnAround "$TRANSFORM")"
    if [ "$TRANSFORM" != normal ]; then
        # The output may not be ready the instant the session starts
        for _ in 1 2 3 4 5 6 7 8 9 10; do
            OUTPUT="$(wlr-randr 2>/dev/null | awk 'NR==1 {print $1}')"
            [ -n "$OUTPUT" ] && break
            sleep 0.5
        done
        [ -n "$OUTPUT" ] && wlr-randr --output "$OUTPUT" --transform "$TRANSFORM"
    fi

    QT_QPA_PLATFORM=wayland "$PYTHON" "$MAIN"

    # labwc keeps running after its startup command ends, so shut it down
    labwc --exit
    exit
fi

# labwc needs a runtime dir; a console login without logind may not set one
if [ -z "$XDG_RUNTIME_DIR" ]; then
    export XDG_RUNTIME_DIR="/run/user/$(id -u)"
    mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
fi

# Hide the mouse cursor: build a cursor theme whose cursors are a single
# transparent pixel, and point labwc (and the Qt app it launches) at it
CURSOR_DIR="$XDG_RUNTIME_DIR/pisidemirror-cursors"
"$PYTHON" - "$CURSOR_DIR/blank/cursors" <<'EOF'
import os, struct, sys
cursorDir = sys.argv[1]
os.makedirs(cursorDir, exist_ok=True)
# Xcursor file: header, one table-of-contents entry, one 1x1 transparent image
imageChunk = struct.pack("<9I", 36, 0xFFFD0002, 1, 1, 1, 1, 0, 0, 0) + struct.pack("<I", 0)
data = struct.pack("<4sIII", b"Xcur", 16, 0x10000, 1) + struct.pack("<III", 0xFFFD0002, 1, 28) + imageChunk
names = ["default", "left_ptr", "arrow", "top_left_arrow", "pointer", "hand1", "hand2",
         "text", "xterm", "ibeam", "crosshair", "cross", "move", "grab", "grabbing",
         "wait", "watch", "progress", "help", "not-allowed", "all-scroll",
         "n-resize", "s-resize", "e-resize", "w-resize", "ne-resize", "nw-resize",
         "se-resize", "sw-resize", "ns-resize", "ew-resize", "nesw-resize", "nwse-resize",
         "col-resize", "row-resize", "top_side", "bottom_side", "left_side", "right_side",
         "top_left_corner", "top_right_corner", "bottom_left_corner", "bottom_right_corner",
         "sb_h_double_arrow", "sb_v_double_arrow", "fleur", "size_all"]
for name in names:
    with open(os.path.join(cursorDir, name), "wb") as f:
        f.write(data)
EOF
export XCURSOR_PATH="$CURSOR_DIR"
export XCURSOR_THEME=blank
export XCURSOR_SIZE=1

exec labwc -s "$SCRIPT_DIR/$(basename "${BASH_SOURCE[0]}") --inner"
