// The Update Mirror button in the top bar.

import { api } from "./api.js";
import { showToast } from "./dom.js";
import { isDirty } from "./unsaved.js";

const BUTTON_TEXT = "↓ Update Mirror";
const POLL_MS = 2000;
const MAX_SILENT_MS = 60 * 1000;  // the site itself restarts during an update, so it's gone for a moment

const updateButton = document.getElementById("updateButton");

function wait(delay_ms) {
    return new Promise((resolve) => setTimeout(resolve, delay_ms));
}

function setBusy(is_busy) {
    updateButton.disabled = is_busy;
    updateButton.textContent = is_busy ? "Updating…" : BUTTON_TEXT;
}

// Follows a running update until it ends, and returns its last status
async function followUpdate() {
    let shownStep = "";
    let lastReply = Date.now();
    while (true) {
        try {
            const status = await api("/api/update");
            lastReply = Date.now();
            if (status.state !== "running") return status;
            if (status.step && status.step !== shownStep) {
                shownStep = status.step;
                showToast(`${shownStep}…`);
            }
        } catch {
            if (Date.now() - lastReply > MAX_SILENT_MS) {
                throw new Error("Lost contact with the mirror while it was updating. Reload the page in a minute.");
            }
        }
        await wait(POLL_MS);
    }
}

async function finishUpdate() {
    const status = await followUpdate();
    if (status.state === "failed") throw new Error(status.error);
    if (status.upToDate) {
        showToast("Already up to date", "ok");
        return;
    }
    showToast("Mirror updated. Reloading this page…", "ok");
    await wait(2000);
    location.reload();
}

async function run(first_step) {
    setBusy(true);
    try {
        await first_step();
        await finishUpdate();
    } catch (error) {
        showToast(error.message, "error");
    } finally {
        setBusy(false);
    }
}

function startUpdate() {
    const unsavedNote = isDirty() ? "\n\nYour unsaved changes on this page will be lost." : "";
    if (!confirm(`Update the mirror to the latest version?\n\nThis can take a few minutes, and the mirror restarts. Your settings are kept.${unsavedNote}`)) return;
    run(() => api("/api/update", { method: "POST" }));
}

export async function initUpdateButton() {
    updateButton.addEventListener("click", startUpdate);
    try {
        // Pick up an update that was already running when the page opened
        if ((await api("/api/update")).state === "running") run(async () => {});
    } catch { /* the button still works */ }
}
