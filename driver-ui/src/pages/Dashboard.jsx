import { useCallback, useEffect, useRef, useState } from "react";

const API_BASE = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");
const INFERENCE_GAP_MS = 180;
const initialResult = {
  state: "WAITING",
  message: "Start monitoring to enable the camera.",
  recommendation: "",
  drowsy_probability: 0,
  alert_probability: 0,
  confidence: 0,
};

const endpoint = (path) => `${API_BASE}${path}`;
const stateLabel = (value) => (value || "WAITING").replaceAll("_", " ");
const percent = (value) => `${Math.round((value || 0) * 100)}%`;

function Metric({ label, value }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>;
}

function Probability({ label, value }) {
  return <div className="meter"><div><span>{label}</span><b>{percent(value)}</b></div><i><em style={{ width: percent(value) }} /></i></div>;
}

export default function Dashboard() {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const runningRef = useRef(false);
  const busyRef = useRef(false);
  const timerRef = useRef(null);
  const previousStateRef = useRef("WAITING");

  const [result, setResult] = useState(initialResult);
  const [camera, setCamera] = useState("idle");
  const [api, setApi] = useState("checking");
  const [model, setModel] = useState("checking");
  const [error, setError] = useState("");
  const [events, setEvents] = useState([]);

  const addEvent = useCallback((text) => {
    setEvents((items) => [{ id: `${Date.now()}-${text}`, time: new Date().toLocaleTimeString(), text }, ...items].slice(0, 12));
  }, []);

  const stopMonitoring = useCallback(() => {
    runningRef.current = false;
    busyRef.current = false;
    window.clearTimeout(timerRef.current);
    timerRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setCamera("idle");
  }, []);

  const checkHealth = useCallback(async () => {
    try {
      const response = await fetch(endpoint("/health"), { cache: "no-store" });
      const health = await response.json();
      setApi(response.ok ? "connected" : "error");
      setModel(health.model === "loaded" ? "loaded" : "missing");
      setError(health.model === "loaded" ? "" : (health.detail || "The trained model is unavailable."));
    } catch {
      setApi("error");
      setModel("unknown");
      setError("Cannot reach the API. Start the FastAPI backend, then refresh this page.");
    }
  }, []);

  async function inferFrame() {
    if (!runningRef.current || busyRef.current || !videoRef.current || videoRef.current.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return;
    busyRef.current = true;
    const started = performance.now();
    try {
      const video = videoRef.current;
      const canvas = canvasRef.current;
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext("2d", { alpha: false }).drawImage(video, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.78));
      if (!blob) throw new Error("Could not capture a camera frame.");
      const response = await fetch(endpoint("/predict"), { method: "POST", headers: { "Content-Type": "image/jpeg" }, body: blob });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Inference request failed.");
      setResult(payload);
      setApi("connected");
      setError("");
      if (payload.state !== previousStateRef.current) {
        addEvent(`${stateLabel(payload.state)} — ${payload.message}`);
        previousStateRef.current = payload.state;
      }
    } catch (reason) {
      setApi("error");
      setError(reason.message || "Could not reach the inference service.");
    } finally {
      busyRef.current = false;
      if (runningRef.current) {
        const elapsed = performance.now() - started;
        timerRef.current = window.setTimeout(inferFrame, Math.max(0, INFERENCE_GAP_MS - elapsed));
      }
    }
  }

  useEffect(() => {
    const id = window.setTimeout(checkHealth, 0);
    return () => { window.clearTimeout(id); stopMonitoring(); };
  }, [checkHealth, stopMonitoring]);

  const startMonitoring = async () => {
    if (runningRef.current || camera === "starting") return;
    if (model !== "loaded") {
      setError("The model is not ready yet. Wait for API status to show connected and model loaded.");
      await checkHealth();
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("This browser does not support camera access. Use a current Chrome, Edge, or Firefox browser.");
      return;
    }
    try {
      setCamera("starting");
      setError("");
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false });
      streamRef.current = stream;
      videoRef.current.srcObject = stream;
      await videoRef.current.play();
      runningRef.current = true;
      setCamera("online");
      addEvent("Monitoring started");
      inferFrame();
    } catch (reason) {
      setCamera("error");
      setError(reason.name === "NotAllowedError" ? "Camera permission is blocked. Allow it in the browser, then try again." : "Camera is unavailable. Check that no other application is using it.");
    }
  };

  const resetSession = async () => {
    try {
      const response = await fetch(endpoint("/session/reset"), { method: "POST" });
      if (!response.ok) throw new Error();
      setResult(initialResult);
      previousStateRef.current = "WAITING";
      setEvents([]);
      addEvent("Session reset");
    } catch { setError("Could not reset the backend session. Check the API connection."); }
  };

  const ear = result.ear || {};
  return <main className={`monitor state-${result.state.toLowerCase()}`}>
    <header className="topbar"><div><span className="eyebrow">DROWSE-GUARD / LIVE SYSTEM</span><h1>Driver monitoring</h1></div><div className="actions"><span className={`connection ${api}`}>API {api}</span><button className="button ghost" onClick={resetSession}>Reset session</button><button className="button" disabled={camera === "starting"} onClick={camera === "online" ? stopMonitoring : startMonitoring}>{camera === "starting" ? "Starting camera" : camera === "online" ? "Stop monitoring" : "Start monitoring"}</button></div></header>
    {error && <div className="error" role="alert">{error}</div>}
    <section className="monitor-grid"><section className="panel"><div className="heading"><span>Live camera</span><small>{camera === "online" ? "FRAME UPLOAD ACTIVE" : camera === "starting" ? "REQUESTING CAMERA" : "CAMERA STANDBY"}</small></div><div className="video"><video ref={videoRef} autoPlay muted playsInline/><div><span>CAM_01</span><span>{result.processing_ms ? `${result.processing_ms} ms inference` : "awaiting frame"}</span></div></div><canvas ref={canvasRef} hidden/><p className="disclaimer">AI-assisted monitoring. Not a substitute for safe driving practices.</p></section>
    <aside className="stack"><section className="panel"><div className="heading"><span>Driver state</span><small>{result.face_count === 1 ? "FACE DETECTED" : "ANALYSIS"}</small></div><strong className="state">{stateLabel(result.state)}</strong><p>{result.message}</p><Probability label="Drowsiness" value={result.drowsy_probability}/><Probability label="Alertness" value={result.alert_probability}/><p className="recommendation">{result.recommendation}</p></section><section className="panel"><div className="heading"><span>Face analysis</span><small>MEDIAPIPE</small></div><dl><Metric label="Face" value={result.face_count === 1 ? "Detected" : "N/A"}/><Metric label="Average EAR" value={ear.average?.toFixed(3) ?? "N/A"}/><Metric label="Left / right" value={ear.left ? `${ear.left.toFixed(3)} / ${ear.right.toFixed(3)}` : "N/A"}/><Metric label="Eye closure" value={`${ear.eyes_closed_for ?? 0}s`}/><Metric label="Blinks" value={ear.blink_count ?? "N/A"}/></dl></section></aside></section>
    <section className="bottom"><section className="panel"><div className="heading"><span>Model analysis</span><small>{model}</small></div><dl className="model"><Metric label="Model" value="MobileNetV2"/><Metric label="Input" value="224 × 224 RGB"/><Metric label="Classifier" value="Binary sigmoid"/><Metric label="Framework" value="TensorFlow / Keras"/><Metric label="Mapping" value="Drowsy 0 · Non-drowsy 1"/></dl></section><section className="panel"><div className="heading"><span>Session events</span><small>REAL EVENTS</small></div><ol>{events.length ? events.map((item) => <li key={item.id}><time>{item.time}</time>{item.text}</li>) : <li>Events appear once monitoring begins.</li>}</ol></section></section>
  </main>;
}

