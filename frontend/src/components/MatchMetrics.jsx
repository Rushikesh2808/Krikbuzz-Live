export default function MatchMetrics({ score }) {
    const remainingBalls = Math.max(0, 120 - score.legalBalls);
    const firstInnings = score.innings === 1;

    const projectedTarget = score.inningsComplete
        ? score.runs + 1
        : score.legalBalls > 0
            ? Math.round(score.runs * 120 / score.legalBalls) + 1
            : null;

    const requiredRate = score.target != null &&
        remainingBalls > 0 && !score.inningsComplete
        ? (Math.max(0, score.target - score.runs) * 6 / remainingBalls).toFixed(2)
        : null;

    return (
        <div className="score-metrics">
            <div>
                <span>Current Run Rate</span>
                <strong>{Number(score.runRate).toFixed(2)}</strong>
            </div>
            <div>
                <span>
                    {firstInnings
                        ? score.inningsComplete ? "Target Set" : "Projected Target"
                        : "Target"}
                </span>
                <strong>
                    {firstInnings
                        ? projectedTarget ?? "—"
                        : score.target ?? "—"}
                </strong>
            </div>
            <div>
                <span>{firstInnings ? "Remaining Balls" : "Required Run Rate"}</span>
                <strong>
                    {firstInnings ? remainingBalls : requiredRate ?? "—"}
                </strong>
            </div>
        </div>
    );
}