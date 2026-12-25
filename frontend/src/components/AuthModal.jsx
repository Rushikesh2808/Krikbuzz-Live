import { useEffect, useRef, useState } from "react";
import { X, UserRound, Mail, LockKeyhole } from "lucide-react";
import { matchApi } from "../api";

export default function AuthModal({ onClose, onSuccess }) {
    const dialog = useRef(null);
    const [mode, setMode] = useState("login");
    const [form, setForm] = useState({ name: "", email: "", password: "" });
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        const element = dialog.current;
        element.showModal();
        return () => element.close();
    }, []);

    function update(event) {
        setForm(previous => ({ ...previous, [event.target.name]: event.target.value }));
    }

    async function submit(event) {
        event.preventDefault();
        setBusy(true);
        setError("");
        try {
            const data = mode === "login"
                ? await matchApi.login({ email: form.email, password: form.password })
                : await matchApi.signup(form);
            onSuccess(data);
            onClose();
        } catch (error) {
            setError(error.message || "Authentication failed. Please try again.");
        } finally {
            setBusy(false);
        }
    }

    return (
        <dialog ref={dialog} className="auth-dialog" aria-labelledby="auth-title"
            onCancel={event => { event.preventDefault(); onClose(); }}>
            <button className="icon-button modal-close" onClick={onClose} aria-label="Close">
                <X size={20} />
            </button>

            <div className="auth-emblem"><UserRound size={28} /></div>
            <h2 id="auth-title">{mode === "login" ? "Welcome back!" : "Join the match"}</h2>
            <p className="auth-description">Predict. Compete. Experience every ball.</p>

            <div className="auth-tabs">
                {["login", "signup"].map(tab => (
                    <button key={tab} className={mode === tab ? "selected" : ""}
                        disabled={busy}
                        onClick={() => { setMode(tab); setError(""); }}>
                        {tab === "login" ? "Log in" : "Sign up"}
                    </button>
                ))}
            </div>

            <form className="auth-form" onSubmit={submit}>
                {mode === "signup" && (
                    <label>Full name
                        <div className="input-wrap">
                            <UserRound size={17} />
                            <input name="name" value={form.name} onChange={update} required
                                autoComplete="name" placeholder="Your name" />
                        </div>
                    </label>
                )}

                <label>Email address
                    <div className="input-wrap">
                        <Mail size={17} />
                        <input name="email" type="email" value={form.email} onChange={update}
                            required autoComplete="email" placeholder="you@example.com" />
                    </div>
                </label>

                <label>Password
                    <div className="input-wrap">
                        <LockKeyhole size={17} />
                        <input name="password" type="password" value={form.password}
                            onChange={update} required minLength={mode === "signup" ? 8 : undefined}
                            autoComplete={mode === "signup" ? "new-password" : "current-password"}
                            placeholder="Enter password" />
                    </div>
                </label>

                {error && <div className="form-error" role="alert">{error}</div>}

                <button className="primary-btn full-width" disabled={busy}>
                    {busy ? "Please wait..." : mode === "login" ? "Log in" : "Create account"}
                </button>
            </form>
        </dialog>
    );
}
