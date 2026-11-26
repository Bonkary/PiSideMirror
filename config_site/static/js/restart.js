// The Restart Mirror button in the top bar.

import { api } from "./api.js";
import { showToast } from "./dom.js";
import { isDirty } from "./unsaved.js";

const BUTTON_TEXT = "⟳ Restart Mirror";

async function restartMirror() {
    const restartButton = document.getElementById("restartButton");
    restartButton.disabled = true;
    restartButton.textContent = "Restarting…";
    try {
        await api("/api/restart", { method: "POST" });
        // Unsaved edits on this page aren't part of the restart, so say so
        showToast(isDirty() ? "Mirror restarted. Your unsaved changes on this page weren't included." : "Mirror restarted", "ok");
    } catch (error) {
        showToast(error.message, "error");
    } finally {
        restartButton.disabled = false;
        restartButton.textContent = BUTTON_TEXT;
    }
}

export function initRestartButton() {
    document.getElementById("restartButton").addEventListener("click", restartMirror);
}
