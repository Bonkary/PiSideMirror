// The Layout page: the whole mirror grid, plus hidden and unplaced modules.

import { paintModule } from "./colors.js";
import { contentArea, el } from "./dom.js";
import { attachLayoutFrame, makeDraggable, openUnlessDragged } from "./drag.js";
import { buildGrid, sizeText, spanOf } from "./grid.js";
import { state } from "./state.js";

export function renderLayout() {
    const blocks = [];
    const hidden = [];
    const unplaced = [];

    for (const module of state.summary.modules) {
        const span = spanOf(module.position, module.size);
        if (!span) unplaced.push(module);
        else if (module.visible === false) hidden.push(module);
        else blocks.push({
            label: module.error ? `${module.name} ⚠` : module.name,
            detail: `${sizeText(span)}${span.trimmed ? " (trimmed)" : ""}`,
            title: module.error || `${span.rowSpan} row(s) tall, ${span.columnSpan} column(s) wide`,
            span,
            onclick: () => openUnlessDragged(module.name),
            setup: (node) => {
                paintModule(node, module.name);
                makeDraggable(node, module);
            },
        });
    }

    const { frame, conflictCount } = buildGrid(blocks);
    attachLayoutFrame(frame);

    const notes = el("div", { class: "layoutNotes" }, [
        el("p", { text: "Drag a module to move it, or tap it to edit its settings." }),
        el("ul", {}, [
            el("li", { text: "Size is rows tall × columns wide, and is set by each module's developer." }),
            el("li", { text: "Drop a module on another one of the same size to swap them." }),
            el("li", { text: "Drop it on different-sized modules above or below and they shift to make room, filling the spot it left." }),
            el("li", { text: "A red outline means two shown modules cover the same spot." }),
            el("li", { text: "Most changes show up after the mirror restarts. Compliments updates its text by itself, but a new position or size still needs a restart." }),
        ]),
        conflictCount ? el("div", { class: "banner error", text: `${conflictCount} spot(s) are covered by more than one shown module.` }) : null,
        hidden.length ? el("div", {}, [
            el("p", { class: "muted", text: "Hidden (visible is off). Drag onto the grid to move:" }),
            el("div", { class: "listActions" }, hidden.map(moduleChip)),
        ]) : null,
        unplaced.length ? el("div", {}, [
            el("p", { class: "muted", text: "Not placed on the grid. Drag onto the grid to place:" }),
            el("div", { class: "listActions" }, unplaced.map(moduleChip)),
        ]) : null,
    ]);

    contentArea.replaceChildren(
        el("h2", { text: "Layout" }),
        el("p", { class: "subtitle", text: "Where each module sits on the mirror and how much space it takes (portrait view)." }),
        el("div", { class: "layoutWrap" }, [frame, notes]),
    );
}

function moduleChip(module) {
    const chip = el("button", {
        class: `chip${module.visible === false ? " off" : ""}`,
        onclick: () => openUnlessDragged(module.name),
        title: module.error || "",
    }, [el("span", { class: "chipDot" }), module.error ? `${module.name} ⚠` : module.name]);
    paintModule(chip, module.name);
    makeDraggable(chip, module);
    return chip;
}
