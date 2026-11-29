const { app, BrowserWindow, Menu } = require("electron");
const path = require("path");
const smoke = process.argv.includes("--smoke-test"); // used by the build pipeline

// Creates the game window once Electron is ready; in smoke-test mode it starts a game and exits with the result
app.whenReady().then(async () => {
  Menu.setApplicationMenu(process.platform === "darwin"
    ? Menu.buildFromTemplate([{ role: "appMenu" }, { role: "windowMenu" }]) : null);
  const win = new BrowserWindow({
    width: 760, height: 700, minWidth: 700, minHeight: 560, show: !smoke,
    backgroundColor: "#11132a", title: "Blockfall",
    webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false },
  });
  // Security: block pop-up windows and navigation away from the game
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("will-navigate", e => e.preventDefault());
  try {
    await win.loadFile(path.join(__dirname, "src", "index.html"));
    if (smoke) {
      const ok = await win.webContents.executeJavaScript(
        "document.getElementById('play').click(); state === 'playing' && !!game.piece && Sound.musicPlaying");
      app.exit(ok ? 0 : 1);
    }
  } catch (error) {
    console.error(error);
    app.exit(1);
  }
});
// Quit the app when every window is closed
app.on("window-all-closed", () => app.quit());
