// The rules for dropping a module on the grid: plain move, swap, shift, or overlap.
// No page code here, just working out where everything ends up.

import { cellsOf, spanOf, wantedSize } from "./grid.js";
import { state } from "./state.js";

// Where a module lands if dropped with the pointer over hovered_cell.
// grab_offset is which of the module's cells was grabbed, so wide modules stay under the pointer.
// Returns {span, unchanged, swapWith, overlaps, shifts}.
export function placementFor(module, hovered_cell, grab_offset) {
    const { rows, columns } = state.summary.grid;
    const size = wantedSize(module);
    const row = Math.min(Math.max(hovered_cell.row - grab_offset.row, 0), rows - size.rows);
    const column = Math.min(Math.max(hovered_cell.column - grab_offset.column, 0), columns - size.columns);
    const span = { row, column, rowSpan: size.rows, columnSpan: size.columns };

    const current = spanOf(module.position, module.size);
    const unchanged = Boolean(current && current.row === row && current.column === column);
    const targetCells = new Set(cellsOf(span));

    // Dropping exactly onto a shown module of the same size swaps the two
    let swapWith = null;
    if (current && !current.trimmed && !unchanged) {
        swapWith = state.summary.modules.find((other) => {
            if (other.name === module.name || other.visible === false) return false;
            const otherSpan = spanOf(other.position, other.size);
            return otherSpan && !otherSpan.trimmed && otherSpan.row === row && otherSpan.column === column
                && otherSpan.rowSpan === span.rowSpan && otherSpan.columnSpan === span.columnSpan;
        }) || null;
    }

    // Overlap only matters for a module that's shown
    let overlaps = [];
    if (module.visible !== false) {
        overlaps = state.summary.modules.filter((other) => {
            if (other.name === module.name || other === swapWith || other.visible === false) return false;
            const otherSpan = spanOf(other.position, other.size);
            return otherSpan && cellsOf(otherSpan).some((cell) => targetCells.has(cell));
        });
    }

    // Not a swap but something is in the way: try shifting modules up or down to make room
    let shifts = [];
    if (!swapWith && overlaps.length && current && !current.trimmed && !unchanged) {
        const plan = shiftPlan(module, current, span);
        if (plan) {
            shifts = plan;
            overlaps = [];
        }
    }

    return { span, unchanged, swapWith, overlaps, shifts };
}

// Moving a module up or down within its own columns. The modules between where it was and
// where it's going slide the other way by its height, filling the space it left.
// Returns [{module, span}] for the modules that move, or null if that can't be done cleanly.
function shiftPlan(module, current, target) {
    if (target.column !== current.column || target.row === current.row) return null;

    const height = current.rowSpan;
    const firstColumn = current.column;
    const endColumn = current.column + current.columnSpan;
    const movingUp = target.row < current.row;
    // Rows the other modules move out of: above the old spot when moving up, below it when moving down
    const bandStart = movingUp ? target.row : current.row + height;
    const bandEnd = movingUp ? current.row : target.row + height;
    const delta = movingUp ? height : -height;

    const shownOthers = state.summary.modules.filter((other) => other.name !== module.name && other.visible !== false);
    const shifts = [];
    for (const other of shownOthers) {
        const span = spanOf(other.position, other.size);
        if (!span) continue;
        const rowsTouch = span.row < bandEnd && span.row + span.rowSpan > bandStart;
        const columnsTouch = span.column < endColumn && span.column + span.columnSpan > firstColumn;
        if (!rowsTouch || !columnsTouch) continue;

        // It has to sit wholly inside the band, or shifting would cut it in half
        const insideRows = span.row >= bandStart && span.row + span.rowSpan <= bandEnd;
        const insideColumns = span.column >= firstColumn && span.column + span.columnSpan <= endColumn;
        if (!insideRows || !insideColumns || span.trimmed) return null;

        shifts.push({ module: other, span: { ...span, row: span.row + delta } });
    }
    if (!shifts.length) return null;

    // Make sure nothing that moves lands on a module that stays put
    const finalSpans = new Map();
    for (const other of shownOthers) {
        const span = spanOf(other.position, other.size);
        if (span) finalSpans.set(other.name, span);
    }
    for (const shift of shifts) finalSpans.set(shift.module.name, shift.span);
    finalSpans.set(module.name, target);

    const movedNames = new Set([module.name, ...shifts.map((shift) => shift.module.name)]);
    for (const name of movedNames) {
        const movedCells = new Set(cellsOf(finalSpans.get(name)));
        for (const [otherName, otherSpan] of finalSpans) {
            if (otherName === name) continue;
            if (cellsOf(otherSpan).some((cell) => movedCells.has(cell))) return null;
        }
    }
    return shifts;
}

export function shiftDirection(placement) {
    const first = placement.shifts[0];
    return first && first.span.row > first.module.position.row ? "down" : "up";
}

// The position changes to send to the server for a placement
export function movesFor(module, placement) {
    const moves = [{ name: module.name, row: placement.span.row, column: placement.span.column }];
    const current = spanOf(module.position, module.size);
    if (placement.swapWith && current) {
        moves.push({ name: placement.swapWith.name, row: current.row, column: current.column });
    }
    for (const shift of placement.shifts) {
        moves.push({ name: shift.module.name, row: shift.span.row, column: shift.span.column });
    }
    return moves;
}
