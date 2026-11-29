"""Generates data.inc for the SNES version."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import audio
from common import *

out = []
# emit: writes a labelled block of bytes
def emit(label, data):
    out.append(f"{label}:")
    for i in range(0, len(data), 16):
        out.append("  .byte " + ",".join(f"${b:02X}" for b in data[i:i+16]))

# tile: converts an 8x8 tile to the SNES 2bpp format
def tile(rows):                    # 8 rows of colour numbers 0..3 -> 2bpp
    b = []
    for r in rows:
        b.append(sum((r[x] & 1) << (7 - x) for x in range(8)))
        b.append(sum((r[x] >> 1 & 1) << (7 - x) for x in range(8)))
    return b

# tiles: 0 empty, 1 block, 2 ghost, 3 empty cell, 4 wall, then the font
tiles = tile([[0] * 8] * 8)
tiles += tile([[0 if 7 in (x, y) else 1 if 0 in (x, y) else 3 if 6 in (x, y) else 2 for x in range(8)] for y in range(8)])
tiles += tile([[2 if (x in (0, 6) and y < 7) or (y in (0, 6) and x < 7) else 0 for x in range(8)] for y in range(8)])
tiles += tile([[3 if (x, y) in ((3, 3), (4, 3), (3, 4), (4, 4)) else 0 for x in range(8)] for y in range(8)])
tiles += tile([[2 if x in (3, 4) else 0 for x in range(8)] for y in range(8)])
FONT = len(tiles) // 16
for ch in CHARS:
    tiles += tile([[1 if c == "#" else 0 for c in row] for row in glyph(ch)])
emit("tiles", tiles)
out.append(f"TILES_SIZE = {len(tiles)}")

# rgb: converts a hex colour to SNES 15-bit, optionally darkened
def rgb(h, f=1.0):
    r, g, b = (min(255, int(int(h[i:i+2], 16) * f)) >> 3 for i in (0, 2, 4))
    v = r | g << 5 | b << 10
    return [v & 255, v >> 8]
pal = []
for c in COLORS:                   # palettes 0..6: light, main, dark
    light = "".join(f"{(int(c[i:i+2], 16) + 255) // 2:02x}" for i in (0, 2, 4))
    pal += rgb("11132a") + rgb(light) + rgb(c) + rgb(c, 0.6)
pal += rgb("11132a") + rgb("f0f0ff") + rgb("9aa0d0") + rgb("2c3058")   # palette 7: text
emit("palette", pal)

# words: writes a labelled list of 16-bit values
def words(label, values):
    out.append(f"{label}: .word " + ",".join(f"${v & 0xFFFF:04X}" for v in values))
words("shapes", [o for p in PIECES for rot in offsets(p) for o in rot])   # type*32 + rot*8
words("spawn", SPAWN)
words("kicks", KICKS)
out.append("gravity: .byte " + ",".join(map(str, GRAVITY)))

CODE = {c: FONT + i for i, c in enumerate(CHARS)}
TEXT = dict(logo="BLOCKFALL", press="PUSH START", hold="HOLD", next="NEXT", score="SCORE", best="BEST",
            level="LEVEL", lines="LINES", paused="PAUSED", resume="PUSH START", over="GAME OVER",
            c1="DPAD MOVE", c2="DOWN SOFT", c3="UP DROP", c4="A/B ROTATE", c5="X/L/R HOLD",
            blank="          ")
for k, s in TEXT.items():
    emit("t_" + k, [CODE[c] for c in s] + [0])
out.append(f"CH_0 = {CODE['0']}\nCH_SPACE = {CODE[' ']}")
spc = audio.build()
emit("spc", spc)
out.append(f"SPC_SIZE = {len(spc)}")
for n, i in audio.SONG_ID.items(): out.append(f"MUS_{n.upper()} = {i + 0x20}")
for n, i in audio.SFX_ID.items(): out.append(f"SFX_{n.upper()} = {i}")
(HERE / "data.inc").write_text("\n".join(out) + "\n")
