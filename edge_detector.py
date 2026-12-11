"""
edge_detector.py - Python version of the 10x10 Prewitt edge detector
(DE10-Lite project, CSEN 605 / ELCT B401 Digital System Design).

Every function below matches one VHDL block, so you can read the two side
by side. Run it with:   python edge_detector.py
No extra libraries are needed.

The steps (same as the hardware):
  1. image_selector    pick one of the 8 test images
  2. window_extractor  take the 3x3 pixels around one pixel
  3. prewitt_unit      compute Gx and Gy for that 3x3 window
  4. threshold_unit    pass 1: find the peak gradient, T = peak // 2
  5. edge_map_store    pass 2: mark every pixel whose |Gy| or |Gx| > T
  6. start_finder      find where the line starts
  7. end_finder        find where the line ends
  8. seg7_display      show "_ sr sc er _ ec", or "_---_-" if no line
"""

IMG_SIZE = 10     # the image is 10 x 10 pixels
MIN_PEAK = 60     # if the peak gradient is below this, there is no line


# -----------------------------------------------------------------------------
# The image under test (switches SW2..SW0 = 000).
# Same as TEST_IMAGE in edge_pkg.vhd: a line from (1,2) to (1,8).
# 0 = black, 255 = white.
# -----------------------------------------------------------------------------
TEST_IMAGE = [
    # c0   c1   c2   c3   c4   c5   c6   c7   c8   c9
    [  0,   0,   0,   0,   0,   0,   0,   0,   0,   0],   # r0
    [  0,   0,   0,   0,   0,   0,   0,   0,   0,   0],   # r1
    [  0,   0,   0,   0,   0,   0,   0,   0,   0,   0],   # r2
    [  0,   0,   0,   0,   0,   0, 255,   0,   0,   0],   # r3
    [  0,   0,   0,   0,   0,   0, 255,   0,   0,   0],   # r4
    [  0,   0,   0,   0,   0,   0, 255,   0,   0,   0],   # r5
    [  0,   0,   0,   0,   0,   0, 255,   0,   0,   0],   # r6
    [  0,   0,   0,   0,   0,   0, 255,   0,   0,   0],   # r7
    [  0,   0,   0,   0,   0,   0, 255,   0,   0,   0],   # r8
    [  0,   0,   0,   0,   0,   0,   0,   0,   0,   0],   # r9
]


# =============================================================================
# 1. image_selector
# =============================================================================
def make_line(r0, c0, r1, c1, fg, bg):
    """Image filled with colour bg, with a rectangle (r0..r1, c0..c1) in fg."""
    image = []
    for r in range(IMG_SIZE):
        row = []
        for c in range(IMG_SIZE):
            if r0 <= r <= r1 and c0 <= c <= c1:
                row.append(fg)
            else:
                row.append(bg)
        image.append(row)
    return image


# The 8 images, chosen with the switches SW2..SW0 (0 to 7)
IMAGES = [
    TEST_IMAGE,                          # 0: image under test
    make_line(2, 4, 7, 4, 255,   0),     # 1: vertical line   (2,4)-(7,4)
    make_line(9, 0, 9, 9, 255,   0),     # 2: bottom border   (9,0)-(9,9)
    make_line(0, 0, 9, 0, 255,   0),     # 3: left border     (0,0)-(9,0)
    make_line(4, 1, 4, 6,   0, 255),     # 4: black on white  (4,1)-(4,6)
    make_line(1, 7, 6, 7, 130, 100),     # 5: faint line, contrast 30
    make_line(5, 4, 5, 5, 255,   0),     # 6: 2-pixel line    (5,4)-(5,5)
    make_line(0, 0, 0, 0,   0,   0),     # 7: empty image -> "_---_-"
]

# What the 7-segment display shows on the board for each image
EXPECTED = ["_368_6", "_247_4", "_909_9", "_009_0",
            "_414_6", "_176_7", "_545_5", "_---_-"]


def image_selector(sel):
    """Return image number sel (0..7)."""
    return IMAGES[sel]


# =============================================================================
# 2. window_extractor
# =============================================================================
def clamp(i):
    """Keep an index inside 0..9 (replicate padding at the border)."""
    if i < 0:
        return 0
    if i > IMG_SIZE - 1:
        return IMG_SIZE - 1
    return i


def window_extractor(image, row, col):
    """The 3x3 pixels around (row, col). window[1][1] is the centre pixel.
    Outside the image we reuse the nearest border pixel, so a flat
    background never gives a false edge at the border."""
    window = [[0] * 3 for _ in range(3)]
    for dr in range(3):
        for dc in range(3):
            window[dr][dc] = image[clamp(row + dr - 1)][clamp(col + dc - 1)]
    return window


# =============================================================================
# 3. prewitt_unit
# =============================================================================
def prewitt_unit(window):
    """Prewitt gradients of one 3x3 window.

        Gx kernel        Gy kernel
        -1  0 +1         -1 -1 -1
        -1  0 +1          0  0  0
        -1  0 +1         +1 +1 +1

    Gx = right column - left column  (big next to a VERTICAL line)
    Gy = bottom row   - top row      (big next to a HORIZONTAL line)
    """
    left   = window[0][0] + window[1][0] + window[2][0]
    right  = window[0][2] + window[1][2] + window[2][2]
    top    = window[0][0] + window[0][1] + window[0][2]
    bottom = window[2][0] + window[2][1] + window[2][2]

    gx = right - left
    gy = bottom - top
    return gx, gy


# =============================================================================
# 4. threshold_unit  (pass 1 of the control FSM)
# =============================================================================
def threshold_unit(image):
    """Go over all 100 pixels and keep the largest max(|Gx|, |Gy|).
    Returns (threshold, line_present)."""
    peak = 0
    for r in range(IMG_SIZE):
        for c in range(IMG_SIZE):
            gx, gy = prewitt_unit(window_extractor(image, r, c))
            strength = max(abs(gx), abs(gy))
            if strength > peak:
                peak = strength

    threshold = peak // 2            # in hardware: shift right by 1 bit
    line_present = peak >= MIN_PEAK
    return threshold, line_present


# =============================================================================
# 5. edge_map_store  (pass 2 of the control FSM)
# =============================================================================
def edge_map_store(image, threshold):
    """Build the two edge maps (10x10 grids of 0/1):
         h[r][c] = 1 if |Gy| > T   (edge of a horizontal line)
         v[r][c] = 1 if |Gx| > T   (edge of a vertical line)"""
    h = [[0] * IMG_SIZE for _ in range(IMG_SIZE)]
    v = [[0] * IMG_SIZE for _ in range(IMG_SIZE)]
    for r in range(IMG_SIZE):
        for c in range(IMG_SIZE):
            gx, gy = prewitt_unit(window_extractor(image, r, c))
            h[r][c] = 1 if abs(gy) > threshold else 0
            v[r][c] = 1 if abs(gx) > threshold else 0
    return h, v


# =============================================================================
# 6 + 7. start_finder and end_finder
# =============================================================================
def first_one(flags):
    """Index of the first 1 in a list of 10 flags (0 if none)."""
    for i in range(IMG_SIZE):
        if flags[i] == 1:
            return i
    return 0


def last_one(flags):
    """Index of the last 1 in a list of 10 flags (0 if none)."""
    for i in range(IMG_SIZE - 1, -1, -1):
        if flags[i] == 1:
            return i
    return 0


def band_centre(flags):
    """A thin line gives one band of edges on EACH side of it, so the line
    is in the middle of the two bands. If the bands are only 1 apart, the
    line is on the image border (row/col 0 or 9)."""
    a = first_one(flags)
    b = last_one(flags)
    if b - a == 1 and a == 0:
        return 0
    if b - a == 1 and b == IMG_SIZE - 1:
        return IMG_SIZE - 1
    return (a + b) // 2


def summarise_edges(h, v):
    """Count edge bits and note which rows / columns contain them."""
    cnt_h, cnt_v = 0, 0
    row_h, col_h = [0] * IMG_SIZE, [0] * IMG_SIZE
    row_v, col_v = [0] * IMG_SIZE, [0] * IMG_SIZE
    for r in range(IMG_SIZE):
        for c in range(IMG_SIZE):
            if h[r][c] == 1:
                cnt_h += 1
                row_h[r] = 1
                col_h[c] = 1
            if v[r][c] == 1:
                cnt_v += 1
                row_v[r] = 1
                col_v[c] = 1
    return cnt_h, cnt_v, row_h, col_h, row_v, col_v


def start_finder(h, v):
    """Start point of the line. Returns (row, col, found)."""
    cnt_h, cnt_v, row_h, col_h, row_v, col_v = summarise_edges(h, v)
    if cnt_h == 0 and cnt_v == 0:                 # no edges at all
        return 0, 0, False
    if cnt_h >= cnt_v:                            # horizontal line
        return band_centre(row_h), first_one(col_h), True
    else:                                         # vertical line
        return first_one(row_v), band_centre(col_v), True


def end_finder(h, v):
    """End point of the line. Returns (row, col, found)."""
    cnt_h, cnt_v, row_h, col_h, row_v, col_v = summarise_edges(h, v)
    if cnt_h == 0 and cnt_v == 0:
        return 0, 0, False
    if cnt_h >= cnt_v:                            # horizontal line
        return band_centre(row_h), last_one(col_h), True
    else:                                         # vertical line
        return last_one(row_v), band_centre(col_v), True


# =============================================================================
# 8. seg7_display
# =============================================================================
def seg7_display(start_row, start_col, end_row, end_col, valid):
    """The six digits HEX5..HEX0 as text: "_ sr sc er _ ec" or "_---_-".
    HEX5 and HEX1 are always blank (dead segments on our board)."""
    if not valid:
        return "_---_-"
    return f"_{start_row}{start_col}{end_row}_{end_col}"


# =============================================================================
# Top level (edge_top): run the whole pipeline on one image
# =============================================================================
def detect_edges(image):
    """Return (display text, start point, end point). Points are None if no line."""
    threshold, line_present = threshold_unit(image)      # pass 1
    h, v = edge_map_store(image, threshold)              # pass 2
    sr, sc, start_found = start_finder(h, v)
    er, ec, end_found = end_finder(h, v)
    valid = start_found and end_found and line_present
    display = seg7_display(sr, sc, er, ec, valid)
    if valid:
        return display, (sr, sc), (er, ec)
    return display, None, None


# =============================================================================
# Text output
# =============================================================================
DESCRIPTIONS = [
    "image under test (TEST_IMAGE)",
    "vertical line (2,4)-(7,4)",
    "bottom border (9,0)-(9,9)",
    "left border (0,0)-(9,0)",
    "black line on white (4,1)-(4,6)",
    "faint line, contrast 30",
    "2-pixel line (5,4)-(5,5)",
    "empty image, no line",
]


def print_image(image, start, end):
    """Draw the image in a box. '#' = line pixel, '.' = background,
    S = start point and E = end point found by the detector.
    The background is the most common pixel value, so a dark line on a
    white image is drawn the same way as a white line on a black one."""
    pixels = [p for row in image for p in row]
    background = max(set(pixels), key=pixels.count)
    width = 2 * IMG_SIZE + 1
    print("        " + " ".join(str(c) for c in range(IMG_SIZE)))
    print("      +" + "-" * width + "+")
    for r in range(IMG_SIZE):
        cells = []
        for c in range(IMG_SIZE):
            if (r, c) == start and (r, c) == end:
                cells.append("*")
            elif (r, c) == start:
                cells.append("S")
            elif (r, c) == end:
                cells.append("E")
            elif image[r][c] != background:
                cells.append("#")
            else:
                cells.append(".")
        print(f"    {r} | " + " ".join(cells) + " |")
    print("      +" + "-" * width + "+")


def show_result(sel):
    image = image_selector(sel)
    display, start, end = detect_edges(image)
    print()
    print(f"  Image {sel:03b}: {DESCRIPTIONS[sel]}")
    print()
    print_image(image, start, end)
    print()
    if start is None:
        print("  Line     : none found")
    else:
        print(f"  Line     : start {start}  ->  end {end}")
    board = " ".join(display)
    check = "matches" if display == EXPECTED[sel] else f"expected {' '.join(EXPECTED[sel])}"
    print(f"  Display  : {board}    ({check})")
    print("             digit 2,3 = start row,col   digit 4,6 = end row,col")
    print()


def main():
    while True:
        try:
            entry = input("Image number in binary (000-111), or x to quit: ").strip().lower()
        except EOFError:
            break
        if entry == "x":
            break
        if len(entry) == 3 and all(ch in "01" for ch in entry):
            show_result(int(entry, 2))
        else:
            print("  Please type 3 binary digits, for example 101, or x to quit.")


if __name__ == "__main__":
    main()