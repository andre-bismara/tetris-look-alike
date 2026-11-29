#!/usr/bin/env python3
"""Builds release/blockfall-ps1.chd. Needs PSn00bSDK 0.24 (PSN00BSDK), a mipsel-none-elf GCC
(PS1_GCC), cmake, ninja, ffmpeg and chdman."""
import os, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
RETRO = HERE.parent
sys.path[:0] = [str(RETRO / "hal"), str(RETRO / "c")]
import gen
from platlib import c_array

sdk, gcc = os.environ["PSN00BSDK"], os.environ["PS1_GCC"]
libs = f"{sdk}/lib/libpsn00b"
env = dict(os.environ, PSN00BSDK_LIBS=libs, PATH=f"{sdk}/bin:{gcc}/bin:{os.environ['PATH']}")
# run: runs a build tool with the PS1 SDK environment
def run(*cmd): subprocess.run([str(c) for c in cmd], check=True, env=env)

# Generate data, convert the music, compile and create the CHD disc image
with tempfile.TemporaryDirectory() as temp:
    data, work = Path(temp) / "gen", Path(temp) / "build"
    data.mkdir()
    gen.generate("ps1", data)
    # SPU pitch of the 28 sample square wave for notes 1..60 (C2..B6)
    pitches = [0] + [round(440 * 2 ** ((n - 34) / 12) * 28 * 4096 / 44100) for n in range(1, 61)]
    (data / "periods.h").write_text(c_array("uint16_t", "spu_pitches", pitches) + "\n")
    run("ffmpeg", "-y", "-loglevel", "error", "-i", RETRO.parent / "assets/brick-breakers-loop.mp3",
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", data / "music.wav")
    run("cmake", "-S", HERE, "-B", work, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
        f"-DCMAKE_TOOLCHAIN_FILE={libs}/cmake/sdk.cmake", f"-DPSN00BSDK_TC={gcc}",
        "-DPSN00BSDK_TARGET=mipsel-none-elf", f"-DGEN={data}")
    run("cmake", "--build", work)
    chd = RETRO / "release/blockfall-ps1.chd"
    run("chdman", "createcd", "-i", work / "blockfall.cue", "-o", chd, "-f")
    run("chdman", "verify", "-i", chd)
    run("chdman", "info", "-i", chd)
    check = Path(temp) / "check"; check.mkdir()
    run("chdman", "extractcd", "-i", chd, "-o", check / "d.cue", "-ob", check / "d.bin")
    print((check / "d.cue").read_text())
    if len(sys.argv) > 1:                       # keep the extracted image for inspection
        import shutil
        shutil.copytree(check, sys.argv[1], dirs_exist_ok=True)
