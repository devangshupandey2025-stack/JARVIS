/**
 * preload.js — Secure IPC bridge for JARVIS 2.0
 *
 * Exposes a minimal API to the renderer process via contextBridge,
 * ensuring full context isolation (no Node.js access in the page).
 */

const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("jarvis", {
  /**
   * Check if the Python backend is reachable.
   * @returns {Promise<{status: string}>}
   */
  health: () => ipcRenderer.invoke("backend:health"),

  /**
   * Record audio, transcribe, and detect wake word.
   * @param {number} duration — seconds to record (default 4)
   */
  listen: (duration = 4) => ipcRenderer.invoke("backend:listen", duration),

  /**
   * Full pipeline: listen → wake-word → Gemini → validate → execute → TTS.
   * @param {number} duration — seconds to record (default 4)
   */
  pipeline: (duration = 4) => ipcRenderer.invoke("backend:pipeline", duration),

  /**
   * Send a text command directly (skip STT).
   * @param {string} text
   */
  command: (text) => ipcRenderer.invoke("backend:command", text),

  /**
   * Speak arbitrary text via TTS.
   * @param {string} text
   */
  speak: (text) => ipcRenderer.invoke("backend:speak", text),
});
