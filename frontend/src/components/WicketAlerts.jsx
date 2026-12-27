import { useEffect, useState } from "react";
import { Bell, BellOff } from "lucide-react";
import { api } from "../api";

function supported() {
    return window.isSecureContext && "serviceWorker" in navigator &&
        "PushManager" in window && "Notification" in window;
}

function applicationServerKey(key) {
    const base64 = key.replace(/-/g, "+").replace(/_/g, "/");
    return Uint8Array.from(atob(base64 + "=".repeat((4 - base64.length % 4) % 4)),
        ch => ch.charCodeAt(0));
}

async function registration() {
    await navigator.serviceWorker.register("/push-sw.js");
    const ready = navigator.serviceWorker.ready;
    let timer;
    try {
        return await Promise.race([ready, new Promise((_, reject) => {
            timer = setTimeout(() => reject(new Error("Notification setup timed out.")), 8000);
        })]);
    } finally {
        clearTimeout(timer);
    }
}

export default function WicketAlerts({ token }) {
    const [enabled, setEnabled] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");

    useEffect(() => {
        if (!supported()) return;
        let alive = true;
        navigator.serviceWorker.getRegistration("/").then(async reg => {
            const sub = await reg?.pushManager.getSubscription();
            if (alive) setEnabled(Boolean(sub));
        }).catch(() => {});
        return () => { alive = false; };
    }, []);

    async function toggle() {
        if (busy) return;
        setBusy(true);
        setError("");
        let fresh;
        try {
            if (!enabled) {
                if (!token) throw new Error("Log in to enable wicket alerts.");
                const permission = await Notification.requestPermission();
                if (permission !== "granted") throw new Error("Notification permission was not granted.");
                const { publicKey } = await api("/api/notifications/public-key");
                const reg = await registration();
                let sub = await reg.pushManager.getSubscription();
                if (!sub) {
                    sub = await reg.pushManager.subscribe({
                        userVisibleOnly: true,
                        applicationServerKey: applicationServerKey(publicKey)
                    });
                    fresh = sub;
                }
                await api("/api/notifications/subscribe", {
                    method: "POST", body: sub.toJSON(), token
                });
                fresh = undefined;
                setEnabled(true);
            } else {
                const reg = await navigator.serviceWorker.getRegistration("/");
                const sub = await reg?.pushManager.getSubscription();
                if (sub) {
                    // Unsubscribe locally even if the backend is unavailable.
                    const endpoint = sub.endpoint;
                    const removed = await sub.unsubscribe();
                    const remaining = await reg.pushManager.getSubscription();
                    if (!removed && remaining) throw new Error("Unable to disable notifications.");
                    setEnabled(false);
                    if (token) {
                        try {
                            await api("/api/notifications/unsubscribe", {
                                method: "POST", body: { endpoint }, token
                            });
                        } catch {
                            // Expired server records are removed on 404/410 during delivery.
                        }
                    }
                } else {
                    setEnabled(false);
                }
            }
        } catch (err) {
            if (fresh) {
                await fresh.unsubscribe().catch(() => {});
            }
            setError(err.message || "Unable to update wicket alerts.");
        } finally {
            setBusy(false);
        }
    }

    if (!supported()) return null;
    const Icon = enabled ? Bell : BellOff;
    const title = enabled ? "Disable wicket alerts" : "Enable wicket alerts";
    return (
        <div style={{ position: "relative", display: "inline-flex" }}>
            <button type="button" className="icon-button" aria-label={title}
                aria-pressed={enabled} title={title} disabled={busy} onClick={toggle}>
                <Icon size={19} />
            </button>
            {error && (
                <div role="alert" style={{
                    position: "absolute", top: "calc(100% + 8px)", right: 0,
                    width: "210px", padding: "10px", background: "#fff",
                    color: "#9f1239", border: "1px solid #fecdd3",
                    borderRadius: "8px", fontSize: "12px", zIndex: 100
                }} onClick={() => setError("")}>
                    {error}
                </div>
            )}
        </div>
    );
}
