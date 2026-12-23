import { useEffect, useState } from "react";

function App() {
  const [score, setScore] = useState(null);
  const [balls, setBalls] = useState([]);
  const [status, setStatus] = useState("Connecting...");

  useEffect(() => {
    let active = true;
    let socket;
    let timer;
    let lastSeq = null;

    const reconnect = () => {
      if (!active) return;
      setStatus("Reconnecting...");
      timer = setTimeout(connect, 1000);
    };

    async function connect() {
      try {
        if (lastSeq === null) {
          const response = await fetch("http://127.0.0.1:8000/api/matches");
          if (!response.ok) throw new Error("Match unavailable");
          const data = await response.json();
          const match = data.matches.find(m => m.id === "demo");
          if (!match) throw new Error("Demo match unavailable");
          if (!active) return;
          lastSeq = match.seq;
          setScore(match.score);
        }

        if (!active) return;

        socket = new WebSocket(
          `ws://127.0.0.1:8000/ws?matchId=demo&since=${lastSeq}`
        );

        socket.onopen = () => setStatus("Live");

        socket.onmessage = ({ data }) => {
          if (!active) return;
          const event = JSON.parse(data);
          if (event.type !== "ball" || event.seq <= lastSeq) return;
          if (event.seq !== lastSeq + 1) {
            socket.close();
            return;
          }

          lastSeq = event.seq;
          setScore(event.score);
          setBalls(previous => [event, ...previous].slice(0, 10));
        };

        socket.onclose = reconnect;
        socket.onerror = () => socket.close();
      } catch {
        reconnect();
      }
    }

    connect();

    return () => {
      active = false;
      clearTimeout(timer);
      socket?.close();
    };
  }, []);

  return (
    <main style={{ padding: "30px" }}>
      <h1>Krikbuzz Live</h1>
      <p>Connection: {status}</p>

      {score ? (
        <>
          <h2>{score.battingTeam} vs {score.bowlingTeam}</h2>
          <h1>{score.runs}/{score.wickets}</h1>
          <p>Overs: {score.overs} | Run rate: {score.runRate}</p>
          <p>Striker: {score.striker}</p>
          <h2>Recent Deliveries</h2>
          {balls.map(ball => (
            <p key={ball.seq}>
              #{ball.seq} | {ball.bowler} to {ball.batter} | {ball.outcome}
            </p>
          ))}
        </>
      ) : (
        <p>Loading match...</p>
      )}
    </main>
  );
}

export default App;