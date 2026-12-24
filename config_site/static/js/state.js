// What the page is showing right now, shared by every part of the site.

export const state = {
    summary: null,     // /api/summary: every module's position, size and visibility, plus the grid size
    view: null,        // "layout", "main" or a module name
    data: null,        // working copy of the open config
    savedText: "",     // JSON of what is on disk, to spot unsaved changes
    mode: "form",      // "form" or "json"
    jsonText: "",
    loadError: null,
    canReset: false,   // whether the open module has default settings to go back to
};
