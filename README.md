# Blockfall

A falling-block puzzle game for Windows, macOS and retro consoles (through emulators).

## Download

| System | File |
|---|---|
| Windows 10/11 (64-bit), installer | [Blockfall-Setup.exe](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/Blockfall-Setup.exe) |
| Windows 10/11 (64-bit), MSI package | [Blockfall.msi](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/Blockfall.msi) |
| macOS (Intel and Apple Silicon) | [Blockfall.dmg](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/Blockfall.dmg) |
| Super Nintendo (SNES) ROM | [blockfall-snes.zip](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/blockfall-snes.zip) |
| Mega Drive / Genesis ROM | [blockfall-megadrive.zip](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/blockfall-megadrive.zip) |
| Game Boy ROM | [blockfall-gameboy.zip](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/blockfall-gameboy.zip) |
| PlayStation (PS1) disc image | [blockfall-ps1.chd](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/blockfall-ps1.chd) |
| Game Gear ROM | [blockfall-gamegear.zip](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/blockfall-gamegear.zip) |

All versions are on the [Releases page](https://github.com/andre-bismara/tetris-look-alike/releases).

## Installation

The installers are **not signed with a paid developer certificate**, so your system will warn you the first time.

### Windows (EXE)
1. Run `Blockfall-Setup.exe`.
2. If "Windows protected your PC" appears, click **More info → Run anyway**.
3. Follow the wizard, then open **Blockfall** from the Start menu.

### Windows (MSI)
1. Run `Blockfall.msi` (accept the warning as above if shown).
2. Open **Blockfall** from the Start menu.

Silent install, from an administrator terminal: `msiexec /i Blockfall.msi /qn`

Use either the EXE or the MSI, not both. Uninstall from **Settings → Apps**.

### macOS (DMG)
1. Open `Blockfall.dmg` and drag **Blockfall** to **Applications**.
2. Open it once. macOS will block it.
3. Go to **System Settings → Privacy & Security**, scroll down and click **Open Anyway**.

If macOS still refuses, run this in Terminal: `xattr -cr /Applications/Blockfall.app`

To uninstall, move the app to the Trash.

## Controls

| Key | Action |
|---|---|
| ← → | Move |
| ↓ | Soft drop |
| Space | Hard drop |
| ↑ or X | Rotate clockwise |
| Z | Rotate counterclockwise |
| C or left Shift | Hold piece |
| P or Esc | Pause / resume |
| M | Sound on / off |

Clearing 1, 2, 3 or 4 lines scores 100, 300, 500 or 800 points times the level.
The speed increases every 10 lines.

## Retro console versions

Download the zip for your console, extract it and open the ROM in an emulator.

| Console | ROM | Recommended emulator |
|---|---|---|
| SNES | `blockfall.sfc` | Snes9x or bsnes |
| Mega Drive / Genesis | `blockfall.md` | Genesis Plus GX (RetroArch), BlastEm or Kega Fusion |
| Game Gear | `blockfall.gg` | Genesis Plus GX (RetroArch) or Gearsystem |
| Game Boy | `blockfall.gb` | Gambatte (RetroArch) |

| Action | SNES | Mega Drive | Game Gear | Game Boy |
|---|---|---|---|---|
| Move / soft drop | D-pad | D-pad | D-pad | D-pad |
| Hard drop | Up | Up | Up | Up |
| Rotate | A / B | C / B | 2 / 1 | A / B |
| Hold | X, L or R | A | 1 + 2 | Select |
| Start / pause | Start | Start | Start | Start |

The retro versions keep the pieces, 7-bag, ghost, hold, scoring, levels, music and sound effects. Differences:
no animations, the music is a two-voice chiptune arrangement of the song, and the best score is lost when the console is turned off.
Game Boy and Game Gear use a 10x18 board (screen limit) and show one next piece; on Game Boy, pieces are told apart by gray patterns.

They were tested only in emulators (Snes9x, Genesis Plus GX and Gambatte), not on real hardware. The Game Boy ROM
leaves the boot logo area empty, so real hardware and emulators that require the original boot ROM will not start it.

To rebuild and test them (Linux with `cc65`, `sdcc`, `gcc-m68k-linux-gnu`, Pillow and the libretro cores):
`cd retro && python3 build.py && python3 test.py`

## PlayStation (PS1)

Open `blockfall-ps1.chd` directly in a PS1 emulator (DuckStation, or Beetle PSX / PCSX ReARMed in RetroArch).
The music is the original recording, played as CD audio.

| Action | Button |
|---|---|
| Move / soft drop | D-pad |
| Hard drop | Up |
| Rotate | Circle / Cross |
| Hold | Square, Triangle, L1, R1 or Select |
| Start / pause | Start |

**Not yet tested in an emulator or on a console**: the disc image was only built and checked for integrity.
The best score is lost when the console is turned off.

To rebuild it (needs PSn00bSDK 0.24, a `mipsel-none-elf` GCC, cmake, ninja, ffmpeg and chdman):
`PSN00BSDK=... PS1_GCC=... python3 retro/ps1/build.py`

## Sound

The background music is "Brick Breaker's Loop" (medievalscherzo625, made with Suno). The desktop game plays the
recording; it pauses and resumes with the game and keeps a constant speed. There are effects for moving, rotating,
holding, dropping, clearing lines, leveling up and game over. Press **M** or click **Sound** to mute; the choice is remembered.

## Development

Requires Node.js 22.12 or newer.

```sh
npm ci
npm start          # run the game
npm test           # test the game rules
npm run dist:win   # build EXE and MSI (on Windows)
npm run dist:mac   # build DMG (on macOS)
```

Every push to `main` builds the installers with GitHub Actions and publishes them to the release
for the version in `package.json`.
