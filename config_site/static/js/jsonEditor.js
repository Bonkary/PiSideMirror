// The JSON tab: editing a config as raw text, checked as you type.

import { el } from "./dom.js";
import { state } from "./state.js";
import { updateSaveBar } from "./unsaved.js";
import { kindOf } from "./utils.js";

export function renderJsonEditor() {
    const status = el("div", { class: "jsonStatus" });
    const editor = el("textarea", { class: "jsonEditor", spellcheck: "false" });
    editor.value = state.jsonText;

    const validate = () => {
        try {
            const parsed = JSON.parse(editor.value);
            if (kindOf(parsed) !== "object") throw new Error("The config must be a JSON object { … }");
            editor.classList.remove("invalid");
            status.className = "jsonStatus";
            status.textContent = "Valid JSON";
        } catch (error) {
            editor.classList.add("invalid");
            status.className = "jsonStatus invalid";
            status.textContent = error.message;
        }
    };

    editor.addEventListener("input", () => {
        state.jsonText = editor.value;
        validate();
        updateSaveBar();
    });
    editor.addEventListener("keydown", (event) => {
        // Tab indents instead of leaving the box
        if (event.key === "Tab" && !event.shiftKey) {
            event.preventDefault();
            editor.setRangeText("    ", editor.selectionStart, editor.selectionEnd, "end");
            editor.dispatchEvent(new Event("input"));
        }
    });

    validate();
    return el("div", {}, [editor, status]);
}
