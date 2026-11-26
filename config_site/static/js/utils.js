// Small helpers for text and JSON values.

// "secondsPerPage" -> "Seconds per page"
export function humanize(key_name) {
    if (typeof key_name !== "string") return "";
    const spaced = key_name
        .replace(/[_-]+/g, " ")
        .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
        .toLowerCase();
    return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

// ["A", "B", "C"] -> "A, B and C"
export function namesList(names) {
    if (names.length <= 1) return names.join("");
    return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

export function kindOf(value) {
    if (value === null) return "null";
    if (Array.isArray(value)) return "array";
    return typeof value;
}

// An empty value with the same shape, used when adding a list item
export function blankLike(value) {
    switch (kindOf(value)) {
        case "string": return "";
        case "number": return 0;
        case "boolean": return false;
        case "array": return [];
        case "object": {
            const blank = {};
            for (const [key, item] of Object.entries(value)) blank[key] = blankLike(item);
            return blank;
        }
        default: return "";
    }
}
