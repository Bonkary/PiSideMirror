// The mirror's grid: where modules sit, what they cover, and drawing it.

import { el } from "./dom.js";
import { state } from "./state.js";

// Where a module sits and how far it reaches, trimmed to the grid (null if it isn't on the grid)
export function spanOf(position, size) {
    const { rows, columns } = state.summary.grid;
    const row = position && Number.isInteger(position.row) ? position.row : -1;
    const column = position && Number.isInteger(position.column) ? position.column : -1;
    if (row < 0 || row >= rows || column < 0 || column >= columns) return null;

    const wantRows = size && Number.isInteger(size.rows) && size.rows >= 1 ? size.rows : 1;
    const wantColumns = size && Number.isInteger(size.columns) && size.columns >= 1 ? size.columns : 1;
    const rowSpan = Math.min(wantRows, rows - row);
    const columnSpan = Math.min(wantColumns, columns - column);
    return { row, column, rowSpan, columnSpan, trimmed: rowSpan < wantRows || columnSpan < wantColumns };
}

// The size a module will have once placed, limited to the grid
export function wantedSize(module) {
    const { rows, columns } = state.summary.grid;
    const size = module.size || {};
    const wantRows = Number.isInteger(size.rows) && size.rows >= 1 ? size.rows : 1;
    const wantColumns = Number.isInteger(size.columns) && size.columns >= 1 ? size.columns : 1;
    return { rows: Math.min(wantRows, rows), columns: Math.min(wantColumns, columns) };
}

// Every "row,column" a span covers
export function cellsOf(span) {
    const cells = [];
    for (let r = span.row; r < span.row + span.rowSpan; r++) {
        for (let c = span.column; c < span.column + span.columnSpan; c++) cells.push(`${r},${c}`);
    }
    return cells;
}

export function sizeText(span) {
    return `${span.rowSpan} × ${span.columnSpan}`;
}

// Puts an element over the cells a span covers
export function placeOnGrid(node, span) {
    node.style.gridRow = `${span.row + 1} / span ${span.rowSpan}`;
    node.style.gridColumn = `${span.column + 1} / span ${span.columnSpan}`;
}

// Draws the mirror grid with blocks laid over it.
// Each block: {label, detail, title, span, className, onclick, setup(node)}
export function buildGrid(blocks) {
    const { rows, columns } = state.summary.grid;
    const frame = el("div", { class: "mirrorFrame" });
    frame.style.gridTemplateColumns = `repeat(${columns}, 1fr)`;
    frame.style.gridTemplateRows = `repeat(${rows}, 1fr)`;

    const coverage = new Map();
    for (const block of blocks) {
        for (const cell of cellsOf(block.span)) coverage.set(cell, (coverage.get(cell) || 0) + 1);
    }

    let conflictCount = 0;
    for (let row = 0; row < rows; row++) {
        for (let column = 0; column < columns; column++) {
            const conflict = (coverage.get(`${row},${column}`) || 0) > 1;
            if (conflict) conflictCount++;
            const cell = el("div", {
                class: `cell${conflict ? " conflict" : ""}`,
                title: conflict ? "More than one shown module covers this spot" : "",
            }, el("div", { class: "coords", text: `ROW ${row} · COL ${column}` }));
            placeOnGrid(cell, { row, column, rowSpan: 1, columnSpan: 1 });
            // Lets a drag find the cell under the pointer
            cell.dataset.row = String(row);
            cell.dataset.column = String(column);
            frame.append(cell);
        }
    }

    for (const block of blocks) {
        const node = el(block.onclick ? "button" : "div", {
            class: `block ${block.className || ""}`,
            onclick: block.onclick,
            title: block.title || "",
        }, [
            el("span", { class: "blockName", text: block.label }),
            block.detail ? el("span", { class: "blockDetail", text: block.detail }) : null,
        ]);
        placeOnGrid(node, block.span);
        if (block.setup) block.setup(node);
        frame.append(node);
    }

    return { frame, conflictCount };
}
