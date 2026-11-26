// Tracking edits that haven't been saved yet.

import { state } from "./state.js";

export function isDirty() {
    if (state.view === "layout" || state.view === null) return false;
    if (state.mode === "json") {
        try {
            return JSON.stringify(JSON.parse(state.jsonText), null, 4) !== state.savedText;
        } catch {
            return true;
        }
    }
    return JSON.stringify(state.data, null, 4) !== state.savedText;
}

// Updates the "Unsaved changes" text and the Save/Discard buttons at the bottom of the editor
export function updateSaveBar() {
    const stateLabel = document.getElementById("saveState");
    const saveButton = document.getElementById("saveButton");
    const revertButton = document.getElementById("revertButton");
    if (!stateLabel) return;
    const dirty = isDirty();
    stateLabel.textContent = dirty ? "Unsaved changes" : "All changes saved";
    stateLabel.className = dirty ? "state dirty" : "state";
    saveButton.disabled = !dirty;
    revertButton.disabled = !dirty;
}

// Warns before closing or reloading the tab with unsaved edits
export function initUnsavedWarning() {
    window.addEventListener("beforeunload", (event) => {
        if (isDirty()) {
            event.preventDefault();
            event.returnValue = "";
        }
    });
}
