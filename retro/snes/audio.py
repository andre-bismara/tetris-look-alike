"""Sound: monta o driver do SPC700, as amostras, as músicas e os efeitos."""
BASE = 0x0200
TICKS = 64                      # o driver avança 64 vezes por segundo


# Asm: tiny assembler for the instructions the sound driver uses
class Asm:
    """Montador mínimo: só as instruções do SPC700 usadas pelo driver."""
    def __init__(self):
        self.code, self.labels, self.fix = bytearray(), {}, []
    # label: records the current address under a name
    def label(self, name): self.labels[name] = BASE + len(self.code)
    # b: appends raw bytes
    def b(self, *v): self.code += bytes(v)
    # rel: emits a branch to be resolved later
    def rel(self, op, target):
        self.b(op, 0); self.fix.append((len(self.code) - 1, target, "rel", 0))
    # abs: emits an absolute address to be resolved later
    def abs(self, op, target, add=0):
        self.b(op, 0, 0); self.fix.append((len(self.code) - 2, target, "abs", add))
    # done: resolves all pending jumps and returns the machine code
    def done(self):
        for pos, target, kind, add in self.fix:
            addr = self.labels[target] + add
            if kind == "abs":
                self.code[pos:pos+2] = addr.to_bytes(2, "little")
            else:
                off = addr - (BASE + pos + 1)
                assert -128 <= off <= 127, target
                self.code[pos] = off & 255
        return bytes(self.code)


NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# note: converts a note name to its number (0 = rest)
def note(name):                 # "C4" -> 1..N ; "-" -> pausa
    if name == "-": return 0
    return (int(name[-1]) - 2) * 12 + NAMES.index(name[:-1]) + 1

# seq: converts note text into (note, duration) bytes ending in 0xFF
def seq(text, unit):            # "C4 E4:2 -" : duração em múltiplos de unit
    out, at = [], 0
    for tok in text.split():
        n, _, mult = tok.partition(":")
        # round the running total, so a fractional unit does not drift
        length_ = int(mult or 1)
        d = round((at + length_) * unit) - round(at * unit)
        at += length_
        assert 0 < d < 255
        out += [note(n), d]
    return bytes(out + [0xFF])

# length: total duration of a sequence
def length(data): return sum(data[1:-1:2])

# ---------- music and effects: (melody, bass, steps per unit) ----------
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import MELODY, BASS, EFFECTS, EIGHTH

SONGS = {"theme": (MELODY, BASS, EIGHTH * TICKS), "silence": ("-:4", "-:4", 16)}
SFX = EFFECTS
SONG_ID = {n: i for i, n in enumerate(SONGS)}
SFX_ID = {n: i + 1 for i, n in enumerate(SFX)}     # 1 = move (low priority)


# brr: encodes a looping 16-sample waveform
def brr(samples):               # 16 amostras de -8..7, um bloco em loop
    assert len(samples) == 16
    return bytes([0xB3] + [((samples[i] & 15) << 4) | (samples[i+1] & 15) for i in range(0, 16, 2)])

WAVES = [brr([6]*8 + [-6]*8), brr([6]*4 + [-3]*12),
         brr([0, 2, 4, 6, 7, 6, 4, 2, 0, -2, -4, -6, -7, -6, -4, -2])]


# build: assembles the sound driver, songs, effects and samples into one block
def build():
    a = Asm()
    LAST, TMP, KON, CMD = 0, 1, 2, 3
    PTR, START, TIMER, ACT = 0x10, 0x16, 0x1C, 0x1F        # 3 vozes: melodia, baixo, efeitos
    VOL = [0x26, 0x34, 0x48]
    # dsp: writes a constant to a sound chip register
    def dsp(reg, val): a.b(0x8F, reg, 0xF2, 0x8F, val, 0xF3)
    # dsp_a: writes the accumulator to a sound chip register
    def dsp_a(reg): a.b(0x8F, reg, 0xF2, 0xC4, 0xF3)

    a.b(0x20, 0xCD, 0xEF, 0xBD)                            # clrp; pilha
    dsp(0x6C, 0x20); dsp(0x5C, 0x00)
    for reg in (0x2C, 0x3C, 0x2D, 0x3D, 0x4D): dsp(reg, 0)
    dsp(0x0C, 0x60); dsp(0x1C, 0x60); dsp(0x5D, 0x03)
    for v, (src, adsr1, adsr2) in enumerate([(1, 0x8F, 0xEC), (2, 0x8F, 0xE0), (0, 0x8F, 0xE8)]):
        for r, val in enumerate([0, 0, 0, 0, src, adsr1, adsr2]):
            dsp(v * 16 + r, val)
        a.b(0x8F, 0, ACT + v)
    a.b(0x8F, 8000 // TICKS, 0xFA, 0x8F, 0x01, 0xF1)       # timer 0 = 64 Hz
    a.b(0xE4, 0xF4, 0xC4, LAST, 0x8F, 0xA5, 0xF4)          # avisa a CPU: pronto

    # Main loop: handles CPU commands and timer ticks
    a.label("main")
    a.b(0xE4, 0xF4, 0x64, LAST); a.rel(0xF0, "tick")
    a.b(0xC4, LAST, 0xE4, 0xF5, 0xC4, CMD)
    a.abs(0x3F, "command")
    a.b(0xE4, LAST, 0xC4, 0xF4)                            # confirma o comando
    a.label("tick")
    a.b(0xE4, 0xFD); a.rel(0xF0, "main")
    a.b(0x8F, 0, KON)
    for v in range(3): a.abs(0x3F, f"voice{v}")
    a.b(0xE4, KON); dsp_a(0x4C)
    a.abs(0x5F, "main")

    # Command handler: starts music or a sound effect
    a.label("command")
    a.b(0xE4, CMD, 0x68, 0x20); a.rel(0x90, "is_sfx")      # bcc
    a.b(0x80, 0xA8, 0x20, 0x1C, 0x1C, 0x5D)                # setc; sbc #$20; asl; asl; X
    for i, dp in enumerate([START, START+1, START+2, START+3]):
        a.abs(0xF5, "songs", i); a.b(0xC4, dp)
    a.b(0xBA, START, 0xDA, PTR, 0xBA, START+2, 0xDA, PTR+2)
    a.b(0x8F, 1, TIMER, 0x8F, 1, TIMER+1, 0x8F, 1, ACT, 0x8F, 1, ACT+1, 0x6F)
    a.label("is_sfx")
    a.b(0x68, 0x01); a.rel(0xD0, "start_sfx")
    a.b(0xE4, ACT+2); a.rel(0xF0, "start_sfx")
    a.b(0x6F)                                              # bipe não interrompe outro efeito
    a.label("start_sfx")
    a.b(0xE4, CMD, 0x1C, 0x5D)
    a.abs(0xF5, "sfx", 0); a.b(0xC4, PTR+4)
    a.abs(0xF5, "sfx", 1); a.b(0xC4, PTR+5)
    a.b(0x8D, 0, 0xF7, PTR+4, 0x3A, PTR+4); dsp_a(0x24)    # 1º byte = instrumento
    a.b(0x8F, 1, TIMER+2, 0x8F, 1, ACT+2, 0x6F)

    # One playback routine per voice: melody, bass and effects
    for v in range(3):
        p, base = PTR + v*2, v * 16
        a.label(f"voice{v}")
        a.b(0xE4, ACT+v); a.rel(0xF0, f"ret{v}")
        a.b(0x8B, TIMER+v); a.rel(0xD0, f"ret{v}")
        a.label(f"read{v}")
        a.b(0x8D, 0, 0xF7, p, 0x3A, p, 0x68, 0xFF); a.rel(0xD0, f"note{v}")
        if v < 2:
            a.b(0xBA, START+v*2, 0xDA, p); a.rel(0x2F, f"read{v}")
        else:
            a.b(0x8F, 0, ACT+v); dsp(base, 0); dsp(base+1, 0); a.b(0x6F)
        a.label(f"note{v}")
        a.b(0xC4, TMP, 0xF7, p, 0xC4, TIMER+v, 0x3A, p)
        a.b(0xE4, TMP); a.rel(0xD0, f"play{v}")
        dsp(base, 0); dsp(base+1, 0); a.b(0x6F)            # pausa
        a.label(f"play{v}")
        a.b(0x1C, 0x5D)
        a.abs(0xF5, "pitch", 0); dsp_a(base+2)
        a.abs(0xF5, "pitch", 1); dsp_a(base+3)
        dsp(base, VOL[v]); dsp(base+1, VOL[v])
        a.b(0x18, 1 << v, KON)                             # or kon,#bit
        a.label(f"ret{v}")
        a.b(0x6F)

    # ---------- dados ----------
    a.label("pitch"); a.b(0, 0)
    for n in range(1, 61):                                 # C2..B6
        freq = 440 * 2 ** ((n - 1 + 36 - 69) / 12)
        a.code += round(freq * 16 * 4096 / 32000).to_bytes(2, "little")
    table = []
    # stream: appends a labelled data stream
    def stream(name, data):
        a.label(name); a.code += data
    for name, (mel, bass, unit) in SONGS.items():
        m, b = seq(mel, unit), seq(bass, unit)
        assert length(m) == length(b), (name, length(m), length(b))
        stream("m_" + name, m); stream("b_" + name, b)
    for name, (inst, notes, unit) in SFX.items():
        stream("s_" + name, bytes([inst]) + seq(notes, unit))
    # word: reserves a pointer to be filled in later
    def word(label):
        table.append((len(a.code), label)); a.b(0, 0)
    a.label("songs")
    for name in SONGS: word("m_" + name); word("b_" + name)
    a.label("sfx"); a.b(0, 0)
    for name in SFX: word("s_" + name)
    # diretório de amostras alinhado em $xx00 (DIR = $03xx)
    page = (BASE + len(a.code) + 255) >> 8
    a.code += bytes((page << 8) - BASE - len(a.code))
    data_at = (page << 8) + len(WAVES) * 4
    for i in range(len(WAVES)):
        addr = (data_at + i * 9).to_bytes(2, "little")
        a.code += addr + addr
    for w in WAVES: a.code += w
    for pos, label in table:
        a.code[pos:pos+2] = a.labels[label].to_bytes(2, "little")
    # corrige o registrador DIR com a página real
    old = bytes([0x8F, 0x5D, 0xF2, 0x8F, 0x03, 0xF3])
    i = a.code.index(old); a.code[i+4] = page
    return a.done()
