// Moving between pages (Layout, Main settings, each module) and the sidebar.

import { api } from "./api.js";
import { contentArea, el, moduleNav, sidebar } from "./dom.js";
import { openEditor } from "./editor.js";
import { renderLayout } from "./layout.js";
import { state } from "./state.js";
import { isDirty } from "./unsaved.js";

function hashFor(view_name) {
    if (view_name === "layout") return "#/layout";
    if (view_name === "main") return "#/main";
    return `#/module/${encodeURIComponent(view_name)}`;
}

export function viewFromHash() {
    const hash = location.hash;
    if (hash === "#/main") return "main";
    if (hash.startsWith("#/module/")) return decodeURIComponent(hash.slice("#/module/".length));
    return "layout";
}

// Changes the address; the hashchange listener then opens the page
export function navigate(view_name) {
    sidebar.classList.remove("open");
    if (location.hash === hashFor(view_name)) return;
    location.hash = hashFor(view_name);
}

export function renderNav() {
    for (const button of sidebar.querySelectorAll(".navItem[data-view]")) {
        button.classList.toggle("active", button.dataset.view === state.view);
    }

    moduleNav.replaceChildren(...state.summary.modules.map((module) => {
        let dotClass = "dot";
        let dotTitle = "Shown on the mirror";
        if (module.error) { dotClass += " broken"; dotTitle = "config.json has an error"; }
        else if (module.visible === false) { dotClass += " hidden"; dotTitle = "Hidden"; }

        return el("button", {
            class: `navItem${state.view === module.name ? " active" : ""}`,
            onclick: () => navigate(module.name),
        }, [
            el("span", { class: "navIcon", text: "◧" }),
            module.name,
            el("span", { class: dotClass, title: dotTitle }),
        ]);
    }));
}

export async function refreshSummary() {
    state.summary = await api("/api/summary");
    renderNav();
}

export async function openView(view_name) {
    state.view = view_name;
    renderNav();

    if (view_name === "layout") {
        await refreshSummary();
        renderLayout();
        return;
    }

    const knownModule = state.summary.modules.some((module) => module.name === view_name);
    if (view_name !== "main" && !knownModule) {
        contentArea.replaceChildren(el("p", { class: "muted", text: `There is no module called ${view_name}.` }));
        return;
    }
    await openEditor(view_name);
}

export function initNavigation() {
    window.addEventListener("hashchange", (event) => {
        if (isDirty() && !confirm("You have unsaved changes. Leave without saving?")) {
            // replaceState doesn't fire another hashchange, so this just puts the address back
            history.replaceState(null, "", new URL(event.oldURL).hash || "#/layout");
            return;
        }
        openView(viewFromHash());
    });

    document.getElementById("menuButton").addEventListener("click", () => sidebar.classList.toggle("open"));
    for (const button of sidebar.querySelectorAll(".navItem[data-view]")) {
        button.addEventListener("click", () => navigate(button.dataset.view));
    }
}
