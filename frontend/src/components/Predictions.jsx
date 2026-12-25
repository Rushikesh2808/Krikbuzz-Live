import { useEffect, useState } from "react";
import { Target, LockKeyhole, CheckCircle2, Trophy } from "lucide-react";
import { matchApi } from "../api";
import { Panel } from "./MatchView";

const buckets = [
    { value: "0-5", label: "Low scoring" },
    { value: "6-10", label: "Steady" },
    { value: "11+", label: "Explosive" }
];

export default function Predictions({ match, token, leaderboard, onLogin, showHistory = false, status }) {
    const window = match?.predictionWindow;
    const windowKey = window ? `${window.cycle}-${window.innings}-${window.over}` : "";
    const [selection, setSelection] = useState("");
    const [history, setHistory] = useState({ token: null, items: [] });
    const [feedback, setFeedback] = useState("");
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);
    const [revision, setRevision] = useState(0);

    const predictions = history.token === token ? history.items : [];

    const existing = predictions.find(item =>
        window && item.cycle === window.cycle &&
        item.innings === window.innings && item.over === window.over
    );

    useEffect(() => {
        setSelection("");
        setFeedback("");
        setError("");
    }, [windowKey, token]);

    useEffect(() => {
        if (!token) return;
        let active = true;
        matchApi.predictions(token)
            .then(data => {
                if (active) setHistory({ token, items: data.predictions });
            })
            .catch(error => {
                if (active) setError(error.message);
            });
        return () => { active = false; };
    }, [token, windowKey, leaderboard, revision]);

    async function submit() {
        if (!token) return onLogin();
        if (!window || !selection || existing || busy || status !== "live") return;

        setBusy(true);
        setError("");
        setFeedback("");

        try {
            const result = await matchApi.predict({
                cycle: window.cycle,
                innings: window.innings,
                over: window.over,
                bucket: selection
            }, token);

            setHistory(previous => ({
                token,
                items: [result, ...previous.items.filter(item => item.id !== result.id)]
            }));
            setFeedback("Prediction submitted successfully!");
            setRevision(value => value + 1);
        } catch (error) {
            setError(error.message || "Prediction failed.");
            setRevision(value => value + 1);
        } finally {
            setBusy(false);
        }
    }

    const scored = predictions.filter(item => item.status === "scored");
    const totalPoints = scored.reduce((sum, item) => sum + (item.points ?? 0), 0);
    const correct = scored.filter(item => item.points === 10).length;

    return (
        <div className="stack">
            <Panel title={<><Target size={19} /> Predict the next over</>}
                action={<span className={`prediction-status ${window && !existing && status === "live" ? "open" : ""}`}>
                    {window && !existing && status === "live" ? "OPEN" : "LOCKED"}
                </span>}>

                {!window ? (
                    <div className="empty-state">Waiting for the next prediction window.</div>
                ) : (
                    <>
                        <p className="prediction-context">
                            Innings {window.innings} · Over {window.over}
                        </p>
                        <h3 className="prediction-question">How many runs will be scored?</h3>

                        <div className="bucket-grid">
                            {buckets.map(bucket => (
                                <button key={bucket.value}
                                    className={`bucket-option ${(existing?.bucket || selection) === bucket.value ? "selected" : ""}`}
                                    aria-pressed={(existing?.bucket || selection) === bucket.value}
                                    disabled={!!existing || busy || status !== "live"}
                                    onClick={() => setSelection(bucket.value)}>
                                    <strong>{bucket.value}</strong>
                                    <small>{bucket.label}</small>
                                </button>
                            ))}
                        </div>

                        {existing ? (
                            <div className="prediction-confirmed" role="status">
                                <CheckCircle2 size={18} /> Your prediction is locked in.
                            </div>
                        ) : (
                            <button className="primary-btn full-width"
                                disabled={busy || status !== "live" || (!!token && !selection)}
                                onClick={submit}>
                                {!token ? "Log in to predict" : busy ? "Submitting..." : "Confirm prediction"}
                            </button>
                        )}

                        {!existing && feedback && <p className="success-text" role="status">{feedback}</p>}
                    </>
                )}

                {error && <div className="form-error" role="alert">{error}</div>}

                <div className="points-guide">
                    <span>Exact bucket <b>+10 pts</b></span>
                    <span>Adjacent <b>+3 pts</b></span>
                </div>

                <small className="prediction-note">
                    <LockKeyhole size={13} /> Predictions lock when the over begins.
                </small>
            </Panel>

            {showHistory && (
                <Panel title={<><Trophy size={19} /> Your prediction history</>}>
                    {!token ? (
                        <div className="empty-state">Log in to view your predictions.</div>
                    ) : (
                        <>
                            <div className="prediction-stats">
                                <div><strong>{totalPoints}</strong><small>Total points</small></div>
                                <div><strong>{predictions.length}</strong><small>Predictions</small></div>
                                <div><strong>{scored.length ? Math.round(correct / scored.length * 100) : 0}%</strong><small>Accuracy</small></div>
                            </div>

                            {!predictions.length ? (
                                <div className="empty-state">Make your first prediction to get started.</div>
                            ) : (
                                <div className="table-scroll">
                                    <table>
                                        <thead>
                                            <tr><th>Match</th><th>Innings / Over</th><th>Prediction</th><th>Actual</th><th>Points</th></tr>
                                        </thead>
                                        <tbody>
                                            {predictions.slice(0, 50).map(item => (
                                                <tr key={item.id}>
                                                    <td>#{item.cycle}</td>
                                                    <td>{item.innings} / {item.over}</td>
                                                    <td>{item.bucket}</td>
                                                    <td>{item.actualRuns ?? "—"}</td>
                                                    <td>
                                                        <span className={`prediction-result ${item.status}`}>
                                                            {item.status === "scored" ? `+${item.points}` : item.status}
                                                        </span>
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            )}
                        </>
                    )}
                </Panel>
            )}
        </div>
    );
}
