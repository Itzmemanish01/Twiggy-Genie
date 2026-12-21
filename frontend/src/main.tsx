import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

const api = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function App() {
  const [status, setStatus] = useState("Checking connection…");

  useEffect(() => {
    fetch(`${api}/health`)
      .then((response) => response.json())
      .then((data) => setStatus(data.status === "ok" ? "API connected" : "API unavailable"))
      .catch(() => setStatus("API unavailable"));
  }, []);

  return (
    <section style={{ fontFamily: "system-ui", margin: "12vh auto", maxWidth: 640 }}>
      <h1>Twiggy Genie</h1>
      <p role="status">{status}</p>
    </section>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
