// Dragging modules around the Layout page with a mouse or a finger, and saving the drop.

import { api } from "./api.js";
import { movesFor, placementFor, shiftDirection } from "./arrange.js";
import { paintModule } from "./colors.js";
import { el, showToast } from "./dom.js";
import { placeOnGrid, spanOf } from "./grid.js";
import { renderLayout } from "./layout.js";
import { navigate, refreshSummary, renderNav } from "./navigation.js";
import { state } from "./state.js";
import { namesList } from "./utils.js";

const DRAG_THRESHOLD_PX = 6;

let layoutFrame = null;
let dragState = null;
let suppressClick = false;

// The Layout page's grid, which drops land on
export function attachLayoutFrame(frame) {
    layoutFrame = frame;
}

// A tap opens the module's editor, but not the click that ends a drag
export function openUnlessDragged(module_name) {
    if (!suppressClick) navigate(module_name);
}

export function makeDraggable(node, module) {
    node.classList.add("draggable");
    node.addEventListener("pointerdown", (event) => {
        if (event.button !== 0 || dragState) return;
        dragState = {
            module,
            node,
            pointerId: event.pointerId,
            startX: event.clientX,
            startY: event.clientY,
            active: false,
            grabOffset: { row: 0, column: 0 },
            ghost: null,
            preview: null,
            shiftPreviews: [],
            target: null,
        };
    });
}

// The cell under the pointer. Anywhere inside the grid counts, including the gaps between
// cells (where the middle of a full-width module sits), by picking the nearest cell.
function cellAt(x_position, y_position) {
    if (!layoutFrame) return null;
    const frameRect = layoutFrame.getBoundingClientRect();
    const insideFrame = x_position >= frameRect.left && x_position <= frameRect.right
        && y_position >= frameRect.top && y_position <= frameRect.bottom;
    if (!insideFrame) return null;

    let nearest = null;
    let nearestDistance = Infinity;
    for (const cell of layoutFrame.querySelectorAll(".cell")) {
        const rect = cell.getBoundingClientRect();
        // Distance from the point to the cell's edge (0 when the point is inside it)
        const dx = Math.max(rect.left - x_position, 0, x_position - rect.right);
        const dy = Math.max(rect.top - y_position, 0, y_position - rect.bottom);
        const distance = Math.hypot(dx, dy);
        if (distance < nearestDistance) {
            nearestDistance = distance;
            nearest = { row: Number(cell.dataset.row), column: Number(cell.dataset.column) };
        }
    }
    return nearest;
}

// The pointer has moved far enough: lift the module and show a copy following the pointer
function startDrag() {
    const drag = dragState;
    drag.active = true;

    // Keep the module under the finger where it was grabbed (e.g. the right half of a wide module)
    const span = spanOf(drag.module.position, drag.module.size);
    const grabbedCell = cellAt(drag.startX, drag.startY);
    if (span && grabbedCell && drag.node.classList.contains("block")) {
        drag.grabOffset = {
            row: Math.max(0, grabbedCell.row - span.row),
            column: Math.max(0, grabbedCell.column - span.column),
        };
    }

    const rect = drag.node.getBoundingClientRect();
    drag.pointerOffsetX = drag.startX - rect.left;
    drag.pointerOffsetY = drag.startY - rect.top;
    drag.ghost = drag.node.cloneNode(true);
    drag.ghost.classList.add("dragGhost");
    drag.ghost.style.width = `${rect.width}px`;
    drag.ghost.style.height = `${rect.height}px`;
    document.body.append(drag.ghost);
    drag.node.classList.add("dragSource");
    document.body.classList.add("dragging");
}

// ----- preview of the drop -----

function showDropPreview(placement) {
    const drag = dragState;
    if (!drag.preview) {
        drag.preview = el("div", { class: "dropPreview" });
        paintModule(drag.preview, drag.module.name);
        layoutFrame.append(drag.preview);
    }
    const { span, swapWith, overlaps, unchanged, shifts } = placement;
    const direction = shifts.length ? shiftDirection(placement) : "";
    placeOnGrid(drag.preview, span);
    drag.preview.classList.toggle("conflict", overlaps.length > 0);
    drag.preview.textContent = unchanged ? ""
        : swapWith ? `Swap with ${swapWith.name}`
        : shifts.length ? `Insert here, shift ${direction}`
        : overlaps.length ? `Overlaps ${overlaps.map((other) => other.name).join(", ")}`
        : "Move here";
    drag.preview.hidden = false;

    // Outline where each shifted module will end up
    clearShiftPreviews();
    drag.shiftPreviews = shifts.map((shift) => {
        const node = el("div", { class: "shiftPreview", text: `${shift.module.name} ${direction === "down" ? "↓" : "↑"}` });
        placeOnGrid(node, shift.span);
        paintModule(node, shift.module.name);
        layoutFrame.append(node);
        return node;
    });
}

function hideDropPreview() {
    if (dragState.preview) dragState.preview.hidden = true;
    clearShiftPreviews();
}

function clearShiftPreviews() {
    if (!dragState) return;
    for (const node of dragState.shiftPreviews) node.remove();
    dragState.shiftPreviews = [];
}

function endDrag() {
    if (!dragState) return;
    clearShiftPreviews();
    const drag = dragState;
    dragState = null;
    document.body.classList.remove("dragging");
    if (!drag.active) return;
    drag.ghost.remove();
    if (drag.preview) drag.preview.remove();
    drag.node.classList.remove("dragSource");
}

// ----- saving the drop -----

async function dropModule(module, placement) {
    try {
        state.summary = await api("/api/positions", {
            method: "POST",
            body: JSON.stringify({ moves: movesFor(module, placement) }),
        });
        let message = placement.swapWith
            ? `Swapped ${module.name} and ${placement.swapWith.name}. Restart the mirror to see it.`
            : placement.shifts.length
                ? `Moved ${module.name}; ${namesList(placement.shifts.map((shift) => shift.module.name))} shifted ${shiftDirection(placement)}. Restart the mirror to see it.`
                : `Moved ${module.name}. Restart the mirror to see it.`;
        if (placement.overlaps.length) {
            message += ` It now overlaps ${placement.overlaps.map((other) => other.name).join(", ")}.`;
        }
        showToast(message, placement.overlaps.length ? "error" : "ok");
    } catch (error) {
        showToast(error.message, "error");
        await refreshSummary();
    }
    if (state.view === "layout") {
        renderNav();
        renderLayout();
    }
}

// ----- pointer events -----

export function initDrag() {
    window.addEventListener("pointermove", (event) => {
        const drag = dragState;
        if (!drag || event.pointerId !== drag.pointerId) return;

        if (!drag.active) {
            const distance = Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY);
            if (distance < DRAG_THRESHOLD_PX) return;
            startDrag();
        }
        event.preventDefault();

        drag.ghost.style.left = `${event.clientX - drag.pointerOffsetX}px`;
        drag.ghost.style.top = `${event.clientY - drag.pointerOffsetY}px`;

        const hovered = cellAt(event.clientX, event.clientY);
        if (!hovered) {
            drag.target = null;
            hideDropPreview();
            return;
        }
        drag.target = placementFor(drag.module, hovered, drag.grabOffset);
        showDropPreview(drag.target);
    }, { passive: false });

    window.addEventListener("pointerup", (event) => {
        const drag = dragState;
        if (!drag || event.pointerId !== drag.pointerId) return;
        const wasDrag = drag.active;
        const target = drag.target;
        endDrag();
        if (!wasDrag) return;

        // The click that follows this pointerup shouldn't open the editor
        suppressClick = true;
        setTimeout(() => { suppressClick = false; }, 0);
        if (target && !target.unchanged) dropModule(drag.module, target);
    });

    window.addEventListener("pointercancel", endDrag);
    window.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && dragState) endDrag();
    });
}
