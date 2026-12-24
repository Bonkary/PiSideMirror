// A config's page: loading it, the Form/JSON tabs, and saving or discarding changes.

import { api } from "./api.js";
import { contentArea, el, showToast } from "./dom.js";
import { renderForm } from "./fields.js";
import { renderJsonEditor } from "./jsonEditor.js";
import { openView, refreshSummary } from "./navigation.js";
import { LIVE_MODULES } from "./settings.js";
import { state } from "./state.js";
import { updateSaveBar } from "./unsaved.js";
import { kindOf } from "./utils.js";

// Loads a config ("main" or a module name) and shows it
export async function openEditor(view_name) {
    contentArea.replaceChildren(el("p", { class: "muted", text: "Loading…" }));
    try {
        const payload = await api(`/api/config/${encodeURIComponent(view_name)}`);
        if (state.view !== view_name) return;
        state.canReset = Boolean(payload.canReset);
        if (payload.data === null) {
            // The file on disk isn't valid JSON: open the text editor so it can be fixed
            state.data = null;
            state.savedText = "";
            state.jsonText = payload.raw;
            state.loadError = payload.error;
            state.mode = "json";
        } else {
            state.data = payload.data;
            state.savedText = JSON.stringify(payload.data, null, 4);
            state.jsonText = state.savedText;
            state.loadError = null;
            state.mode = "form";
        }
        renderEditor();
    } catch (error) {
        contentArea.replaceChildren(el("div", { class: "banner error", text: error.message }));
    }
}

function renderEditor() {
    const isMain = state.view === "main";
    const title = isMain ? "Main settings" : state.view;
    const filePath = isMain ? "PiSideMirror/config.json" : `PiSideMirror/Modules/${state.view}/config.json`;
    let liveNote = LIVE_MODULES.has(state.view)
        ? "This module reloads its settings by itself; changes show within one rotation."
        : "Changes take effect after the mirror restarts (use Restart Mirror at the top).";
    if (!isMain && state.mode === "json") {
        liveNote += " Name, size and alts are set by the module's developer, so edits to them here are ignored.";
    }
    if (isMain && state.mode === "json") {
        liveNote += " Screen resolution and portrait/landscape can't be changed here, so edits to them are ignored.";
    }

    const formTab = el("button", {
        class: state.mode === "form" ? "active" : "",
        onclick: () => switchMode("form"),
    }, "Form");
    const jsonTab = el("button", {
        class: state.mode === "json" ? "active" : "",
        onclick: () => switchMode("json"),
    }, "JSON");

    const body = state.mode === "form" ? renderForm() : renderJsonEditor();

    const saveBar = el("div", { class: "saveBar" }, [
        el("span", { id: "saveState", class: "state" }),
        el("button", { id: "revertButton", class: "button", onclick: revert }, "Discard"),
        el("button", { id: "saveButton", class: "button primary", onclick: save }, "Save"),
    ]);

    const resetButton = state.canReset
        ? el("button", { class: "button small resetButton", onclick: resetToDefaults }, "Reset to defaults")
        : null;

    const moveHint = isMain ? null : el("p", { class: "hint layoutHint" }, [
        "To move this module, drag it on the ",
        el("a", { href: "#/layout", text: "Layout page" }),
        ".",
    ]);

    // Unlike el(), replaceChildren shows null as text, so leave out empty parts
    contentArea.replaceChildren(...[
        el("h2", { text: title }),
        el("p", { class: "subtitle", text: filePath }),
        moveHint,
        el("div", { class: "toolbar" }, [el("div", { class: "tabs" }, [formTab, jsonTab]), resetButton]),
        state.loadError
            ? el("div", { class: "banner error", text: `The file on disk isn't valid JSON, so only the JSON editor is available until it's fixed. ${state.loadError}` })
            : el("div", { class: "banner", text: liveNote }),
        body,
        saveBar,
    ].filter(Boolean));
    updateSaveBar();
}

// Redraws the page without jumping back to the top (after adding, moving or removing list items)
export function rerenderForm() {
    const scrollY = window.scrollY;
    renderEditor();
    window.scrollTo(0, scrollY);
}

function switchMode(mode_name) {
    if (mode_name === state.mode) return;
    if (mode_name === "json") {
        state.jsonText = JSON.stringify(state.data, null, 4);
    } else {
        let parsed;
        try {
            parsed = JSON.parse(state.jsonText);
        } catch (error) {
            showToast(`Fix the JSON first: ${error.message}`, "error");
            return;
        }
        if (kindOf(parsed) !== "object") {
            showToast("The config must be a JSON object { … }", "error");
            return;
        }
        state.data = parsed;
    }
    state.mode = mode_name;
    renderEditor();
}

async function save() {
    let payloadData;
    if (state.mode === "json") {
        try {
            payloadData = JSON.parse(state.jsonText);
        } catch (error) {
            showToast(`Can't save, the JSON has an error: ${error.message}`, "error");
            return;
        }
        if (kindOf(payloadData) !== "object") {
            showToast("The config must be a JSON object { … }", "error");
            return;
        }
    } else {
        payloadData = state.data;
    }

    const saveButton = document.getElementById("saveButton");
    saveButton.disabled = true;
    try {
        const payload = await api(`/api/config/${encodeURIComponent(state.view)}`, {
            method: "PUT",
            body: JSON.stringify(payloadData),
        });
        state.data = payload.data;
        state.savedText = JSON.stringify(payload.data, null, 4);
        state.jsonText = state.savedText;
        state.loadError = null;
        showToast(LIVE_MODULES.has(state.view) ? "Saved" : "Saved. Restart the mirror to see the changes.", "ok");
        await refreshSummary();
        rerenderForm();
    } catch (error) {
        showToast(error.message, "error");
        updateSaveBar();
    }
}

async function resetToDefaults() {
    const moduleName = state.view;
    if (!confirm(`Reset ${moduleName} to its default settings?\n\nThis erases everything you've set for it, including any login. It keeps its spot on the mirror and stays shown or hidden.`)) return;
    try {
        await api(`/api/reset/${encodeURIComponent(moduleName)}`, { method: "POST" });
        showToast(LIVE_MODULES.has(moduleName) ? `${moduleName} was reset` : `${moduleName} was reset. Restart the mirror to see the changes.`, "ok");
        await refreshSummary();
        if (state.view === moduleName) await openEditor(moduleName);
    } catch (error) {
        showToast(error.message, "error");
    }
}

function revert() {
    if (!confirm("Discard your unsaved changes?")) return;
    if (state.loadError) {
        openView(state.view);
        return;
    }
    state.data = JSON.parse(state.savedText);
    state.jsonText = state.savedText;
    rerenderForm();
}
