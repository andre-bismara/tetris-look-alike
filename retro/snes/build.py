#!/usr/bin/env python3
"""Builds ../build/blockfall.sfc (needs cc65)."""
import os, subprocess, sys
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
out = Path("../build"); out.mkdir(exist_ok=True)
subprocess.run([sys.executable, "gen.py"], check=True)
subprocess.run(["ca65", "-g", "-o", "../build/snes.o", "main.s"], check=True)
subprocess.run(["ld65", "-C", "lorom.cfg", "-Ln", "../build/snes.labels", "-o", "../build/snes.bin", "../build/snes.o"], check=True)
rom = bytearray((out / "snes.bin").read_bytes())
rom += b"\xFF" * (0x40000 - len(rom))
rom[0x7FDC:0x7FE0] = b"\xFF\xFF\x00\x00"
total = sum(rom) & 0xFFFF
rom[0x7FDC:0x7FE0] = (total ^ 0xFFFF).to_bytes(2, "little") + total.to_bytes(2, "little")
(out / "blockfall.sfc").write_bytes(rom)
print("blockfall.sfc ready")
