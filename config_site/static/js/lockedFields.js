// Read-only (locked) settings: shown as text with a note, never as inputs.

import { el } from "./dom.js";
import { LOCKED_LABELS, LOCKED_PATHS } from "./settings.js";
import { state } from "./state.js";
import { kindOf } from "./utils.js";

export function isLocked(field_path) {
    if (field_path === null || field_path === undefined) return false;
    const paths = state.view === "main" ? LOCKED_PATHS.main : LOCKED_PATHS.module;
    return paths.includes(field_path);
}

function lockedHint() {
    return state.view === "main"
        ? "Can't be changed here."
        : "Set by the module's developer and can't be changed here.";
}

export function renderLocked(value, field_path) {
    let text;
    if (LOCKED_LABELS[field_path]) text = LOCKED_LABELS[field_path](value);
    else if (kindOf(value) === "boolean") text = value ? "On" : "Off";
    else if (kindOf(value) === "object" || kindOf(value) === "array") text = JSON.stringify(value);
    else text = String(value);
    return el("div", {}, [
        el("div", { class: "readOnlyValue", text }),
        el("div", { class: "hint", text: lockedHint() }),
    ]);
}
