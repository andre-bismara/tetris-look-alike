# Blockfall

A falling-block puzzle game for Windows and macOS.

## Download

| System | File |
|---|---|
| Windows 10/11 (64-bit), installer | [Blockfall-Setup.exe](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/Blockfall-Setup.exe) |
| Windows 10/11 (64-bit), MSI package | [Blockfall.msi](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/Blockfall.msi) |
| macOS (Intel and Apple Silicon) | [Blockfall.dmg](https://github.com/andre-bismara/tetris-look-alike/releases/latest/download/Blockfall.dmg) |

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

## Sound

The game has original 8-bit style music (it speeds up with the level) and effects for moving, rotating,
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
