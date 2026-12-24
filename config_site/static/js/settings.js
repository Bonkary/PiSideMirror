// Fixed rules about which settings get special treatment in the editor.

// Must match server.py: secrets arrive as this placeholder and saving it back keeps the stored value
export const SECRET_PLACEHOLDER = "••••••••";
export const SECRET_KEY_PATTERN = /password|secret|token|api_?key/i;

// Fields that only make sense with a fixed set of values
export const KNOWN_CHOICES = {
    units: ["imperial", "metric"],
    sign: [
        "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
        "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
    ],
};

// Settings shown read-only, by path. The server ignores changes to them too.
export const LOCKED_PATHS = {
    main: ["settings.screenResolution"],
    module: ["name", "size", "alts", "appliedAlt"],
};

// Settings left out of the Form tab entirely (still in the file and the JSON tab)
export const HIDDEN_PATHS = {
    main: [],
    // position is changed on the Layout page; size and alts are set by the developer;
    // appliedAlt is the mirror's note of which alt its config came from
    module: ["position", "size", "alts", "appliedAlt"],
};

// The same, for settings of one module only
export const HIDDEN_MODULE_PATHS = {
    SettingsQR: ["port"],
};

// On/off settings that read better as a choice between two names, by path
export const ON_OFF_CHOICES = {
    "settings.portrait": { on: "Portrait", off: "Landscape" },
};

// Field labels that read better than the key name
export const FIELD_LABELS = {
    "settings.portrait": "Orientation",
    "settings.flipped": "Flip upside down",
    "selectedAlt": "Version",
    "use24Hour": "24-hour time",
    "sign": "Zodiac sign",
};

// Modules that pick up config changes without restarting the mirror
export const LIVE_MODULES = new Set(["Compliments"]);
