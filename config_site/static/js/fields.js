// The Form tab: turning any config's JSON into inputs (text, numbers, switches, lists).

import { el } from "./dom.js";
import { rerenderForm } from "./editor.js";
import { FIELD_LABELS, HIDDEN_MODULE_PATHS, HIDDEN_PATHS, KNOWN_CHOICES, ON_OFF_CHOICES, SECRET_KEY_PATTERN, SECRET_PLACEHOLDER } from "./settings.js";
import { isAltPicker, renderAltPicker } from "./altPicker.js";
import { isLocked, renderLocked } from "./lockedFields.js";
import { state } from "./state.js";
import { updateSaveBar } from "./unsaved.js";
import { blankLike, humanize, kindOf } from "./utils.js";

export function renderForm() {
    const keys = Object.keys(state.data);
    if (!keys.length) {
        return el("p", { class: "muted", text: "This config is empty. Use the JSON tab to add settings." });
    }
    return renderObjectFields(state.data, "");
}

// path_prefix is the dotted path to this object ("" for the top level, null inside lists)
function renderObjectFields(target_object, path_prefix) {
    const group = el("div", { class: "group" });
    for (const key of Object.keys(target_object)) {
        const fieldPath = path_prefix === null ? null : (path_prefix ? `${path_prefix}.${key}` : key);
        if (isHidden(fieldPath)) continue;
        group.append(renderField(key, target_object[key], (new_value) => {
            target_object[key] = new_value;
            updateSaveBar();
        }, fieldPath));
    }
    if (!Object.keys(target_object).length) {
        group.append(el("p", { class: "muted", text: "(empty)" }));
    }
    return group;
}

function isHidden(field_path) {
    if (field_path === null) return false;
    if (state.view === "main") return HIDDEN_PATHS.main.includes(field_path);
    return HIDDEN_PATHS.module.includes(field_path) || (HIDDEN_MODULE_PATHS[state.view] || []).includes(field_path);
}

function renderField(key_name, value, on_change, field_path) {
    const kind = kindOf(value);
    const stacked = (kind === "object" || kind === "array") && !isLocked(field_path);
    const inputId = `field-${Math.random().toString(36).slice(2)}`;

    const labelText = FIELD_LABELS[field_path] || humanize(key_name);
    const labelNode = stacked
        ? el("div", { class: "fieldLabel", text: labelText })
        : el("label", { for: inputId, text: labelText });

    return el("div", { class: `field${stacked ? " stacked" : ""}` }, [
        labelNode,
        renderValue(value, key_name, on_change, inputId, field_path),
    ]);
}

function renderValue(value, key_name, on_change, input_id, field_path = null) {
    const kind = kindOf(value);

    if (isLocked(field_path)) return renderLocked(value);
    if (isAltPicker(field_path)) return renderAltPicker(value, on_change, input_id);
    if (kind === "object") return renderObjectFields(value, field_path);
    if (kind === "array") return renderList(value, key_name);

    if (kind === "boolean" && ON_OFF_CHOICES[field_path]) {
        const { on, off } = ON_OFF_CHOICES[field_path];
        const select = el("select", { id: input_id }, [
            el("option", { value: "on", text: on }),
            el("option", { value: "off", text: off }),
        ]);
        select.value = value ? "on" : "off";
        select.addEventListener("change", () => on_change(select.value === "on"));
        return select;
    }

    if (kind === "boolean") {
        const box = el("input", { type: "checkbox", id: input_id });
        box.checked = value;
        box.addEventListener("change", () => on_change(box.checked));
        return el("label", { class: "switch" }, [box, el("span")]);
    }

    if (kind === "number") {
        const input = el("input", { type: "number", id: input_id, step: Number.isInteger(value) ? "1" : "any" });
        input.value = String(value);
        input.addEventListener("input", () => {
            const parsed = Number(input.value);
            if (input.value.trim() !== "" && Number.isFinite(parsed)) on_change(parsed);
        });
        return input;
    }

    if (typeof key_name === "string" && SECRET_KEY_PATTERN.test(key_name)) {
        return renderSecret(value, on_change, input_id);
    }

    if (typeof key_name === "string" && KNOWN_CHOICES[key_name]) {
        const choices = KNOWN_CHOICES[key_name].includes(value)
            ? KNOWN_CHOICES[key_name]
            : [value, ...KNOWN_CHOICES[key_name]];
        const select = el("select", { id: input_id }, choices.map((choice) => el("option", { value: choice, text: choice })));
        select.value = value;
        select.addEventListener("change", () => on_change(select.value));
        return select;
    }

    // Strings (and null, which becomes a string once typed in)
    const input = el("input", { type: "text", id: input_id });
    input.value = value === null ? "" : value;
    if (value === null) input.placeholder = "(empty)";
    input.addEventListener("input", () => on_change(input.value));
    return input;
}

// Passwords and keys: the real value never reaches the browser, so blank means "keep it"
function renderSecret(value, on_change, input_id) {
    const hasSaved = value === SECRET_PLACEHOLDER;
    const input = el("input", {
        type: "password",
        id: input_id,
        autocomplete: "new-password",
        placeholder: hasSaved ? "Saved — type to replace" : "",
    });
    if (!hasSaved) input.value = value;
    input.addEventListener("input", () => {
        on_change(input.value === "" && hasSaved ? SECRET_PLACEHOLDER : input.value);
    });
    return el("div", {}, [
        input,
        el("div", { class: "hint", text: hasSaved ? "Hidden for safety. Leave blank to keep the current value." : "Stored on the mirror; never shown again after saving." }),
    ]);
}

function renderList(items, key_name) {
    const list = el("div", { class: "list" });

    items.forEach((item, index) => {
        const moveUp = el("button", {
            class: "iconButton", title: "Move up", disabled: index === 0,
            onclick: () => { [items[index - 1], items[index]] = [items[index], items[index - 1]]; rerenderForm(); },
        }, "↑");
        const moveDown = el("button", {
            class: "iconButton", title: "Move down", disabled: index === items.length - 1,
            onclick: () => { [items[index + 1], items[index]] = [items[index], items[index + 1]]; rerenderForm(); },
        }, "↓");
        const remove = el("button", {
            class: "iconButton remove", title: "Remove",
            onclick: () => { items.splice(index, 1); rerenderForm(); },
        }, "✕");

        const valueNode = renderValue(item, null, (new_value) => {
            items[index] = new_value;
            updateSaveBar();
        });
        list.append(el("div", { class: "listItem" }, [el("div", { class: "listValue" }, valueNode), moveUp, moveDown, remove]));
    });

    // One add button per kind of item already in the list (e.g. Stocks mixes plain symbols and {symbol, name})
    const templates = new Map();
    for (const item of items) {
        const kind = kindOf(item);
        if (!templates.has(kind)) templates.set(kind, item);
    }
    if (!templates.size) templates.set("string", "");

    // "symbols" -> "symbol"; keys that aren't plurals (like "anytime") just say "item"
    const keyLabel = humanize(key_name).toLowerCase();
    const singular = /[^s]s$/.test(keyLabel) ? keyLabel.slice(0, -1) : "item";
    const labels = { string: singular, number: "number", boolean: "on/off", object: `${singular} with details`, array: "list" };
    const actions = el("div", { class: "listActions" }, [...templates.entries()].map(([kind, template]) =>
        el("button", {
            class: "button small",
            onclick: () => { items.push(blankLike(template)); rerenderForm(); },
        }, templates.size > 1 ? `+ Add ${labels[kind] || kind}` : `+ Add ${singular}`)
    ));

    if (!items.length) list.append(el("p", { class: "muted", text: "Nothing here yet." }));
    list.append(actions);
    return list;
}
