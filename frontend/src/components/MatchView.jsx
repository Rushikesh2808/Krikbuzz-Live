import { useState, useEffect, useRef } from "react";
import { Trophy, Sparkles, Activity } from "lucide-react";
import CurrentOver from "./CurrentOver";
import MatchMetrics from "./MatchMetrics";

{/* Create the cricket dashboard components */ }
export function Panel({ title, action, children }) {
    return (
        <section className="panel">
            <div className="panel-heading">
                <h2>{title}</h2>
                {action}
            </div>
            {children}
        </section>
    );
}

export function SourceBadge({ source, pending }) {
    return (
        <span className={`source-badge ${pending || source === "fallback" ? "fallback" : ""}`}>
            {pending ? "Factual · AI pending" :
                source === "fallback" || !source ? "Factual fallback" : `AI · ${source}`}
        </span>
    );
}

function TeamMark({ team }) {
    return (
        <span className={`team-mark ${team === "India" ? "india" : "australia"}`}>
            {team === "India" ? "IND" : "AUS"}
        </span>
    );
}

function BallChip({ ball }) {
    const outcome = ball.outcome;

    const style =
        outcome === "W" ? "wicket" :
            outcome === "4" ? "boundary four" :
                outcome === "6" ? "boundary six" :
                    outcome === "WD" ? "extra wide" :
                        outcome === "NB" ? "extra no-ball" : "";

    return (
        <span className={`ball-chip ${style}`} title={`${ball.over-1}.${ball.ball}`}>
            {outcome}
        </span>
    );
}

function getBatterStats(name, match, card, balls) {
    if (!card || card.seq > match.seq) return null;

    const score = match.score;
    const newerBalls = balls.filter(ball =>
        ball.seq > card.seq && ball.seq <= match.seq
    );

    if (newerBalls.length !== match.seq - card.seq) return null;

    const innings = card.cycle === score.cycle
        ? card.innings.find(item => item.innings === score.innings)
        : null;

    const player = innings?.batters.find(item => item.name === name);

    const deliveries = newerBalls.filter(ball =>
        ball.cycle === score.cycle &&
        ball.innings === score.innings &&
        ball.batter === name
    );

    return {
        runs: (player?.runs || 0) + deliveries.reduce(
            (total, ball) => total + ball.runs, 0
        ),
        balls: (player?.balls || 0) + deliveries.filter(
            ball => ball.legal
        ).length
    };
}

export function Scoreboard({ match, balls, card, status }) {
    const previousSeq = useRef(null);
    const [impact, setImpact] = useState(null);
    const latestBall = balls.find(ball => ball.seq === match?.seq);

    useEffect(() => {
        if (match?.seq == null) return;
        if (previousSeq.current === null || match.seq < previousSeq.current) {
            previousSeq.current = match.seq;
            return;
        }

        if (match.seq === previousSeq.current || !latestBall) return;
        previousSeq.current = match.seq;
        if (["4", "6", "W", "NB", "WD"].includes(latestBall.outcome)) {
            setImpact({ seq: match.seq, outcome: latestBall.outcome });
        }
    }, [match?.seq, latestBall]);
    if (!match?.score) {
        return (
            <section className="scoreboard loading">
                <Activity size={32} />
                <p>Loading live match...</p>
            </section>
        );
    }

    const score = match.score;
    const striker = getBatterStats(score.striker, match, card, balls);
    const nonStriker = getBatterStats(score.nonStriker, match, card, balls);

    const remainingBalls = Math.max(0, 120 - score.legalBalls);
    const requiredRuns = score.target != null ?
        Math.max(0, score.target - score.runs) : null;

    return (
        <section className="scoreboard">
            <div className="score-top">
                <span className="live-label">
                    <span className="status-dot" />
                    {status === "live" ? "LIVE" : "RECONNECTING"}
                </span>
                <span>T20 · MATCH {score.cycle} · INNINGS {score.innings}</span>
            </div>

            <div className="score-main">
                <div>
                    <div className="team-heading">
                        <TeamMark team={score.battingTeam} />
                        <div>
                            <strong>{score.battingTeam}</strong>
                            <small>{score.inningsComplete ? "Innings complete" : "Batting"}</small>
                        </div>
                    </div>

                    <div
                        key={impact?.seq === match.seq ? impact.seq : "normal"}
                        className={`score-number ${impact?.seq === match.seq ? `impact-${impact.outcome}` : ""
                            }`}
                    >
                        {score.runs}<span>/{score.wickets}</span>
                    </div>

                    <p className="overs">{score.overs} / 20 overs</p>
                </div>

                <span className="versus">VS</span>

                <div className="opponent">
                    <div className="team-heading">
                        <TeamMark team={score.bowlingTeam} />
                        <div>
                            <strong>{score.bowlingTeam}</strong>
                            <small>Bowling</small>
                        </div>
                    </div>

                    {score.innings === 2 && score.firstInnings ? (
                        <>
                            <div className="opponent-score">
                                {score.firstInnings.runs}/{score.firstInnings.wickets}
                            </div>
                            <p className="overs">{score.firstInnings.overs} overs</p>
                        </>
                    ) : (
                        <p className="yet-to-bat">Yet to bat</p>
                    )}
                </div>
            </div>

            <div className="progress-track">
                <div style={{ width: `${Math.min(100, score.legalBalls / 120 * 100)}%` }} />
            </div>

            <p className="match-context">
                {score.result ||
                    (score.inningsComplete ? "Innings completed" :
                        requiredRuns != null
                            ? `${score.battingTeam} need ${requiredRuns} runs from ${remainingBalls} balls`
                            : `${remainingBalls} legal deliveries remaining`)}
            </p>

            <MatchMetrics score={score} />

            <CurrentOver score={score} balls={balls} card={card} seq={match.seq} />

            {!score.inningsComplete && (
                <div className="players-strip">
                    <div className="batter-row">
                        <div>
                            <small>STRIKER</small>
                            <strong>{score.striker} *</strong>
                        </div>
                        <strong className="batter-figures">
                            {striker ? `${striker.runs} (${striker.balls})` : "—"}
                        </strong>
                    </div>
                    <div className="batter-row">
                        <div>
                            <small>NON-STRIKER</small>
                            <strong>{score.nonStriker}</strong>
                        </div>
                        <strong className="batter-figures">
                            {nonStriker ? `${nonStriker.runs} (${nonStriker.balls})` : "—"}
                        </strong>
                    </div>
                </div>
            )}
        </section>
    );
}

{/* commentary component */ }
export function Commentary({ balls, cycle }) {
    const [expanded, setExpanded] = useState(false);

    const recent = balls.filter(ball => ball.cycle === cycle)
        .slice(0, expanded ? 60 : 10);

    return (
        <Panel title="Ball-by-ball commentary"
            action={<Sparkles size={19} className="ai-icon" />}>

            {!recent.length && (
                <p className="empty-state">Waiting for live deliveries...</p>
            )}

            <div className="commentary-feed">
                {recent.map(ball => (
                    <article className="delivery" key={ball.seq}>
                        <div className="delivery-marker">
                            <BallChip ball={ball} />
                            <small>{ball.over-1}.{ball.ball}</small>
                        </div>

                        <div className="delivery-content">
                            <div className="delivery-heading">
                                <strong>{ball.bowler} to {ball.batter}</strong>
                                <small>#{ball.seq}</small>
                            </div>

                            <p>{ball.commentary || "Delivery recorded."}</p>

                            <SourceBadge
                                source={ball.commentarySource}
                                pending={ball.commentaryPending}
                            />
                        </div>
                    </article>
                ))}
            </div>

            {balls.filter(ball => ball.cycle === cycle).length > 10 && (
                <button className="secondary-btn full-width"
                    onClick={() => setExpanded(!expanded)}>
                    {expanded ? "Show less" : "View more deliveries"}
                </button>
            )}
        </Panel>
    );
}

{/* Detailed scorecard component */ }
export function DetailedScorecard({ card }) {
    if (!card) {
        return <Panel title="Scorecard">
            <p className="empty-state">Loading statistics...</p>
        </Panel>;
    }

    return (
        <div className="stack">
            <p className="subtle">Statistics as of delivery #{card.seq}</p>

            {card.innings.map(innings => (
                <Panel
                    key={innings.innings}
                    title={`${innings.team} innings`}
                    action={
                        <strong className="innings-total">
                            {innings.score.runs}/{innings.score.wickets}
                        </strong>
                    }

                >
                    <h3 className="table-heading">Batting</h3>

                    <div className="table-scroll">
                        <table>
                            <thead>
                                <tr>
                                    <th>Batter</th>
                                    <th>R</th>
                                    <th>B</th>
                                    <th>4s</th>
                                    <th>6s</th>
                                    <th>SR</th>
                                </tr>
                            </thead>
                            <tbody>
                                {innings.batters.map(player => (
                                    <tr key={player.name}>
                                        <td>
                                            <strong>{player.name}</strong>
                                            <small className="player-status">
                                                {player.dismissed ? "Out" : "Not out"}
                                            </small>
                                        </td>
                                        <td className="stat-highlight">{player.runs}</td>
                                        <td>{player.balls}</td>
                                        <td>{player.fours}</td>
                                        <td>{player.sixes}</td>
                                        <td>{player.strikeRate}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>

                    <h3 className="table-heading">
                        Bowling · {innings.bowlingTeam}
                    </h3>

                    <div className="table-scroll">
                        <table>
                            <thead>
                                <tr>
                                    <th>Bowler</th>
                                    <th>O</th>
                                    <th>R</th>
                                    <th>W</th>
                                    <th>Econ</th>
                                </tr>
                            </thead>
                            <tbody>
                                {innings.bowlers.map(player => (
                                    <tr key={player.name}>
                                        <td>{player.name}</td>
                                        <td>{player.overs}</td>
                                        <td>{player.runs}</td>
                                        <td className="stat-highlight">{player.wickets}</td>
                                        <td>{player.economy}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </Panel>
            ))}

            {!card.innings.length && (
                <Panel title="Scorecard">
                    <p className="empty-state">No deliveries recorded yet.</p>
                </Panel>
            )}
        </div>
    );
}

{/* leaderboard and AI summary previews */ }
export function Leaderboard({ entries, compact = false }) {
    const rows = compact ? entries.slice(0, 5) : entries;

    return (
        <Panel title="Leaderboard"
            action={<Trophy size={20} className="gold-icon" />}>

            {!rows.length && (
                <p className="empty-state">
                    No scored predictions yet. Be the first!
                </p>
            )}

            {rows.map(entry => (
                <div className={`leader-row rank-${entry.rank}`} key={entry.userId}>
                    <span className="rank">#{entry.rank}</span>
                    <span className="avatar">
                        {entry.name?.charAt(0).toUpperCase()}
                    </span>
                    <div className="leader-name">
                        <strong>{entry.name}</strong>
                        <small>{entry.correct} correct predictions</small>
                    </div>
                    <strong className="leader-points">{entry.points} pts</strong>
                </div>
            ))}
        </Panel>
    );
}

export function Highlights({ summaries, compact = false }) {
    return (
        <Panel title="Innings highlights"
            action={<Sparkles size={20} className="ai-icon" />}>

            {!summaries.length && (
                <p className="empty-state">
                    Insights will appear after an innings ends.
                </p>
            )}

            {summaries.slice(0, compact ? 1 : 6).map(summary => (
                <article
                    className="summary-item"
                    key={`${summary.cycle}:${summary.innings}`}
                >
                    <strong>{summary.team} · Innings {summary.innings}</strong>
                    <small className="subtle">Match {summary.cycle}</small>

                    <ul>
                        {summary.highlights.map((highlight, index) =>
                            <li key={index}>{highlight}</li>
                        )}
                    </ul>

                </article>
            ))}
        </Panel>
    );
}
