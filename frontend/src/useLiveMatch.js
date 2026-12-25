import { useEffect, useRef, useState } from "react";
import { matchApi, socketUrl } from "./api";

function mergeBalls(old, incoming) {
    const map = new Map(old.map(ball => [ball.seq, ball]));

    for (const ball of incoming) {
        const previous = map.get(ball.seq);

        if (
            previous?.commentaryPending === false &&
            ball.commentaryPending !== false
        ) {
            map.set(ball.seq, {
                ...previous,
                ...ball,
                commentary: previous.commentary,
                commentarySource: previous.commentarySource,
                commentaryPending: false
            });
        } else {
            map.set(ball.seq, { ...previous, ...ball });
        }
    }

    return [...map.values()]
        .sort((a, b) => b.seq - a.seq)
        .slice(0, 60);
}

function mergeMessages(old, incoming) {
    return [...new Map(
        [...old, ...incoming].map(message => [message.id, message])
    ).values()]
        .sort((a, b) => a.id - b.id)
        .slice(-100);
}

function mergeSummaries(old, incoming) {
    const map = new Map(
        old.map(summary => [
            `${summary.cycle}:${summary.innings}`, summary
        ])
    );

    for (const summary of incoming) {
        const key = `${summary.cycle}:${summary.innings}`;

        if (map.get(key)?.pending === false && summary.pending !== false) {
            continue;
        }

        map.set(key, summary);
    }

    return [...map.values()]
        .sort((a, b) => b.endSeq - a.endSeq)
        .slice(0, 8);
}

export default function useLiveMatch(scorecardActive = false) {
    const scorecardRef = useRef(scorecardActive);
    const refreshRef = useRef(null);

    const [match, setMatch] = useState(null);
    const [status, setStatus] = useState("connecting");
    const [balls, setBalls] = useState([]);
    const [card, setCard] = useState(null);
    const [messages, setMessages] = useState([]);
    const [leaderboard, setLeaderboard] = useState([]);
    const [summaries, setSummaries] = useState([]);
    const [error, setError] = useState("");

    useEffect(() => {
        let alive = true;
        let socket;
        let reconnectTimer;
        let refreshTimer;
        let cursor = null;
        let retries = 0;
        let rankingRevision = 0;
        let loadingCard = false;
        let lastCardSeq = null;

        async function refreshCard() {
            if (!alive || loadingCard || cursor === null) return;
            loadingCard = true;
            try {
                const snapshot = await matchApi.scorecard();
                if (!alive || cursor === null) return;
                    lastCardSeq = snapshot.seq;

                setCard(old =>
                    !old || snapshot.seq >= old.seq ? snapshot : old
                );

                setBalls(old => mergeBalls(
                    old,
                    (snapshot.recentBalls || []).filter(
                        ball => ball.seq <= cursor
                    )
                ));
            } catch (err) {
                if (alive) setError(err.message);
            } finally {
                loadingCard = false;
            }
        }

        refreshRef.current = refreshCard;

        async function refreshExtras() {
            const revision = rankingRevision;

            const [ranks, chat, highlights] = await Promise.allSettled([
                matchApi.leaderboard(),
                matchApi.chat(),
                matchApi.summaries()
            ]);

            if (!alive) return;

            if (ranks.status === "fulfilled" && revision === rankingRevision) {
                setLeaderboard(ranks.value.leaderboard || []);
            }

            if (chat.status === "fulfilled") {
                setMessages(old =>
                    mergeMessages(old, chat.value.messages || [])
                );
            }

            if (highlights.status === "fulfilled") {
                setSummaries(old =>
                    mergeSummaries(old, highlights.value.summaries || [])
                );
            }
        }

        function scheduleReconnect() {
            if (!alive) return;

            setStatus("reconnecting");
            clearTimeout(reconnectTimer);

            reconnectTimer = setTimeout(
                connect,
                Math.min(1000 * 2 ** retries++, 8000)
            );
        }

        async function connect() {
            try {
                if (cursor === null) {
                    const result = await matchApi.matches();

                    const current = result.matches?.find(
                        item => item.id === "demo"
                    );

                    if (!current) throw new Error("Demo match unavailable");
                    if (!alive) return;

                    cursor = current.seq;
                    setMatch(current);
                }

                if (!alive) return;

                const nextSocket = new WebSocket(socketUrl(cursor));
                socket = nextSocket;

                nextSocket.onopen = () => {
                    if (!alive || socket !== nextSocket) return;

                    retries = 0;
                    setStatus("live");
                    setError("");

                    refreshCard();
                    refreshExtras();
                };

                nextSocket.onmessage = ({ data }) => {
                    if (!alive || socket !== nextSocket) return;

                    let event;

                    try {
                        event = JSON.parse(data);
                    } catch {
                        return;
                    }

                    if (event.type === "ball") {
                        if (event.seq <= cursor) return;

                        if (event.seq !== cursor + 1) {
                            nextSocket.close();
                            return;
                        }

                        cursor = event.seq;

                        setMatch(old => ({
                            ...old,
                            id: "demo",
                            seq: event.seq,
                            score: event.score,
                            predictionWindow:
                                event.predictionWindow || old?.predictionWindow
                        }));

                        setBalls(old => mergeBalls(old, [event]));
                    } else if (event.type === "commentary") {
                        setBalls(old => old.map(ball =>
                            ball.seq === event.seq
                                ? {
                                    ...ball,
                                    commentary: event.commentary,
                                    commentarySource: event.commentarySource,
                                    commentaryPending: event.commentaryPending
                                }

                                : ball
                        ));
                    } else if (event.type === "leaderboard") {
                        rankingRevision++;
                        setLeaderboard(event.leaderboard || []);
                    } else if (event.type === "chat") {
                        setMessages(old => mergeMessages(old, [event.message]));
                    } else if (event.type === "innings_summary") {
                        setSummaries(old =>
                            mergeSummaries(old, [event.summary])
                        );
                    }
                };

                nextSocket.onclose = event => {
                    if (!alive || socket !== nextSocket) return;

                    if (event.code === 1008) {
                        cursor = null;
                        lastCardSeq = null;
                        setBalls([]);
                        setCard(null);
                    }

                    scheduleReconnect();
                };

                nextSocket.onerror = () => nextSocket.close();
            } catch (err) {
                if (!alive) return;

                setError(err.message);
                scheduleReconnect();
            }
        }

        connect();

        refreshTimer = setInterval(() => {
            if (socket?.readyState !== WebSocket.OPEN) return;

            if (
                scorecardRef.current ||
                lastCardSeq === null ||
                cursor - lastCardSeq >= 30
            ) {
                refreshCard();
            }
        }, 4000);

        return () => {
            alive = false;
            refreshRef.current = null;
            clearTimeout(reconnectTimer);
            clearInterval(refreshTimer);
            socket?.close();
        };
    }, []);

    useEffect(() => {
        scorecardRef.current = scorecardActive;

        if (scorecardActive) refreshRef.current?.();
    }, [scorecardActive]);

    return {
        match,
        status,
        balls,
        card,
        messages,
        leaderboard,
        summaries,
        error,
        addMessage: message =>
            setMessages(old => mergeMessages(old, [message]))
    };
}
