import { useRef, useState, useEffect, useCallback } from "react";

export default function VideoFeed({
  onStatusChange,
  onFpsUpdate,
  onSessionStart,
  onDetection,
}) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const wsRef = useRef(null);
  const streamRef = useRef(null);
  const frameCountRef = useRef(0);
  const fpsIntervalRef = useRef(null);
  const inFlightRef = useRef(0);

  const [imageSrc, setImageSrc] = useState(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState(null);

  const MAX_IN_FLIGHT = 2;

  useEffect(() => {
    fpsIntervalRef.current = setInterval(() => {
      onFpsUpdate(frameCountRef.current);
      frameCountRef.current = 0;
    }, 1000);

    return () => clearInterval(fpsIntervalRef.current);
  }, [onFpsUpdate]);

  const getWsUrl = useCallback(() => {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.host;
    return `${protocol}//${host}/ws/stream`;
  }, []);

  const startStream = useCallback(async () => {
    setError(null);
    inFlightRef.current = 0;

    let mediaStream;
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 480 },
          height: { ideal: 360 },
          frameRate: { ideal: 30 },
          facingMode: "user",
        },
        audio: false,
      });
    } catch (err) {
      setError(
        "Camera access denied. Please allow camera permissions and try again."
      );
      return;
    }

    streamRef.current = mediaStream;
    const video = videoRef.current;
    video.srcObject = mediaStream;
    await video.play();

    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");

    function sendFrame() {
      const ws = wsRef.current;
      if (!ws || ws.readyState !== WebSocket.OPEN) return;
      if (inFlightRef.current >= MAX_IN_FLIGHT) return;

      canvas.width = video.videoWidth || 480;
      canvas.height = video.videoHeight || 360;
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

      canvas.toBlob(
        (blob) => {
          if (blob && ws.readyState === WebSocket.OPEN) {
            ws.send(blob);
            inFlightRef.current++;
          }
        },
        "image/jpeg",
        0.55
      );
    }

    const ws = new WebSocket(getWsUrl());
    ws.binaryType = "blob";
    wsRef.current = ws;

    ws.onopen = () => {
      onStatusChange("connected");
      onSessionStart();
      setIsStreaming(true);
      sendFrame();
      sendFrame();
    };

    ws.onmessage = (event) => {
      inFlightRef.current = Math.max(0, inFlightRef.current - 1);

      if (event.data instanceof Blob) {
        const url = URL.createObjectURL(event.data);
        setImageSrc((prev) => {
          if (prev) URL.revokeObjectURL(prev);
          return url;
        });
        frameCountRef.current++;
        onDetection();
      }

      sendFrame();
    };

    ws.onerror = () => {
      setError("WebSocket connection error. Is the backend running?");
    };

    ws.onclose = () => {
      onStatusChange("disconnected");
      setIsStreaming(false);
      inFlightRef.current = 0;
    };
  }, [getWsUrl, onStatusChange, onSessionStart, onDetection]);

  const stopStream = useCallback(() => {
    inFlightRef.current = 0;

    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }

    setImageSrc((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });

    setIsStreaming(false);
    onStatusChange("disconnected");
  }, [onStatusChange]);

  useEffect(() => {
    return () => stopStream();
  }, [stopStream]);

  return (
    <section className="panel video-panel" id="video-feed-panel">
      <div className="panel-header">
        <h2>Live Feed</h2>
        {isStreaming && (
          <button
            className="start-btn"
            onClick={stopStream}
            style={{
              background: "var(--danger)",
              color: "#fff",
              padding: "4px 14px",
              fontSize: "0.75rem",
              borderRadius: "6px",
              border: "none",
              cursor: "pointer",
              fontFamily: "var(--font-sans)",
              fontWeight: 600,
            }}
          >
            Stop
          </button>
        )}
      </div>

      <div className="video-container">
        <video ref={videoRef} style={{ display: "none" }} muted playsInline />
        <canvas ref={canvasRef} className="capture-canvas" />

        {imageSrc ? (
          <img
            src={imageSrc}
            alt="Annotated face detection feed"
            id="annotated-feed"
          />
        ) : (
          <div className="video-placeholder">
            <div className="placeholder-icon">📷</div>
            {error ? (
              <p style={{ color: "var(--danger)" }}>{error}</p>
            ) : (
              <>
                <p>
                  Click below to start your webcam and begin real-time face
                  detection
                </p>
                <button
                  className="start-btn"
                  onClick={startStream}
                  id="start-stream-btn"
                >
                  Start Detection
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
