import { useState, useEffect, useRef } from "react";
import { Sparkles, Send, Database, ShieldCheck, ArrowUpRight } from "lucide-react";
import { matchApi } from "../api";
import { Panel } from "./MatchView";

const suggestions = [
    "Who is the top scorer?",
    "What is the current run rate?",
    "Who has taken the most wickets?",
    "What is the current score?"
];

export default function AskMatch({ currentSeq }) {
    const [question, setQuestion] = useState("");
    const [result, setResult] = useState(null);
    const [askedQuestion, setAskedQuestion] = useState("");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const conversationRef = useRef(null);

    useEffect(() => {
        const element = conversationRef.current;
        if (element) {
            element.scrollTop = element.scrollHeight;
        }
    }, [askedQuestion, busy, result]);

    async function ask(value) {
        const query = value.trim();
        if (!query || busy) return;

        setBusy(true);
        setError("");
        setResult(null);
        setAskedQuestion(query);
        setQuestion("");

        try {
            const data = await matchApi.ask(query);
            setResult(data);
        } catch (error) {
            setQuestion(query);
            setError(error.message || "Unable to answer right now. Please try again.");
        } finally {
            setBusy(false);
        }
    }

    return (
        <div className="stack ask-layout">
            <section className="ask-hero">
                <div className="ask-emblem"><Sparkles size={32} /></div>
                <h2>What do you want to know about the match?</h2>
                <p>Explore live statistics, player performances and match insights.</p>
            </section>

            <Panel title="Suggested questions">
                <div className="suggestion-grid">
                    {suggestions.map(item => (
                        <button key={item} className="question-option"
                            disabled={busy} onClick={() => ask(item)}>
                            {item}<ArrowUpRight size={17} />
                        </button>
                    ))}
                </div>
            </Panel>

            <Panel title={<><Sparkles size={19} /> Match assistant</>}>
                <div className="ask-conversation" ref={conversationRef}>
                    {!askedQuestion && (
                        <div className="empty-state">Choose a suggested question or ask your own.</div>
                    )}

                    {askedQuestion && <div className="asked-question">{askedQuestion}</div>}

                    <div aria-live="polite">
                        {busy && (
                            <div className="ai-loading" role="status">
                                <span className="spinner" />
                                Analysing recorded match statistics...
                            </div>
                        )}

                        {result && (
                            <div className="ai-answer">
                                <div className="answer-heading">
                                    <Sparkles size={18} />
                                    <strong>Match insight</strong>
                                </div>

                                <p>{result.answer}</p>

                                {currentSeq > result.asOfSeq && (
                                    <small>The match has progressed since this answer was generated.</small>
                                )}
                            </div>
                        )}
                    </div>
                </div>
                {error && <div className="form-error" role="alert">{error}</div>}

                <form className="ask-form" onSubmit={event => {
                    event.preventDefault();
                    ask(question);
                }}>
                    <input value={question} onChange={event => setQuestion(event.target.value)}
                        placeholder="Ask about the match..." aria-label="Ask the match"
                        maxLength={200} disabled={busy} />

                    <button className="primary-btn chat-send" aria-label="Ask question"
                        disabled={busy || !question.trim()}>
                        <Send size={19} />
                    </button>
                </form>

                <small className="ai-disclaimer">
                    Answers are limited to recorded match information.
                </small>
            </Panel>
        </div>
    );
}
