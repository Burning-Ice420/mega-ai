import { useState } from "react";
import VideoFeed from "./components/VideoFeed";
import RoiTable from "./components/RoiTable";
import StatusBar from "./components/StatusBar";

export default function App() {
  const [wsStatus, setWsStatus] = useState("disconnected");
  const [fps, setFps] = useState(0);
  const [sessionStart, setSessionStart] = useState(null);
  const [detectionCount, setDetectionCount] = useState(0);

  return (
    <div className="app">
      <header className="app-header">
        <h1>
          <span className="logo-icon">◉</span>
          FaceFrame
        </h1>
        <span className="subtitle">
          Real-time face detection · WebSocket streaming · No OpenCV
        </span>
      </header>

      <main className="main-content">
        <VideoFeed
          onStatusChange={setWsStatus}
          onFpsUpdate={setFps}
          onSessionStart={() => setSessionStart(Date.now())}
          onDetection={() => setDetectionCount((c) => c + 1)}
        />
        <RoiTable />
      </main>

      <StatusBar
        status={wsStatus}
        fps={fps}
        sessionStart={sessionStart}
        detectionCount={detectionCount}
      />
    </div>
  );
}
