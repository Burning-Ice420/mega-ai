import { useState, useEffect, useRef } from "react";

export default function RoiTable() {
  const [events, setEvents] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const prevIdsRef = useRef(new Set());

  useEffect(() => {
    let isMounted = true;

    async function fetchRoi() {
      try {
        const res = await fetch("/roi/data?limit=20&offset=0");
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        if (isMounted) {
          setEvents(data.events || []);
          setTotal(data.total || 0);
          setError(null);
          setLoading(false);

          const newIds = new Set((data.events || []).map((e) => e.id));
          prevIdsRef.current = newIds;
        }
      } catch (err) {
        if (isMounted) {
          setError("Cannot reach backend");
          setLoading(false);
        }
      }
    }

    fetchRoi();
    const interval = setInterval(fetchRoi, 2000);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  function formatTime(isoString) {
    try {
      const d = new Date(isoString);
      return d.toLocaleTimeString("en-US", {
        hour12: false,
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        fractionalSecondDigits: 1,
      });
    } catch {
      return isoString;
    }
  }

  return (
    <aside className="panel roi-panel" id="roi-panel">
      <div className="panel-header">
        <h2>ROI Events</h2>
        <span className="panel-badge">{total} total</span>
      </div>

      <div className="panel-body">
        {loading ? (
          <div className="roi-empty">
            <div className="empty-icon">⏳</div>
            <p>Loading detection data...</p>
          </div>
        ) : error ? (
          <div className="roi-empty">
            <div className="empty-icon">⚠️</div>
            <p style={{ color: "var(--warning)" }}>{error}</p>
          </div>
        ) : events.length === 0 ? (
          <div className="roi-empty">
            <div className="empty-icon">👁️</div>
            <p>No faces detected yet. Start the webcam to begin.</p>
          </div>
        ) : (
          <table className="roi-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>X</th>
                <th>Y</th>
                <th>W</th>
                <th>H</th>
                <th>Conf</th>
              </tr>
            </thead>
            <tbody>
              {events.map((evt, i) => (
                <tr
                  key={evt.id}
                  className={i < 3 ? "roi-row-enter" : ""}
                >
                  <td>{formatTime(evt.captured_at)}</td>
                  <td>{evt.x}</td>
                  <td>{evt.y}</td>
                  <td>{evt.width}</td>
                  <td>{evt.height}</td>
                  <td>
                    <span className="confidence-bar">
                      <span
                        className="confidence-fill"
                        style={{ "--fill": `${(evt.confidence * 100).toFixed(0)}%` }}
                      />
                      {(evt.confidence * 100).toFixed(0)}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </aside>
  );
}
