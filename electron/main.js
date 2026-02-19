/**
 * main.js — Electron main process for JARVIS 2.0
 *
 * Creates a frameless, always-on-top, circular floating widget that
 * communicates with the Python FastAPI backend over HTTP.
 */

const { app, BrowserWindow, ipcMain, screen, Tray, Menu } = require("electron");
const path = require("path");

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------
const WIDGET_SIZE = 120; // px — diameter of the circle
const BACKEND_URL = "http://127.0.0.1:8000";

let mainWindow = null;
let tray = null;

// ---------------------------------------------------------------------------
// Window creation
// ---------------------------------------------------------------------------
function createWidget() {
  const { width: screenW, height: screenH } = screen.getPrimaryDisplay().workAreaSize;

  mainWindow = new BrowserWindow({
    width: WIDGET_SIZE,
    height: WIDGET_SIZE,
    x: screenW - WIDGET_SIZE - 30,
    y: screenH - WIDGET_SIZE - 30,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    resizable: false,
    skipTaskbar: true,
    hasShadow: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.loadFile(path.join(__dirname, "renderer", "index.html"));
  mainWindow.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });

  // Make the window draggable by mouse
  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

// ---------------------------------------------------------------------------
// System tray (right-click to quit)
// ---------------------------------------------------------------------------
function createTray() {
  // Use a simple default icon; replace with your own icon file for production
  tray = new Tray(path.join(__dirname, "renderer", "icon.png"));
  const contextMenu = Menu.buildFromTemplate([
    { label: "Show JARVIS", click: () => mainWindow && mainWindow.show() },
    { type: "separator" },
    { label: "Quit", click: () => app.quit() },
  ]);
  tray.setToolTip("JARVIS 2.0");
  tray.setContextMenu(contextMenu);
}

// ---------------------------------------------------------------------------
// IPC handlers — bridge between renderer and Python backend
// ---------------------------------------------------------------------------
function registerIPC() {
  const fetch = (...args) =>
    import("node-fetch").then(({ default: f }) => f(...args));

  // Health check
  ipcMain.handle("backend:health", async () => {
    try {
      const res = await (await fetch(`${BACKEND_URL}/health`)).json();
      return res;
    } catch {
      return { status: "unreachable" };
    }
  });

  // Listen (record + transcribe + wake-word)
  ipcMain.handle("backend:listen", async (_event, duration = 4) => {
    try {
      const res = await (
        await fetch(`${BACKEND_URL}/listen`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ duration }),
        })
      ).json();
      return res;
    } catch (err) {
      return { error: err.message };
    }
  });

  // Full pipeline (listen → wake-word → Gemini → validate → execute → TTS)
  ipcMain.handle("backend:pipeline", async (_event, duration = 4) => {
    try {
      const res = await (
        await fetch(`${BACKEND_URL}/pipeline`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ duration }),
        })
      ).json();
      return res;
    } catch (err) {
      return { error: err.message };
    }
  });

  // Send a direct text command
  ipcMain.handle("backend:command", async (_event, text) => {
    try {
      const res = await (
        await fetch(`${BACKEND_URL}/command`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text }),
        })
      ).json();
      return res;
    } catch (err) {
      return { error: err.message };
    }
  });

  // TTS only
  ipcMain.handle("backend:speak", async (_event, text) => {
    try {
      const res = await (
        await fetch(`${BACKEND_URL}/speak`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text }),
        })
      ).json();
      return res;
    } catch (err) {
      return { error: err.message };
    }
  });
}

// ---------------------------------------------------------------------------
// App lifecycle
// ---------------------------------------------------------------------------
app.whenReady().then(() => {
  createWidget();
  createTray();
  registerIPC();
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

app.on("activate", () => {
  if (BrowserWindow.getAllWindows().length === 0) createWidget();
});
