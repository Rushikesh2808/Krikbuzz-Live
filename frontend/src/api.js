export const API_ORIGIN = (
    import.meta.env.VITE_API_URL ||
    (import.meta.env.DEV ? "http://127.0.0.1:8000" : window.location.origin)
).replace(/\/$/, "");

const matchPath = "/api/matches/demo";

export class ApiError extends Error {
    constructor(message, status) {
        super(message);
        this.status = status;
    }
}

export async function api(path, {
    method = "GET",
    body,
    token,
    timeout = 22000
} = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeout);

    try {
        const headers = { Accept: "application/json" };

        if (body !== undefined) headers["Content-Type"] = "application/json";
        if (token) headers.Authorization = `Bearer ${token}`;

        const response = await fetch(`${API_ORIGIN}${path}`, {
            method,
            headers,
            body: body === undefined ? undefined : JSON.stringify(body),
            signal: controller.signal
        });

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            const detail =
                typeof data.detail === "string"
                    ? data.detail
                    : Array.isArray(data.detail)
                        ? data.detail.map(error => error.msg).join("; ")
                        : `Request failed (${response.status})`;

            throw new ApiError(detail, response.status);
        }

        return data;
    } catch (error) {
        if (error.name === "AbortError") {
            throw new ApiError("Request timed out. Please try again.", 0);
        }

        if (error instanceof ApiError) throw error;

        throw new ApiError("Network unavailable. Please try again.", 0);
    } finally {
        clearTimeout(timer);
    }
}

export const matchApi = {
    matches: () => api("/api/matches"),
    scorecard: () => api(`${matchPath}/scorecard`),
    leaderboard: () => api(`${matchPath}/leaderboard`),
    chat: () => api(`${matchPath}/chat?limit=100`),
    summaries: () => api(`${matchPath}/summaries`),

    predictions: token =>
        api(`${matchPath}/predictions/me`, { token }),

    predict: (body, token) =>
        api(`${matchPath}/predictions`, {
            method: "POST", body, token
        }),

    sendChat: (text, token) =>
        api(`${matchPath}/chat`, {
            method: "POST", body: { text }, token, timeout: 45000
        }),

    ask: question =>
        api(`${matchPath}/ask`, {
            method: "POST", body: { question }, timeout: 45000
        }),

    simulate: token =>
        api(`${matchPath}/simulate`, {
            method: "POST", token
        }),

    login: body =>
        api("/api/auth/login", { method: "POST", body }),

    signup: body =>
        api("/api/auth/signup", { method: "POST", body }),

    me: token =>
        api("/api/auth/me", { token })
};

export function socketUrl(since) {
    const url = new URL(API_ORIGIN);

    url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
    url.pathname = "/ws";
    url.search = new URLSearchParams({
        matchId: "demo",
        since: String(since)
    }).toString();

    return url.toString();
}