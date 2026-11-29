"""Shared graphics, sound tables and ROM building for the three platforms."""
import re
import subprocess
from pathlib import Path

HAL = Path(__file__).resolve().parent
PLATFORMS = {"md": ".md", "gb": ".gb", "gg": ".gg"}

# c_array: formats values as a C array declaration
def c_array(kind, name, values):
    return f"static const {kind} {name}[] = {{" + ",".join(str(v) for v in values) + "};"

# encode_tiles: converts tiles to each console's pixel format
def encode_tiles(plat, tiles, shades):
    """tiles: lists of 64 colour numbers (0..15). shades: 16 Game Boy shades (0 light .. 3 dark)."""
    out = []
    for t in tiles:
        for y in range(8):
            row = t[y * 8:y * 8 + 8]
            if plat == "ps1":           # 4 bits per pixel, left pixel in the low nibble
                out += [row[x] | row[x + 1] << 4 for x in range(0, 8, 2)]
            elif plat == "md":
                out += [row[x] << 4 | row[x + 1] for x in range(0, 8, 2)]
            else:
                if plat == "gb":
                    row, planes = [shades[c] for c in row], 2
                else:
                    planes = 4
                out += [sum((row[x] >> p & 1) << (7 - x) for x in range(8)) for p in range(planes)]
    return out

# color: converts an RGB hex colour to the console's palette format
def color(plat, hexrgb):
    r, g, b = (int(hexrgb[i:i+2], 16) for i in (0, 2, 4))
    if plat == "ps1":
        return r >> 3 | (g >> 3) << 5 | (b >> 3) << 10
    if plat == "md":
        return (r >> 5) << 1 | (g >> 5) << 5 | (b >> 5) << 9
    if plat == "gg":
        return r >> 4 | (g >> 4) << 4 | (b >> 4) << 8
    return 0

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# stream: converts note text into (note, frames) pairs ending with 255
def stream(text, unit):
    data, at = [], 0
    for tok in text.split():
        n, _, mult = tok.partition(":")
        note = 0 if n == "-" else (int(n[-1]) - 2) * 12 + NAMES.index(n[:-1]) + 1
        # round the running total, so a fractional unit does not drift
        length = int(mult or 1)
        frames = round((at + length) * unit) - round(at * unit)
        at += length
        assert 0 < frames < 255 and note <= 60
        data += [note, frames]
    return data + [255]

# write_periods: writes the note frequency tables for the sound chips
def write_periods(folder):
    freq = [440 * 2 ** ((n - 1 + 36 - 69) / 12) for n in range(1, 61)]
    psg = []
    for f in freq:
        p = round(3579545 / (32 * f))
        while p > 1023:
            p //= 2                     # too low for the chip: one octave up
        psg.append(p)
    text = ["#ifdef PLAT_GB",
            c_array("uint16_t", "pulse_periods", [0] + [max(0, round(2048 - 131072 / f)) for f in freq]),
            c_array("uint16_t", "wave_periods", [0] + [max(0, round(2048 - 65536 / f)) for f in freq]),
            "#else", c_array("uint16_t", "psg_periods", [0] + psg), "#endif"]
    (folder / "periods.h").write_text("\n".join(text) + "\n")

# run: runs a build command and stops on failure
def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)

# symbols: reads variable addresses from the build output, used by tests
def symbols(plat, work):
    """name -> address of the global variables, for the tests."""
    if plat == "md":
        out = subprocess.run(["m68k-linux-gnu-nm", work / "rom.elf"], capture_output=True, text=True, check=True).stdout
        return {m[2]: int(m[1], 16) for m in re.finditer(r"([0-9a-f]+) \w (\w+)", out)}
    out = (work / "rom.noi").read_text()
    return {m[1]: int(m[2], 16) for m in re.finditer(r"DEF _(\w+) 0x([0-9A-F]+)", out)}

# build: compiles and links one console ROM and fills in its header and checksum
def build(plat, title, sources, work, rom_path):
    """sources: C files of the game; generated headers must already be in `work`."""
    write_periods(work)
    inc = ["-I", HAL, "-I", work, f"-DPLAT_{plat.upper()}"]
    files = [*sources, HAL / "sound.c", HAL / f"hal_{plat}.c"]
    if plat == "md":
        (work / "start.s").write_text((HAL / "start.s").read_text().replace("@NAME@", title.ljust(48)))
        run(["m68k-linux-gnu-gcc", "-m68000", "-mstrict-align", "-fno-store-merging", "-Os", "-ffreestanding", "-fno-pic", "-fno-pie",
             "-fomit-frame-pointer", "-fno-tree-loop-distribute-patterns", "-fno-asynchronous-unwind-tables",
             *inc, "-nostdlib", "-static", "-no-pie", "-Wl,--build-id=none", "-T", HAL / "md.ld",
             "-o", work / "rom.elf", work / "start.s", *files, "-lgcc"])
        run(["m68k-linux-gnu-objcopy", "-O", "binary", "-R", ".bss", "-R", ".data", work / "rom.elf", work / "rom.bin"])
        rom = bytearray((work / "rom.bin").read_bytes())
        assert len(rom) <= 0x20000
        rom += b"\xFF" * (0x20000 - len(rom))
        total = sum(int.from_bytes(rom[i:i+2], "big") for i in range(0x200, len(rom), 2)) & 0xFFFF
        rom[0x18E:0x190] = total.to_bytes(2, "big")
    else:
        cpu = "-msm83" if plat == "gb" else "-mz80"
        asm = "sdasgb" if plat == "gb" else "sdasz80"
        run([asm, "-plosgff", work / "crt0.rel", HAL / f"crt0_{plat}.s"])
        rels = [work / "crt0.rel"]
        for f in files:
            rel = work / (Path(f).stem + ".rel")
            run(["sdcc", cpu, "--opt-code-size", *inc, "-c", f, "-o", rel])
            rels.append(rel)
        run(["sdcc", cpu, "--no-std-crt0", "--code-loc", "0x200", "--data-loc", "0xC000",
             "-Wl-j", "-o", work / "rom.ihx", *rels])
        rom = bytearray(b"\x00" * 0x8000)
        top = 0
        for line in (work / "rom.ihx").read_text().split():
            raw = bytes.fromhex(line[1:])
            count, addr, kind = raw[0], int.from_bytes(raw[1:3], "big"), raw[3]
            if kind == 0:
                limit = 0x8000 if plat == "gb" else 0x7FF0
                assert addr + count <= limit, f"{plat}: ROM too big ({addr + count:#x})"
                rom[addr:addr+count] = raw[4:4+count]
                top = max(top, addr + count)
        if plat == "gb":
            # 0x104-0x133 (boot logo) is left empty: fine for emulators
            rom[0x134:0x143] = title.encode("ascii")[:15].ljust(15, b"\0")
            rom[0x143:0x14D] = bytes(10)
            rom[0x14A] = 1
            check = 0
            for b in rom[0x134:0x14D]:
                check = (check - b - 1) & 255
            rom[0x14D] = check
            rom[0x14E:0x150] = b"\0\0"
            rom[0x14E:0x150] = (sum(rom) & 0xFFFF).to_bytes(2, "big")
        else:
            rom[0x7FF0:0x8000] = b"TMR SEGA" + bytes(7) + b"\x7C"
            rom[0x7FFA:0x7FFC] = (sum(rom[:0x7FF0]) & 0xFFFF).to_bytes(2, "little")
        print(f"  {plat}: {top} bytes used")
    rom_path.write_bytes(rom)
