# Python verifier for the 10x10 edge detector

`edge_detector.py` runs the same algorithm as the VHDL design on your computer:
the same steps, the same numbers and the same 8 images. Use it to check that the
DE10-Lite board gives the right answer. If the board and the script show the
same 6 characters, the hardware is working.

You only need Python 3 (no extra libraries).

## 1. Run it

Open a terminal in this folder and type:

```
python edge_detector.py
```

(On some computers the command is `python3` or `py`.)

It asks for an image number in binary, the same pattern as the switches
SW2 SW1 SW0. Type one (for example `101`) and press Enter. It prints that
image only:

```
  Image 101: faint line, contrast 30

        0 1 2 3 4 5 6 7 8 9
      +---------------------+
    0 | . . . . . . . . . . |
    1 | . . . . . . . S . . |
    2 | . . . . . . . # . . |
    ...
    6 | . . . . . . . E . . |
      +---------------------+

  Line     : start (1, 7)  ->  end (6, 7)
  Display  : _ 1 7 6 _ 7    (matches)
```

- The picture: `#` = line pixel, `.` = background, `S` = start point and
  `E` = end point found by the detector.
- `Line`: the start and end pixel as (row, column).
- `Display`: what the 7-segment displays should show. `(matches)` means it is
  the known correct answer for that image.

It then asks again, so you can check as many images as you like. Type `x` to
quit. Anything other than 3 binary digits or `x` gets a short reminder.

## 2. Compare with the board

1. Program the board with the Quartus project as usual.
2. Set the switches SW2..SW0 and type the same 3 digits into the script.
3. Check that the board shows the same as the `Display` line.

| Switches SW2..SW0 | Image                         | Board should show |
|-------------------|-------------------------------|-------------------|
| 000               | Image under test (TEST_IMAGE): vertical line (3,6)-(8,6) | `_ 3 6 8 _ 6` |
| 001               | Vertical line (2,4)-(7,4)     | `_ 2 4 7 _ 4`     |
| 010               | Bottom border (9,0)-(9,9)     | `_ 9 0 9 _ 9`     |
| 011               | Left border (0,0)-(9,0)       | `_ 0 0 9 _ 0`     |
| 100               | Black line on white (4,1)-(4,6) | `_ 4 1 4 _ 6`   |
| 101               | Faint line, contrast 30       | `_ 1 7 6 _ 7`     |
| 110               | 2-pixel line (5,4)-(5,5)      | `_ 5 4 5 _ 5`     |
| 111               | Empty image (no line)         | `_ - - - _ -`     |

How to read the display (digits counted left to right, digit 1 = HEX5):
digit 2 (HEX4) = start row, digit 3 (HEX3) = start column, digit 4 (HEX2) = end
row, digit 6 (HEX0) = end column. Digits 1 and 5 (HEX5, HEX1) are always off
(shown here as `_`) because they have dead segments on our board. Dashes on
digits 2, 3, 4 and 6 mean "no line found".

## 3. Test your own image

1. In `edge_pkg.vhd`, change the 100 numbers of `TEST_IMAGE`, then
   recompile and program the board.
2. In `edge_detector.py`, change `TEST_IMAGE` near the top to exactly the
   same 100 numbers.
3. Run the script and type `000`. Its `Display` line is what the board
   should show with the switches at `000`.

For a new image, the `Display` line will say `expected ...` with the old
answer instead of `(matches)`. That is fine: compare the board with the
`Display` line. You can also update `EXPECTED[0]` in the script once you know
the right answer.

## How the script matches the hardware

Each VHDL block has a Python function with the same name:

| VHDL file              | Python function                  | What it does |
|------------------------|----------------------------------|--------------|
| `image_selector.vhd`   | `image_selector`                 | Picks one of the 8 images |
| `window_extractor.vhd` | `window_extractor`               | 3x3 pixels around a pixel, border pixels repeated |
| `prewitt_unit.vhd`     | `prewitt_unit`                   | Gx = right - left column, Gy = bottom - top row |
| `threshold_unit.vhd`   | `threshold_unit`                 | Pass 1: peak gradient, T = peak / 2, no line if peak < 60 |
| `edge_map_store.vhd`   | `edge_map_store`                 | Pass 2: h map (abs(Gy) > T) and v map (abs(Gx) > T) |
| `start_finder.vhd`     | `start_finder`                   | Line direction, band centre, first edge |
| `end_finder.vhd`       | `end_finder`                     | Same, last edge |
| `seg7_display.vhd`     | `seg7_display`                   | Text for HEX5..HEX0 |
| `edge_top.vhd`         | `detect_edges`                   | Connects all the blocks |
