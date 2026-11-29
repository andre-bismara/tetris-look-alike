#!/usr/bin/env python3
"""Plays each ROM in a libretro core. Usage: test.py [screenshot_dir] (builds first with build.py)."""
import array, ctypes as C, re, subprocess, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "hal")]
from common import offsets, PIECES, CHARS

CORES = Path("/usr/lib/x86_64-linux-gnu/libretro")
SETUP = {  # core, extension, retro button ids for (rotate cw, rotate ccw, hold)
    "snes": ("snes9x", ".sfc", [(8,), (0,), (9,)]),
    "md":   ("genesis_plus_gx", ".md", [(8,), (0,), (1,)]),
    "gg":   ("genesis_plus_gx", ".gg", [(8,), (0,), (8, 0)]),
    "gb":   ("gambatte", ".gb", [(8,), (0,), (2,)]),
}
START, UP, DOWN, LEFT, RIGHT = 3, 4, 5, 6, 7
TITLE, PLAY, PAUSE, OVER = range(4)

# play: boots a ROM in an emulator and checks sound, controls, line clearing, pause and restart
def play(plat, shots):
    name, ext, (cw, ccw, hold) = SETUP[plat]
    path = HERE / "build" / ("blockfall" + ext)
    rom = path.read_bytes()
    core = C.CDLL(str(CORES / f"{name}_libretro.so"))
    frame = {"img": None, "fmt": 0, "pad": set()}
    pcm = bytearray()
    # env: answers the emulator's setup requests
    def env(cmd, data):
        if cmd == 3:                        # can duplicate frames
            C.cast(data, C.POINTER(C.c_bool))[0] = True
            return True
        if cmd == 10:
            frame["fmt"] = C.cast(data, C.POINTER(C.c_int))[0]
            return True
        return False
    # video: keeps the latest frame
    def video(data, w, h, pitch):
        if data:
            raw = {1: "BGRX", 2: "BGR;16", 0: "BGR;15"}[frame["fmt"]]
            frame["img"] = Image.frombytes("RGB", (w, h), C.string_at(data, pitch * h), "raw", raw, pitch)
    # batch: collects audio samples
    def batch(data, n):
        pcm.extend(C.string_at(data, n * 4)); return n
    types = [("environment", C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p), env),
             ("video_refresh", C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t), video),
             ("audio_sample", C.CFUNCTYPE(None, C.c_int16, C.c_int16),
              lambda l, r: pcm.extend(array.array("h", [l, r]).tobytes())),
             ("audio_sample_batch", C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t), batch),
             ("input_poll", C.CFUNCTYPE(None), lambda: None),
             ("input_state", C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint),
              lambda port, dev, idx, i: int(port == 0 and i in frame["pad"]))]
    keep = []
    for n, t, f in types:
        keep.append(t(f))
        getattr(core, "retro_set_" + n)(keep[-1])
    class Info(C.Structure):
        _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]
    core.retro_init()
    buf = C.create_string_buffer(rom, len(rom))
    info = Info(str(path).encode(), C.cast(buf, C.c_void_p), len(rom), None)
    core.retro_load_game.restype = C.c_bool
    assert core.retro_load_game(C.byref(info)), "emulator rejected the ROM"
    core.retro_get_memory_data.restype = C.c_void_p
    ram = core.retro_get_memory_data(2)

    if plat == "snes":
        text = (HERE / "build/snes.labels").read_text()
        sym = {m[2]: int(m[1], 16) for m in re.finditer(r"al (\w+) \.(\w+)", text)}
    else:
        import platlib
        sym = platlib.symbols(plat, HERE / "build" / plat)
    base = {"snes": 0, "md": 0xFF0000, "gb": 0xC000, "gg": 0xC000}[plat]
    # read: reads a game variable from emulated memory
    def read(var, size=1, offset=0):
        at = (sym[var] & 0xFFFFFF) - base + offset
        if plat == "md":                    # 68000 memory is stored byte swapped
            return int.from_bytes(bytes(C.string_at(ram + ((at + i) ^ 1), 1)[0] for i in range(size)), "big")
        return int.from_bytes(C.string_at(ram + at, size), "little")
    # score: current score (BCD on SNES)
    def score():
        if plat == "snes":                  # BCD
            return int(f"{read('score', 4):x}")
        return read("score", 4)

    total = [0]
    # run: advances frames while holding buttons
    def run(n=1, *keys):
        frame["pad"] = set(keys)
        for _ in range(n):
            core.retro_run(); total[0] += 1
            assert total[0] < 60000, "took too long"
    # tap: presses and releases buttons
    def tap(*keys): run(2, *keys); run(2)
    # shot: saves a screenshot
    def shot(label):
        if shots:
            run(3)
            w, h = frame["img"].size
            k = 4 if w <= 160 else 2
            frame["img"].resize((w * k, h * k), Image.NEAREST).save(shots / f"{plat}-{label}.png")
    # sound: measures the loudness over 120 frames
    def sound(label):
        del pcm[:]; run(120)
        a = array.array("h", bytes(pcm))[::2]
        mean = sum(a) / len(a)
        rms = (sum((x - mean) ** 2 for x in a) / len(a)) ** 0.5
        assert max(map(abs, a)) <= 32767
        return round(rms)

    run(90); shot("title")
    assert read("state") == TITLE
    run(3, START); run(20)
    assert read("state") == PLAY
    loud = sound("music")
    assert loud > 200, f"no music ({loud})"

    held_before, kind = read("held"), read("ptype")
    assert held_before == 255
    if len(hold) == 2:
        run(3, *hold)
    else:
        run(2, *hold)
    run(4)
    assert read("held") == kind, ("hold", read("held"), kind)
    r0 = read("prot"); k = read("ptype")
    tap(*cw); assert k == 1 or read("prot") == (r0 + 1) % 4, "rotate cw"
    tap(*ccw); assert k == 1 or read("prot") == r0, "rotate ccw"
    x0 = read("ppos", 2) & 15; tap(LEFT); assert read("ppos", 2) & 15 == x0 - 1, "left"
    tap(RIGHT); assert read("ppos", 2) & 15 == x0, "right"
    y0, s0 = read("ppos", 2) >> 4, score(); run(12, DOWN); run(2)
    assert read("ppos", 2) >> 4 > y0 and score() > s0, "soft drop"

    rows = 24 if plat in ("snes",) else None
    board = lambda: [read("board", 1, i) for i in range(28 * 16)]
    floor = next(r for r in range(20, 28) if all(board()[r * 16 + c] == 8 for c in range(16)))
    # best_move: simple automatic player that picks the best rotation and column
    def best_move():
        b, kind, pos = board(), read("ptype"), read("ppos", 2)
        choice = None
        for rot, cells in enumerate(offsets(PIECES[kind])):
            for x in range(0, 14):
                p = (pos >> 4) * 16 + x
                if any(b[p + o] for o in cells): continue
                while not any(b[p + 16 + o] for o in cells): p += 16
                g = list(b)
                for o in cells: g[p + o] = 1
                full = [r for r in range(2, floor) if all(g[r * 16 + c] for c in range(3, 13))]
                for r in full:
                    for y in range(r, 2, -1): g[y*16+3:y*16+13] = g[y*16-13:y*16-3]
                heights, holes = [], 0
                for c in range(3, 13):
                    col = [g[r * 16 + c] for r in range(2, floor)]
                    top = next((i for i, v in enumerate(col) if v), len(col))
                    heights.append(len(col) - top)
                    holes += col[top:].count(0)
                value = (0.76 * len(full) - 0.51 * sum(heights) - 0.36 * holes
                         - 0.18 * sum(abs(a - b) for a, b in zip(heights, heights[1:])))
                if choice is None or value > choice[0]: choice = (value, rot, x)
        return choice[1], choice[2]

    pieces, snapped = 0, False
    while read("lines", 2) < 12:
        assert read("state") == PLAY, f"game over after {pieces} pieces, {read('lines', 2)} lines"
        rot, x = best_move()
        for _ in range(3):
            if read("prot") == rot: break
            tap(*cw)
        for _ in range(12):
            now = read("ppos", 2) & 15
            if now == x: break
            tap(RIGHT if now < x else LEFT)
        tap(UP); run(2); pieces += 1
        if pieces == 14: shot("playing"); snapped = True
    assert read("level") == 2, read("level")
    run(10)
    if plat != "snes":                      # the panel must show the real numbers
        shown = lambda row: "".join(CHARS[read("canvas", 1, row * width + col + c) - font] for c in range(8))
        width, col = (40, 4) if plat == "md" else (20, 12)
        font = 17
        assert int(shown(20 if plat == "md" else 7)) == read("lines", 2), "lines panel"
    shot("level2")
    final = score()
    run(3, START); run(10); assert read("state") == PAUSE
    assert sound("pause") < loud / 3, "music did not stop on pause"
    shot("pause")
    run(3, START); run(10); assert read("state") == PLAY
    for _ in range(80):
        if read("state") == OVER: break
        tap(UP); run(2)
    assert read("state") == OVER
    run(30); shot("over")
    assert score() >= final
    best = score()
    run(3, START); run(20)
    assert read("state") == PLAY and score() == 0 and read("lines", 2) == 0
    print(f"{plat}: OK  {pieces} pieces, 12+ lines, score {best}, music rms {loud}")

# Run every platform, or only the one given
if __name__ == "__main__":
    shots = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    if len(sys.argv) > 2:
        play(sys.argv[2], shots)
    else:                                   # one process per emulator
        if shots: shots.mkdir(parents=True, exist_ok=True)
        bad = [p for p in SETUP if subprocess.run([sys.executable, __file__, str(shots or "/tmp/shots"), p]).returncode]
        sys.exit(f"failed: {bad}" if bad else 0)
