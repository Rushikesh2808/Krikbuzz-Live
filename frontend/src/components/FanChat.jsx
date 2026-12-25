import { useEffect, useRef, useState } from "react";
import { MessageCircle, Send, ShieldCheck, Users } from "lucide-react";
import { matchApi } from "../api";
import { Panel } from "./MatchView";

export default function FanChat({ messages = [], user, token, status, onLogin, addMessage }) {
    const [text, setText] = useState("");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [pendingMessage, setPendingMessage] = useState(null);
    const messageList = useRef(null);
    const nearBottom = useRef(true);

    const orderedMessages = [...messages].sort((a, b) =>
        new Date(a.timestamp) - new Date(b.timestamp) || a.id - b.id
    );

    useEffect(() => {
        const element = messageList.current;
        if (element && nearBottom.current) {
            element.scrollTop = element.scrollHeight;
        }
    }, [messages, pendingMessage]);

    function handleScroll() {
        const element = messageList.current;
        nearBottom.current = element.scrollHeight - element.scrollTop - element.clientHeight < 80;
    }

    async function send(event) {
        event.preventDefault();

        if (!token) return onLogin();
        if (!text.trim() || busy || status !== "live") return;

        const message = text.trim();

        setPendingMessage(message);
        setText("");
        setBusy(true);
        setError("");
        nearBottom.current = true;

        try {
            const data = await matchApi.sendChat(message, token);
            addMessage(data.message);
        } catch (error) {
            setText(message);

            if (error.status === 429) {
                setError("You're sending messages too quickly. Please wait a few seconds.");
            } else if (error.status === 422) {
                setError("Message rejected. Please keep the conversation respectful.");
            } else if (error.status === 503) {
                setError("Unable to verify your message. Please try again.");
            } else {
                setError(error.message || "Could not send your message.");
            }
        } finally {
            setPendingMessage(null);
            setBusy(false);
        }
    }

    return (
        <Panel title={<><MessageCircle size={20} /> Fan chat</>}
            action={<span className={`chat-live ${status}`}><span className="status-dot" />
                {status === "live" ? "LIVE" : "RECONNECTING"}
            </span>}>

            <div className="chat-info">
                <ShieldCheck size={16} />
                Moderated community chat
            </div>

            <div className="chat-messages" ref={messageList}
                onScroll={handleScroll} role="log" aria-label="Fan messages">

                {!orderedMessages.length && !pendingMessage && (
                    <div className="chat-empty">
                        <Users size={36} />
                        <h3>Start the conversation</h3>
                        <p>Be the first fan to share your thoughts.</p>
                    </div>
                )}

                {orderedMessages.map(message => {
                    const own = user?.id === message.userId;
                    const time = new Date(message.timestamp);

                    return (
                        <div key={message.id} className={`chat-message ${own ? "own" : ""}`}>
                            <div className="chat-avatar">
                                {message.name?.charAt(0).toUpperCase() || "F"}
                            </div>
                            <div className="chat-message-content">
                                <div className="chat-message-meta">
                                    <strong>{own ? "You" : message.name}</strong>
                                    <small>{Number.isNaN(time.getTime()) ? "" :
                                        time.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</small>
                                </div>
                                <div className="chat-bubble">{message.text}</div>
                            </div>
                        </div>
                    );
                })}

                {pendingMessage && (
                    <div className="chat-message own pending-message">
                        <div className="chat-avatar">
                            {user?.name?.charAt(0).toUpperCase() || "Y"}
                        </div>
                        <div className="chat-message-content">
                            <div className="chat-message-meta">
                                <strong>You</strong>
                            </div>
                            <div className="chat-bubble">{pendingMessage}</div>
                            <small className="message-sending">Sending...</small>
                        </div>
                    </div>
                )}
            </div>

            {error && <div className="form-error" role="alert">{error}</div>}

            {token ? (
                <form onSubmit={send} className="chat-form">
                    <input value={text} onChange={event => setText(event.target.value)}
                        placeholder="Share your thoughts..." aria-label="Chat message"
                        maxLength={280} disabled={busy} />
                    <button className="primary-btn chat-send" aria-label="Send message"
                        disabled={busy || !text.trim() || status !== "live"}>
                        <Send size={19} />
                    </button>
                </form>
            ) : (
                <button className="primary-btn full-width" onClick={onLogin}>
                    Log in to join the conversation
                </button>
            )}

            <div className="chat-footer">
                <small>Be respectful. Enjoy the game.</small>
                {token && <small>{text.length}/280</small>}
            </div>
        </Panel>
    );
}