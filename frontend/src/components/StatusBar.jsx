import { useState, useEffect } from "react";

export default function StatusBar({ status, fps, sessionStart, detectionCount }) {
  const [elapsed, setElapsed] = useState("00:00");

  useEffect(() => {
    if (!sessionStart) {
      setElapsed("00:00");
      return;
    }

    const interval = setInterval(() => {
      const diff = Math.floor((Date.now() - sessionStart) / 1000);
      const mins = Math.floor(diff / 60)
        .toString()
        .padStart(2, "0");
      const secs = (diff % 60).toString().padStart(2, "0");
      setElapsed(`${mins}:${secs}`);
    }, 1000);

    return () => clearInterval(interval);
  }, [sessionStart]);

  return (
    <footer className="status-bar" id="status-bar">
      <div className="status-left">
        <div className="status-indicator">
          <span className={`status-dot ${status}`} />
          <span>
            {status === "connected" ? "Connected" : "Disconnected"}
          </span>
        </div>

        <div className="status-stat">
          <span className="stat-label">FPS</span>
          <span className="stat-value">{fps}</span>
        </div>
      </div>

      <div className="status-right">
        <div className="status-stat">
          <span className="stat-label">Frames</span>
          <span className="stat-value">{detectionCount.toLocaleString()}</span>
        </div>

        <div className="status-stat">
          <span className="stat-label">Session</span>
          <span className="stat-value">{elapsed}</span>
        </div>
      </div>
    </footer>
  );
}
