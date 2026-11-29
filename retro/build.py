#!/usr/bin/env python3
"""Builds every retro version into build/ and the download zips into release/.
Needs: cc65, sdcc, gcc-m68k-linux-gnu."""
import shutil, subprocess, sys, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "hal"), str(HERE / "c")]
import platlib, gen

build = HERE / "build"
build.mkdir(exist_ok=True)
subprocess.run([sys.executable, HERE / "snes" / "build.py"], check=True)
# Build each C-based console version
for plat, ext in platlib.PLATFORMS.items():
    work = build / plat
    work.mkdir(exist_ok=True)
    gen.generate(plat, work)
    platlib.build(plat, "BLOCKFALL", [HERE / "c" / "game.c"], work, build / ("blockfall" + ext))
readme = (HERE / "README.txt").read_bytes()
(HERE / "release").mkdir(exist_ok=True)
# Package each ROM with the README into a zip
for label, ext in [("snes", ".sfc"), ("megadrive", ".md"), ("gameboy", ".gb"), ("gamegear", ".gg")]:
    with zipfile.ZipFile(HERE / "release" / f"blockfall-{label}.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(build / ("blockfall" + ext), "blockfall" + ext)
        z.writestr("README.txt", readme)
print("done")
