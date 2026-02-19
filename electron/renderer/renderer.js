/**
 * renderer.js — JARVIS 2.0 Widget Frontend Logic
 *
 * Controls the listening loop, state transitions, and visual feedback.
 * Communicates with the Python backend exclusively through the
 * preload-exposed `window.jarvis` API.
 */

// ---------------------------------------------------------------------------
// DOM elements
// ---------------------------------------------------------------------------
const widget = document.getElementById("widget");
const statusIcon = document.getElementById("status-icon");
const statusLabel = document.getElementById("status-label");

// ---------------------------------------------------------------------------
// State machine
// ---------------------------------------------------------------------------
const STATES = {
  IDLE: "idle",
  LISTENING: "listening",
  PROCESSING: "processing",
  SUCCESS: "success",
  ERROR: "error",
};

let currentState = STATES.IDLE;
let listeningLoop = false; // continuous listen flag

function setState(state, label) {
  currentState = state;
  widget.className = `widget ${state}`;
  statusLabel.textContent = label || state.toUpperCase();

  switch (state) {
    case STATES.IDLE:
      statusIcon.textContent = "J";
      break;
    case STATES.LISTENING:
      statusIcon.textContent = "🎤";
      break;
    case STATES.PROCESSING:
      statusIcon.textContent = "⚡";
      break;
    case STATES.SUCCESS:
      statusIcon.textContent = "✓";
      break;
    case STATES.ERROR:
      statusIcon.textContent = "✗";
      break;
  }
}

// ---------------------------------------------------------------------------
// Continuous listening loop
// ---------------------------------------------------------------------------
async function startListening() {
  if (listeningLoop) return; // already running
  listeningLoop = true;

  while (listeningLoop) {
    setState(STATES.LISTENING, "LISTENING");

    try {
      const result = await window.jarvis.pipeline(4);

      if (result.error) {
        setState(STATES.ERROR, "BACKEND ERR");
        await sleep(2000);
        continue;
      }

      // No wake word detected — keep looping silently
      if (result.phase === "wakeword" || result.phase === "stt") {
        continue;
      }

      // Processing
      setState(STATES.PROCESSING, "WORKING");
      await sleep(300); // brief visual feedback

      if (result.success) {
        setState(STATES.SUCCESS, "DONE");
      } else {
        setState(STATES.ERROR, result.reply ? result.reply.substring(0, 16) : "FAILED");
      }

      await sleep(2000); // show result state briefly
    } catch (err) {
      console.error("Pipeline error:", err);
      setState(STATES.ERROR, "ERROR");
      await sleep(2000);
    }
  }

  setState(STATES.IDLE, "IDLE");
}

function stopListening() {
  listeningLoop = false;
}

// ---------------------------------------------------------------------------
// Click handler — toggle listening
// ---------------------------------------------------------------------------
widget.addEventListener("click", () => {
  if (currentState === STATES.IDLE || currentState === STATES.ERROR || currentState === STATES.SUCCESS) {
    startListening();
  } else {
    stopListening();
  }
});

// ---------------------------------------------------------------------------
// Startup — check backend health
// ---------------------------------------------------------------------------
(async function init() {
  setState(STATES.PROCESSING, "CONNECTING");

  try {
    const health = await window.jarvis.health();
    if (health.status === "ok") {
      setState(STATES.IDLE, "READY");
    } else {
      setState(STATES.ERROR, "NO BACKEND");
    }
  } catch {
    setState(STATES.ERROR, "NO BACKEND");
  }
})();

// ---------------------------------------------------------------------------
// Utilities
// ---------------------------------------------------------------------------
function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
