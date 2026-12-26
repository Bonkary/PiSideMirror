// Starts the site: hooks up the page's buttons and opens the page in the address bar.

import { contentArea, el } from "./dom.js";
import { initDrag } from "./drag.js";
import { initNavigation, openView, refreshSummary, viewFromHash } from "./navigation.js";
import { initRestartButton } from "./restart.js";
import { initUnsavedWarning } from "./unsaved.js";
import { initUpdateButton } from "./update.js";

initUnsavedWarning();
initNavigation();
initDrag();
initRestartButton();
initUpdateButton();

refreshSummary()
    .then(() => openView(viewFromHash()))
    .catch((error) => {
        contentArea.replaceChildren(el("div", { class: "banner error", text: `Couldn't reach the mirror: ${error.message}` }));
    });
