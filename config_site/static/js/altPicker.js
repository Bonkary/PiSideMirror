// Choosing which version of a module to show, from the alts its developer provides.

import { el } from "./dom.js";
import { state } from "./state.js";

// selectedAlt on a module that lists alts gets a dropdown instead of a text box
export function isAltPicker(field_path) {
    return state.view !== "main" && field_path === "selectedAlt" && Array.isArray(state.data.alts);
}

export function renderAltPicker(value, on_change, input_id) {
    const alts = state.data.alts.filter((alt) => typeof alt === "string" && alt);
    const options = [
        el("option", { value: "", text: `Standard (${state.view})` }),
        ...alts.map((alt) => el("option", { value: alt, text: alt })),
    ];
    // Keep showing a value that isn't in the list rather than silently changing it
    if (value && !alts.includes(value)) {
        options.push(el("option", { value, text: `${value} (not available)` }));
    }

    const select = el("select", { id: input_id }, options);
    select.value = value || "";
    select.addEventListener("change", () => on_change(select.value || null));

    return el("div", {}, [
        select,
        el("div", { class: "hint", text: "Other versions of this module from its developer. Restart the mirror to switch." }),
    ]);
}
