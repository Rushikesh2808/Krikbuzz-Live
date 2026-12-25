function getBowlerStats(name, score, card, balls, seq) {
    if (!name || !card || card.seq > seq) return null;
    const newerBalls = balls.filter(ball =>
        ball.seq > card.seq && ball.seq <= seq
    );
    if (newerBalls.length !== seq - card.seq) return null;
    const innings = card.cycle === score.cycle
        ? card.innings.find(item => item.innings === score.innings)
        : null;
    const player = innings?.bowlers.find(item => item.name === name);
    const deliveries = newerBalls.filter(ball =>
        ball.cycle === score.cycle &&
        ball.innings === score.innings &&
        ball.bowler === name
    );
    const legalBalls = (player?.legalBalls || 0) +
        deliveries.filter(ball => ball.legal).length;
    return {
        wickets: (player?.wickets || 0) +
            deliveries.filter(ball => ball.wicket).length,
        runs: (player?.runs || 0) +
            deliveries.reduce((total, ball) => total + ball.totalRuns, 0),
        overs: `${Math.floor(legalBalls / 6)}.${legalBalls % 6}`
    };
}

export default function CurrentOver({ score, balls, card, seq }) {
    const deliveries = [...new Map(
        [...(card?.currentOverBalls || []), ...balls]
            .map(ball => [ball.seq, ball])
    ).values()].filter(ball =>
        ball.cycle === score.cycle &&
        ball.innings === score.innings &&
        ball.seq <= seq
    ).sort((a, b) => a.seq - b.seq);

    const lastBall = deliveries.at(-1);
    const over = lastBall?.over ??
        Math.min(20, Math.floor(score.legalBalls / 6) + 1);

    const currentBalls = deliveries.filter(ball => ball.over === over);
    const bowler = currentBalls.at(-1)?.bowler || score.currentBowler;
    const stats = getBowlerStats(bowler, score, card, balls, seq);

    return (
        <div className="current-over">
            <div className="current-over-heading">
                <strong>Over {over}</strong>
                <span className="current-bowler">
                    {bowler || "Waiting for bowler"}
                    {stats && (
                        <strong className="bowler-figures">
                            {stats.wickets}/{stats.runs} ({stats.overs})
                        </strong>
                    )}
                </span>
            </div>
            <div className="ball-row">
                {currentBalls.map(ball => (
                    <span key={ball.seq} className={`ball-chip ${ball.outcome === "W" ? "wicket" :
                            ball.outcome === "4" ? "boundary four" :
                                ball.outcome === "6" ? "boundary six" :
                                    ball.outcome === "WD" ? "extra wide" :
                                        ball.outcome === "NB" ? "extra no-ball" : ""
                        }`}>
                        {ball.outcome}
                    </span>
                ))}
                {!currentBalls.length && (
                    <small className="subtle">Waiting for deliveries...</small>
                )}
            </div>
        </div>
    );
}