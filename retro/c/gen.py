"""Generates data.h of the C versions (Mega Drive, Game Boy, Game Gear)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "hal")]
from common import *
from platlib import c_array, encode_tiles, color, stream

# generate: writes data.h with tiles, palette, piece tables, music and effects
def generate(plat, work):
    fps = 59.73 if plat == "gb" else 59.94 if plat == "ps1" else 59.92
    # tile: builds an 8x8 tile from a function of (x, y)
    def tile(fn):
        return [fn(x, y) for y in range(8) for x in range(8)]
    # 0 empty, 1 cell, 2 wall, 3..9 blocks, 10..16 ghosts, then the font
    tiles = [tile(lambda x, y: 0)]
    tiles.append(tile(lambda x, y: 3 if (x, y) in ((3, 3), (4, 3), (3, 4), (4, 4)) else 0))
    tiles.append(tile(lambda x, y: 2 if x in (3, 4) else 0))
    if plat == "gb":
        # without colour, every piece gets its own pattern (colour 1, 2, 3 = light, mid, dark gray)
        fills = [lambda x, y: 13 if 2 <= x <= 4 and 2 <= y <= 4 else 15, lambda x, y: 14,
                 lambda x, y: 15 if (x + y) % 2 else 13, lambda x, y: 15 if y % 2 else 13,
                 lambda x, y: 15 if x % 2 else 13, lambda x, y: 15 if (x + y) % 4 < 2 else 14,
                 lambda x, y: 14 if 2 <= x <= 4 and 2 <= y <= 4 else 13]
        for f in fills:
            tiles.append(tile(lambda x, y: 0 if 7 in (x, y) else 15 if x in (0, 6) or y in (0, 6) else f(x, y)))
        for p in range(7):
            tiles.append(tile(lambda x, y: 13 if (x in (1, 5) and 1 <= y <= 5) or (y in (1, 5) and 1 <= x <= 5) else 0))
    else:
        for p in range(7):
            tiles.append(tile(lambda x, y: 0 if 7 in (x, y) else 1 if 0 in (x, y) else 2 if 6 in (x, y) else p + 4))
        for p in range(7):
            tiles.append(tile(lambda x, y: p + 4 if (x in (0, 6) and y < 7) or (y in (0, 6) and x < 7) else 0))
    font = len(tiles)
    for ch in CHARS:
        rows = glyph(ch)
        tiles.append(tile(lambda x, y: 1 if rows[y][x] == "#" else 0))
    shades = [0, 3, 2, 1] + [0] * 9 + [1, 2, 3]
    out = ["#include <stdint.h>", c_array("uint8_t", "tiles", encode_tiles(plat, tiles, shades)),
           f"#define TILE_COUNT {len(tiles)}\n#define FONT {font}\n#define DIGIT0 {CHARS.index('0')}\n#define LETTER_A {CHARS.index('A')}",
           'static const char CHARS[] = "' + CHARS.replace('"', '\\"') + '";',
           c_array("uint16_t", "palette", [color(plat, h) for h in
                   ["11132a", "ffffff", "9aa0d0", "404878", *COLORS, "000000", "000000", "000000", "000000", "000000"]]),
           c_array("int16_t", "shapes", [o for p in PIECES for rot in offsets(p) for o in rot]),
           c_array("int16_t", "spawn", SPAWN), c_array("int16_t", "kicks", KICKS),
           c_array("uint8_t", "gravity", GRAVITY),
           c_array("uint8_t", "mus_melody", stream(MELODY, EIGHTH * fps)),
           c_array("uint8_t", "mus_bass", stream(BASS, EIGHTH * fps))]
    for name, (_, notes, unit) in EFFECTS.items():
        out.append(c_array("uint8_t", "sfx_" + name, stream(notes, unit)))
    (work / "data.h").write_text("\n".join(out) + "\n")
