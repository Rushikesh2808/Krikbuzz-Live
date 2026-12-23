import { useEffect, useState } from "react";

function App() {
  const [status, setStatus] = useState("Connecting...");

  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/health")
      .then(res => res.json())
      .then(data => setStatus(data.status))
      .catch(() => setStatus("Connection failed"));
  }, []);

  return (
    <div>
      <h1>Krikbuzz Live</h1>
      <p>Backend Status: {status}</p>
    </div>
  );
}

export default App;