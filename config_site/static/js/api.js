// Talking to server.py.

// Sends a request and returns the JSON reply, throwing an Error with the server's message on failure
export async function api(url_path, options = {}) {
    const response = await fetch(url_path, {
        headers: { "Content-Type": "application/json" },
        cache: "no-store",
        ...options,
    });
    let payload = null;
    try { payload = await response.json(); } catch { /* empty body */ }
    if (!response.ok) {
        throw new Error((payload && payload.error) || `Request failed (${response.status})`);
    }
    return payload;
}
