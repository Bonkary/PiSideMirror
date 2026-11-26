// A color for each module, so the Layout page shows at a glance how much space each one takes.

import { state } from "./state.js";

// Easy to tell apart on the dark background
const PALETTE = [
    "#4fa3ff", // blue
    "#f59e0b", // amber
    "#34d399", // green
    "#f472b6", // pink
    "#a78bfa", // violet
    "#f87171", // red
    "#22d3ee", // cyan
    "#a3e635", // lime
    "#fb923c", // orange
    "#e879f9", // magenta
];

const PANEL_RGB = [20, 24, 29]; // --panel in style.css

// Colors go by the module's place in the (alphabetical) module list, so no two modules share one
export function moduleColor(module_name) {
    const index = state.summary.modules.findIndex((module) => module.name === module_name);
    return PALETTE[(index < 0 ? 0 : index) % PALETTE.length];
}

// A dark tint of the color for filling a block, slightly see-through so overlaps still show
export function moduleFill(module_name, strength = 0.28) {
    const hex = moduleColor(module_name).slice(1);
    const rgb = [0, 2, 4].map((offset) => parseInt(hex.slice(offset, offset + 2), 16));
    const mixed = rgb.map((channel, i) => Math.round(channel * strength + PANEL_RGB[i] * (1 - strength)));
    return `rgba(${mixed.join(", ")}, 0.88)`;
}

// Colors an element (block, chip, preview) for a module through CSS variables
export function paintModule(node, module_name) {
    node.style.setProperty("--moduleColor", moduleColor(module_name));
    node.style.setProperty("--moduleFill", moduleFill(module_name));
    node.classList.add("colored");
}
