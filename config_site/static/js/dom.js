// Building page elements and the page's fixed parts.

export const contentArea = document.getElementById("content");
export const moduleNav = document.getElementById("moduleNav");
export const sidebar = document.getElementById("sidebar");

const toastBox = document.getElementById("toast");
let toastTimer = null;

// el("button", {class: "x", onclick: fn, text: "Hi"}, [children…])
export function el(tag_name, attrs = {}, children = []) {
    const node = document.createElement(tag_name);
    for (const [name, value] of Object.entries(attrs)) {
        if (value === undefined || value === null || value === false) continue;
        if (name === "class") node.className = value;
        else if (name === "text") node.textContent = value;
        else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
        else if (value === true) node.setAttribute(name, "");
        else node.setAttribute(name, value);
    }
    for (const child of [].concat(children)) {
        if (child === null || child === undefined || child === false) continue;
        node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
}

export function showToast(message_text, kind = "") {
    toastBox.textContent = message_text;
    toastBox.className = `toast show ${kind}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastBox.className = "toast"; }, 3200);
}
