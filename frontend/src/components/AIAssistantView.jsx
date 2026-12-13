import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Bot,
  Camera,
  CheckCircle2,
  ImagePlus,
  LocateFixed,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { SUPPORTED_LANGS } from "../i18n";
import { dashboardApi } from "../services/api";

const ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_IMAGE_BYTES = 8 * 1024 * 1024;

function formatDuration(sec) {
  const m = String(Math.floor(sec / 60)).padStart(2, "0");
  const s = String(sec % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export default function AIAssistantView({
  user = null,
  drains = [],
  contextData = {},
  isDocked = true,
  isOpenMobile = false,
  onCloseMobile = null,
  onReportSubmitted = null,
}) {
  const { t, i18n } = useTranslation();
  const isCitizen = user?.role === "Citizen";
  const canAttachPhotos = Boolean(user && !isCitizen);

  const [activeMode, setActiveMode] = useState("report"); // "report" | "ask"
  const [assistantLang, setAssistantLang] = useState(i18n.language || "en");
  const [autoSpeak, setAutoSpeak] = useState(true);

  // Voice capture state (shared timer & recording refs)
  const [recording, setRecording] = useState(false);
  const [recSeconds, setRecSeconds] = useState(0);
  const [processingSpeech, setProcessingSpeech] = useState(false);
  const [voiceNote, setVoiceNote] = useState("");
  const [voiceError, setVoiceError] = useState("");
  const [speechBackendConfigured, setSpeechBackendConfigured] = useState(false);

  // Guided voice report state
  const [transcript, setTranscript] = useState("");
  const [audioBlob, setAudioBlob] = useState(null);
  const [understanding, setUnderstanding] = useState(null);
  const [locationText, setLocationText] = useState("");
  const [selectedDrainId, setSelectedDrainId] = useState(contextData.selectedDrainId || "");
  const [gpsCoords, setGpsCoords] = useState(null); // { lat, lon } | null
  const [gpsStatusMsg, setGpsStatusMsg] = useState("");

  // Authorised staff/admin photo capture & upload state
  const [attachedImages, setAttachedImages] = useState([]); // [{ file, previewUrl }]
  const [cameraOpen, setCameraOpen] = useState(false);
  const [cameraError, setCameraError] = useState("");

  // Submission & persistent confirmation state
  const [submittingReport, setSubmittingReport] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [savedReportResult, setSavedReportResult] = useState(null);

  // Ask-AI conversation state
  const [askInput, setAskInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [sendingQuery, setSendingQuery] = useState(false);

  const recognitionRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const liveTranscriptRef = useRef("");
  const stopSafetyTimerRef = useRef(null);
  const finishedCaptureRef = useRef(false);
  const recErrorRef = useRef("");
  const chatEndRef = useRef(null);
  const videoRef = useRef(null);
  const cameraStreamRef = useRef(null);
  const uploadInputRef = useRef(null);
  const mobileCameraInputRef = useRef(null);

  useEffect(() => {
    dashboardApi
      .getAssistantLanguages()
      .then((res) => setSpeechBackendConfigured(Boolean(res?.speech_backend_configured)))
      .catch(() => {});
  }, []);

  useEffect(() => {
    setAssistantLang(i18n.language || "en");
  }, [i18n.language]);

  useEffect(() => {
    if (contextData.selectedDrainId) {
      setSelectedDrainId(contextData.selectedDrainId);
    }
  }, [contextData.selectedDrainId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (stopSafetyTimerRef.current) clearTimeout(stopSafetyTimerRef.current);
      if (recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch {}
      }
      if (cameraStreamRef.current) {
        cameraStreamRef.current.getTracks().forEach((tr) => tr.stop());
      }
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    };
  }, []);

  const currentLangMeta = SUPPORTED_LANGS.find((l) => l.code === assistantLang) || SUPPORTED_LANGS[0];
  const quickPrompts = t("ai.prompts", { returnObjects: true }) || [];

  function speakText(text, langCode) {
    if (!text || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    const meta = SUPPORTED_LANGS.find((l) => l.code === langCode) || SUPPORTED_LANGS[0];
    utter.lang = meta.locale;
    const voices = window.speechSynthesis.getVoices();
    const match = voices.find((v) => v.lang.toLowerCase().startsWith(langCode));
    if (match) utter.voice = match;
    window.speechSynthesis.speak(utter);
  }

  async function analyzeRecognisedTranscript(text, opts = {}) {
    const clean = (text || "").trim();
    if (!clean) return;
    setProcessingSpeech(true);
    setVoiceError("");
    try {
      const res = await dashboardApi.understandVoiceReport({
        transcript: clean,
        language: assistantLang,
        location_text: opts.locationText ?? (locationText || undefined),
        latitude: opts.lat ?? gpsCoords?.lat ?? undefined,
        longitude: opts.lon ?? gpsCoords?.lon ?? undefined,
        drain_id: opts.drainId ?? (selectedDrainId || undefined),
      });
      if (!res.valid) {
        setVoiceError(res.error || t("voiceReport.noSpeechErr"));
        return;
      }
      setUnderstanding(res);
      if (res.detected_language && res.detected_language !== assistantLang) {
        setAssistantLang(res.detected_language);
      }
      if (res.matched_drain_id && !selectedDrainId) {
        setSelectedDrainId(res.matched_drain_id);
      }
      if (res.inferred_location && !locationText) {
        setLocationText(res.inferred_location);
      }
      if (autoSpeak && opts.speak !== false) {
        speakText(`${res.repeat_back_speech} ${res.next_steps_speech}`, res.detected_language);
      }
    } catch (err) {
      setVoiceError(err.message);
    } finally {
      setProcessingSpeech(false);
    }
  }

  function formatSpeechError(errCode) {
    if (errCode === "not-allowed" || errCode === "service-not-allowed") {
      return "Microphone permission is blocked. Click the lock/tune icon near the browser address bar, allow Microphone, and try again.";
    }
    if (errCode === "audio-capture") {
      return "No active microphone input detected. Check Windows sound input settings or close other apps using the mic.";
    }
    if (errCode === "network") {
      return "Browser speech recognition service is unavailable here. Use Google Chrome over HTTPS (or localhost) with internet access, OR set OPENAI_API_KEY / GEMINI_API_KEY on the server.";
    }
    if (errCode === "no-speech") {
      return t("voiceReport.noSpeechErr");
    }
    return `${t("voiceReport.noSpeechErr")} (${errCode})`;
  }

  async function finishRecording(capturedAudioBlob, capturedSpeechText) {
    if (finishedCaptureRef.current) return;
    finishedCaptureRef.current = true;
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (stopSafetyTimerRef.current) {
      clearTimeout(stopSafetyTimerRef.current);
      stopSafetyTimerRef.current = null;
    }
    setRecording(false);
    setProcessingSpeech(false);

    let finalText = (capturedSpeechText || "").trim();

    // Only call backend /api/assistant/transcribe when MediaRecorder captured audio AND Web Speech produced no text
    if (!finalText && capturedAudioBlob && capturedAudioBlob.size > 0) {
      setProcessingSpeech(true);
      try {
        const fd = new FormData();
        fd.append("language", assistantLang);
        fd.append("audio", capturedAudioBlob, "voice.webm");
        const stt = await dashboardApi.transcribeAudio(fd);
        if (stt.available && stt.transcript) {
          finalText = stt.transcript.trim();
        } else if (stt.message) {
          setVoiceError(stt.message);
        }
      } catch (err) {
        setVoiceError(err.message);
      } finally {
        setProcessingSpeech(false);
      }
    }

    if (activeMode === "ask") {
      if (!finalText) {
        if (!recErrorRef.current) setVoiceError((prev) => prev || t("voiceReport.noSpeechErr"));
        return;
      }
      setVoiceError("");
      setAskInput(finalText);
      setVoiceNote(t("ai.editHint"));
      return;
    }

    if (!finalText) {
      if (!recErrorRef.current) setVoiceError((prev) => prev || t("voiceReport.noSpeechErr"));
      return;
    }

    setVoiceError("");
    setVoiceNote("");
    setTranscript(finalText);
    await analyzeRecognisedTranscript(finalText);
  }

  async function startMediaRecorderCapture() {
    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceError("Audio capture is not supported in this browser.");
      return false;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      const preferredMime =
        typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported("audio/webm")
          ? "audio/webm"
          : "";
      const mr = preferredMime ? new MediaRecorder(stream, { mimeType: preferredMime }) : new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };
      mr.onstop = () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = chunksRef.current.length ? new Blob(chunksRef.current, { type: mr.mimeType || "audio/webm" }) : null;
        if (blob) setAudioBlob(blob);
        finishRecording(blob, liveTranscriptRef.current);
      };
      mediaRecorderRef.current = mr;
      mr.start(250);
      setRecording(true);
      setVoiceNote(`${t("voiceReport.recording")} (${currentLangMeta.label})`);
      if (!timerRef.current) {
        timerRef.current = setInterval(() => setRecSeconds((s) => s + 1), 1000);
      }
      return true;
    } catch (err) {
      if (err?.name === "NotAllowedError" || err?.name === "PermissionDeniedError") {
        setVoiceError(formatSpeechError("not-allowed"));
      } else if (err?.name === "NotFoundError" || err?.name === "DevicesNotFoundError") {
        setVoiceError(formatSpeechError("audio-capture"));
      } else {
        setVoiceError(err?.message || "Could not access microphone.");
      }
      return false;
    }
  }

  function startVoiceCapture() {
    setVoiceError("");
    setVoiceNote("");
    setSubmitError("");
    liveTranscriptRef.current = "";
    finishedCaptureRef.current = false;
    recErrorRef.current = "";
    setRecSeconds(0);

    if (!window.isSecureContext) {
      setVoiceError("Microphone access requires a secure HTTPS connection (or localhost for local development).");
      return;
    }

    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRec) {
      if (!speechBackendConfigured) {
        setVoiceError(
          "Web Speech API is not supported in this browser. Open this app in Google Chrome over HTTPS, OR configure OPENAI_API_KEY / GEMINI_API_KEY on the server."
        );
        return;
      }
      startMediaRecorderCapture();
      return;
    }

    // Start Chrome Web Speech API synchronously inside the click gesture (no competing MediaRecorder stream)
    try {
      const rec = new SpeechRec();
      rec.lang = currentLangMeta.locale;
      rec.interimResults = true;
      rec.continuous = true;
      rec.maxAlternatives = 1;

      rec.onstart = () => {
        setRecording(true);
        setVoiceNote(`${t("voiceReport.recording")} (${currentLangMeta.label})`);
        if (!timerRef.current) {
          timerRef.current = setInterval(() => setRecSeconds((s) => s + 1), 1000);
        }
      };

      rec.onresult = (event) => {
        let finalPart = "";
        let interimPart = "";
        for (let i = 0; i < event.results.length; i += 1) {
          const seg = event.results[i][0]?.transcript || "";
          if (event.results[i].isFinal) {
            finalPart += (finalPart ? " " : "") + seg;
          } else {
            interimPart += (interimPart ? " " : "") + seg;
          }
        }
        const combined = [finalPart, interimPart].filter(Boolean).join(" ").trim();
        liveTranscriptRef.current = combined;
        if (activeMode === "ask") setAskInput(combined);
        else setTranscript(combined);
      };

      rec.onerror = async (ev) => {
        const code = ev?.error || "unknown";
        // If Chrome hits network error (e.g., offline/embedded preview) and server STT IS configured, fall back seamlessly
        if ((code === "network" || code === "service-not-allowed") && speechBackendConfigured) {
          recErrorRef.current = "";
          try { rec.abort(); } catch {}
          finishedCaptureRef.current = false;
          setVoiceNote("Switching to server Speech-to-Text...");
          await startMediaRecorderCapture();
          return;
        }
        if (code !== "aborted") {
          recErrorRef.current = code;
          setVoiceError(formatSpeechError(code));
        }
      };

      rec.onend = () => {
        // Only finalize if MediaRecorder isn't actively recording a fallback capture
        if (!mediaRecorderRef.current || mediaRecorderRef.current.state === "inactive") {
          finishRecording(null, liveTranscriptRef.current);
        }
      };

      recognitionRef.current = rec;
      rec.start();
    } catch (err) {
      if (speechBackendConfigured) {
        startMediaRecorderCapture();
      } else {
        setVoiceError(err?.message || formatSpeechError("audio-capture"));
      }
    }
  }

  function stopVoiceCapture() {
    setProcessingSpeech(true);
    setRecording(false);
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
      return;
    }

    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        finishRecording(null, liveTranscriptRef.current);
        return;
      }
      // Give Chrome up to 1.2s to emit final onresult + onend before finalizing
      stopSafetyTimerRef.current = setTimeout(() => {
        finishRecording(null, liveTranscriptRef.current);
      }, 1200);
      return;
    }

    finishRecording(null, liveTranscriptRef.current);
  }

  function handleRequestGps() {
    setGpsStatusMsg("");
    if (!navigator.geolocation) {
      setGpsStatusMsg(t("voiceReport.gpsDenied"));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const coords = {
          lat: Number(pos.coords.latitude.toFixed(5)),
          lon: Number(pos.coords.longitude.toFixed(5)),
        };
        setGpsCoords(coords);
        setGpsStatusMsg(`${t("voiceReport.gpsCaptured")}: ${coords.lat}, ${coords.lon}`);
        if (transcript.trim()) {
          await analyzeRecognisedTranscript(transcript, { lat: coords.lat, lon: coords.lon, speak: false });
        }
      },
      () => {
        setGpsCoords(null);
        setGpsStatusMsg(t("voiceReport.gpsDenied"));
      },
      { enableHighAccuracy: true, timeout: 6000 }
    );
  }

  async function openCamera() {
    setCameraError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      mobileCameraInputRef.current?.click();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      cameraStreamRef.current = stream;
      setCameraOpen(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play().catch(() => {});
        }
      }, 60);
    } catch {
      mobileCameraInputRef.current?.click();
    }
  }

  function closeCamera() {
    if (cameraStreamRef.current) {
      cameraStreamRef.current.getTracks().forEach((tr) => tr.stop());
      cameraStreamRef.current = null;
    }
    setCameraOpen(false);
  }

  function capturePhotoFromStream() {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) return;
      const file = new File([blob], `camera_${Date.now()}.jpg`, { type: "image/jpeg" });
      const previewUrl = URL.createObjectURL(blob);
      setAttachedImages((prev) => [...prev.slice(0, 4), { file, previewUrl }]);
      closeCamera();
    }, "image/jpeg", 0.9);
  }

  function handleFileSelected(fileList) {
    setCameraError("");
    const valid = [];
    for (const file of Array.from(fileList || [])) {
      if (!ALLOWED_IMAGE_TYPES.includes(file.type) && !/\.(jpe?g|png|webp)$/i.test(file.name)) {
        setCameraError("Unsupported image format. Please choose JPG, PNG, or WEBP.");
        continue;
      }
      if (file.size > MAX_IMAGE_BYTES) {
        setCameraError("Image exceeds 8 MB limit.");
        continue;
      }
      valid.push({ file, previewUrl: URL.createObjectURL(file) });
    }
    if (valid.length) {
      setAttachedImages((prev) => [...prev, ...valid].slice(0, 5));
    }
  }

  function removeAttachedImage(idx) {
    setAttachedImages((prev) => prev.filter((_, i) => i !== idx));
  }

  async function handleConfirmSubmitReport(e) {
    e.preventDefault();
    if (submittingReport) return;
    setSubmitError("");

    const finalTranscript = transcript.trim();
    const finalLoc = locationText.trim() || (gpsCoords ? `GPS ${gpsCoords.lat}, ${gpsCoords.lon}` : "");
    if (!finalTranscript) {
      setSubmitError(t("voiceReport.noSpeechErr"));
      return;
    }
    if (!finalLoc || finalLoc.length < 2) {
      setSubmitError(t("voiceReport.gpsDenied"));
      return;
    }

    setSubmittingReport(true);
    try {
      const fd = new FormData();
      fd.append("reporter_name", user?.full_name || "Citizen Reporter");
      fd.append("location_text", finalLoc);
      fd.append("description", finalTranscript);
      fd.append("voice_transcript", finalTranscript);
      fd.append("normalised_description", understanding?.normalised_summary || "");
      fd.append("issue_type", understanding?.issue_type || "surface_waterlogging");
      fd.append("severity_reported", understanding?.severity_reported || "moderate");
      fd.append("language", understanding?.detected_language || assistantLang);
      if (selectedDrainId) fd.append("drain_id", selectedDrainId);
      if (gpsCoords) {
        fd.append("latitude", String(gpsCoords.lat));
        fd.append("longitude", String(gpsCoords.lon));
      }
      if (audioBlob) fd.append("audio", audioBlob, "voice_report.webm");
      if (canAttachPhotos && attachedImages.length) {
        attachedImages.forEach((img) => fd.append("photos", img.file));
      }

      const res = await dashboardApi.submitReport(fd);
      setSavedReportResult(res);
      if (autoSpeak && understanding?.next_steps_speech) {
        const savedAnnouncement = `${res.report.report_code} — ${t("voiceReport.savedTitle")}. ${understanding.next_steps_speech}`;
        speakText(savedAnnouncement, res.report.language || assistantLang);
      }
      if (onReportSubmitted) await onReportSubmitted(res);
    } catch (err) {
      if (err.status === 409) {
        setSubmitError(t("voiceReport.duplicateErr"));
      } else {
        setSubmitError(err.message);
      }
    } finally {
      setSubmittingReport(false);
    }
  }

  function resetVoiceReportForm() {
    setTranscript("");
    setAudioBlob(null);
    setUnderstanding(null);
    setLocationText("");
    setGpsCoords(null);
    setGpsStatusMsg("");
    setAttachedImages([]);
    setSavedReportResult(null);
    setSubmitError("");
    setVoiceError("");
    setVoiceNote("");
  }

  async function sendAskQuery(questionText) {
    const q = questionText.trim();
    if (!q) return;
    setActiveMode("ask");
    setMessages((prev) => [...prev, { role: "user", text: q, language: assistantLang }]);
    setAskInput("");
    setSendingQuery(true);
    try {
      const res = await dashboardApi.queryAssistant({
        message: q,
        language: assistantLang,
        drain_id: selectedDrainId || contextData.selectedDrainId || undefined,
        report_id: savedReportResult?.report?.id || contextData.selectedReportId || undefined,
        alert_id: contextData.selectedAlertId || undefined,
        current_view: contextData.currentView || undefined,
        active_scenario: contextData.activeScenario || undefined,
      });

      if (res.language && res.language !== assistantLang) {
        setAssistantLang(res.language);
      }
      setMessages((prev) => [...prev, { role: "assistant", text: res.reply, language: res.language }]);
      if (autoSpeak) speakText(res.reply, res.language);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "assistant", text: err.message, language: assistantLang }]);
    } finally {
      setSendingQuery(false);
    }
  }

  const contextTags = [];
  if (selectedDrainId || contextData.selectedDrainId) contextTags.push(selectedDrainId || contextData.selectedDrainId);
  if (contextData.activeScenario) contextTags.push(t("nav.scenarioSimulation"));
  if (savedReportResult?.report?.report_code) contextTags.push(savedReportResult.report.report_code);

  return (
    <aside className={`ai-dock ${isOpenMobile ? "open" : ""}`} aria-label={t("voiceReport.title")}>
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <div className="icon-box" style={{ width: 32, height: 32, marginBottom: 0 }}>
            <Bot size={17} />
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: "0.92rem" }}>{t("voiceReport.title")}</div>
            <div style={{ fontSize: "0.69rem", color: "var(--muted)" }}>{t("voiceReport.sub")}</div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
          <select
            className="input-control"
            aria-label={t("voiceReport.langActive")}
            style={{ width: "auto", padding: "4px 7px", fontSize: "0.74rem" }}
            value={assistantLang}
            onChange={(e) => {
              const code = e.target.value;
              setAssistantLang(code);
              i18n.changeLanguage(code);
            }}
          >
            {SUPPORTED_LANGS.map((l) => (
              <option key={l.code} value={l.code}>{l.label}</option>
            ))}
          </select>
          {onCloseMobile && (
            <button type="button" className="mobile-menu-btn" onClick={onCloseMobile} aria-label={t("common.close")}>
              <X size={16} />
            </button>
          )}
        </div>
      </div>

      {/* Mode Switcher: Voice Report vs Ask AI + AutoSpeak */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, marginBottom: 8 }}>
        <div className="lang-pills">
          <button
            type="button"
            className={`lang-pill-btn ${activeMode === "report" ? "active" : ""}`}
            onClick={() => setActiveMode("report")}
          >
            {t("voiceReport.tabReport")}
          </button>
          <button
            type="button"
            className={`lang-pill-btn ${activeMode === "ask" ? "active" : ""}`}
            onClick={() => setActiveMode("ask")}
          >
            {t("voiceReport.tabAsk")}
          </button>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: "0.7rem", color: "var(--aqua)" }}>
          <span>{currentLangMeta.short}</span>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            style={{ padding: "2px 6px" }}
            onClick={() => setAutoSpeak((v) => !v)}
            title={t("ai.autoSpeak")}
          >
            {autoSpeak ? <Volume2 size={13} color="#A98BFF" /> : <VolumeX size={13} />}
          </button>
          {activeMode === "ask" && (
            <button type="button" className="btn btn-ghost btn-sm" style={{ padding: "2px 6px" }} onClick={() => setMessages([])} title={t("ai.clear")}>
              <Trash2 size={12} />
            </button>
          )}
        </div>
      </div>

      {/* Glowing Mic Hero Section */}
      <div className="ai-mic-card">
        <div className={`voice-wave ${recording ? "active" : ""}`}>
          <span /><span /><span /><span /><span />
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <button
            type="button"
            onClick={recording ? stopVoiceCapture : startVoiceCapture}
            aria-label={recording ? t("voiceReport.stopRec") : t("voiceReport.startRec")}
            style={{
              width: 54,
              height: 54,
              borderRadius: "50%",
              border: recording ? "2px solid #F87171" : "2px solid #D9BFFF",
              background: recording
                ? "linear-gradient(135deg, #F87171, #DC2626)"
                : "linear-gradient(135deg, #D9BFFF, #A98BFF, #B65CFF)",
              color: "#100B24",
              display: "grid",
              placeItems: "center",
              cursor: "pointer",
              boxShadow: recording ? "0 0 22px rgba(248,113,113,0.6)" : "0 0 24px rgba(182,92,255,0.52)",
            }}
          >
            {recording ? <MicOff size={22} /> : <Mic size={22} />}
          </button>
          <div>
            <div style={{ fontSize: "0.78rem", fontWeight: 700, color: recording ? "#F87171" : "var(--soft-white)" }}>
              {recording ? t("voiceReport.stopRec") : t("voiceReport.startRec")}
            </div>
            <div style={{ fontSize: "0.71rem", color: "var(--muted)" }}>
              {recording
                ? `${t("voiceReport.duration")}: ${formatDuration(recSeconds)}`
                : processingSpeech
                ? t("voiceReport.processing")
                : `${t("voiceReport.langActive")}: ${currentLangMeta.label}`}
            </div>
          </div>
        </div>
        {voiceNote && <div style={{ fontSize: "0.71rem", color: "var(--aqua)", textAlign: "center" }}>{voiceNote}</div>}
        {voiceError && <div style={{ fontSize: "0.71rem", color: "#F87171", textAlign: "center" }}>{voiceError}</div>}
      </div>

      {/* Main Body: Voice Report Guided Flow OR Ask AI Chat */}
      <div style={{ flex: 1, minHeight: 0, overflowY: activeMode === "report" ? "auto" : "hidden", paddingRight: 2, display: "flex", flexDirection: "column", gap: 8 }}>
        {activeMode === "report" ? (
          savedReportResult ? (
            <div className="activity-item" style={{ border: "1px solid rgba(169, 139, 255, 0.48)", background: "rgba(169, 139, 255, 0.14)" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, color: "#D9BFFF", fontWeight: 700, marginBottom: 6 }}>
                <CheckCircle2 size={16} /> {t("voiceReport.savedTitle")}
              </div>
              <div style={{ fontSize: "0.79rem", display: "grid", gap: 4 }}>
                <div><strong>{t("voiceReport.reportId")}:</strong> {savedReportResult.report.report_code}</div>
                <div><strong>{t("voiceReport.submittedAt")}:</strong> {new Date(savedReportResult.report.created_at).toLocaleString()}</div>
                <div><strong>{t("reports.colLocation")}:</strong> {savedReportResult.report.location_text}</div>
                <div><strong>{t("reports.category")}:</strong> {savedReportResult.report.issue_type.replaceAll("_", " ")}</div>
                <div>
                  <strong>{t("voiceReport.currentStatus")}:</strong>{" "}
                  <span className="pill" style={{ background: "rgba(56,189,248,0.16)", color: "#38BDF8" }}>
                    {t(`common.reportStatus.${savedReportResult.report.status}`, savedReportResult.report.status)}
                  </span>
                </div>
                {savedReportResult.report.image_analysis?.observation && (
                  <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 4 }}>
                    {savedReportResult.report.image_analysis.observation}
                  </div>
                )}
              </div>

              <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 10 }}>
                {understanding && (
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={() => speakText(`${understanding.repeat_back_speech} ${understanding.next_steps_speech}`, assistantLang)}
                  >
                    <Volume2 size={13} /> {t("voiceReport.replayVoice")}
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-aqua btn-sm"
                  onClick={() =>
                    sendAskQuery(
                      `What is the status of my report ${savedReportResult.report.report_code}?`
                    )
                  }
                >
                  {t("voiceReport.askStatusBtn")}
                </button>
                <button type="button" className="btn btn-ghost btn-sm" onClick={resetVoiceReportForm}>
                  <RotateCcw size={13} /> {t("voiceReport.resetNew")}
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleConfirmSubmitReport} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {/* Recognised Transcript Box (always shown so user sees speech capture / staff can type or edit) */}
              <div className="activity-item" style={{ padding: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
                  <label htmlFor="voice-transcript-box" style={{ fontSize: "0.75rem", fontWeight: 700, color: "var(--aqua)" }}>
                    {t("voiceReport.transcriptLabel")}
                  </label>
                  {transcript.trim() && (
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "2px 6px", fontSize: "0.7rem" }}
                      onClick={() => analyzeRecognisedTranscript(transcript)}
                    >
                      <Bot size={12} /> {t("common.apply")}
                    </button>
                  )}
                </div>
                <textarea
                  id="voice-transcript-box"
                  rows={3}
                  className="input-control"
                  style={{ fontSize: "0.8rem", padding: "7px 9px" }}
                  placeholder={t("voiceReport.transcriptHint")}
                  value={transcript}
                  readOnly={isCitizen && !transcript}
                  onChange={(e) => setTranscript(e.target.value)}
                />
              </div>

              {/* Repeat Back & Next Steps Understanding */}
              {understanding && (
                <div className="activity-item" style={{ padding: 10, borderColor: "rgba(169, 139, 255, 0.42)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
                    <strong style={{ fontSize: "0.75rem", color: "var(--aqua)" }}>{t("voiceReport.understoodHeading")}</strong>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      style={{ padding: "2px 7px", fontSize: "0.69rem" }}
                      onClick={() =>
                        speakText(
                          `${understanding.repeat_back_speech} ${understanding.next_steps_speech}`,
                          understanding.detected_language
                        )
                      }
                    >
                      <Volume2 size={11} /> {t("voiceReport.replayVoice")}
                    </button>
                  </div>
                  <div style={{ fontSize: "0.77rem", marginBottom: 6 }}>{understanding.repeat_back_speech}</div>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 6 }}>
                    <span className="pill" style={{ fontSize: "0.65rem" }}>{understanding.issue_label}</span>
                    <span className="pill" style={{ fontSize: "0.65rem" }}>{understanding.severity_label}</span>
                  </div>
                  <div style={{ fontSize: "0.73rem", color: "var(--muted)", borderTop: "1px solid rgba(255,255,255,0.08)", paddingTop: 6 }}>
                    <strong style={{ color: "var(--soft-white)" }}>{t("voiceReport.nextStepsHeading")}: </strong>
                    {understanding.next_steps_speech}
                  </div>
                </div>
              )}

              {/* Location Identification (GPS + Confirm/Edit) */}
              <div className="activity-item" style={{ padding: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                  <strong style={{ fontSize: "0.75rem", color: "var(--aqua)" }}>{t("voiceReport.locationHeading")}</strong>
                  <button type="button" className="btn btn-outline btn-sm" style={{ padding: "3px 8px", fontSize: "0.7rem" }} onClick={handleRequestGps}>
                    <LocateFixed size={12} /> {t("voiceReport.useGps")}
                  </button>
                </div>
                {gpsStatusMsg && (
                  <div style={{ fontSize: "0.71rem", color: gpsCoords ? "#38BDF8" : "#FBBF24", marginBottom: 6 }}>
                    {gpsStatusMsg}
                  </div>
                )}
                <input
                  type="text"
                  className="input-control"
                  style={{ padding: "6px 9px", fontSize: "0.79rem", marginBottom: 6 }}
                  placeholder={t("voiceReport.locationPlaceholder")}
                  value={locationText}
                  onChange={(e) => setLocationText(e.target.value)}
                />
                <select
                  className="input-control"
                  style={{ padding: "6px 9px", fontSize: "0.76rem" }}
                  value={selectedDrainId}
                  onChange={(e) => setSelectedDrainId(e.target.value)}
                >
                  <option value="">{t("voiceReport.selectDrainOptional")}</option>
                  {drains.map((d) => (
                    <option key={d.id} value={d.id}>{d.id} — {d.zone}</option>
                  ))}
                </select>
              </div>

              {/* Camera & Multi-Image Upload (Authorised Staff/Admin vs Citizen Notice) */}
              <div className="activity-item" style={{ padding: 10 }}>
                <strong style={{ fontSize: "0.75rem", color: "var(--aqua)", display: "block", marginBottom: 6 }}>
                  {t("voiceReport.cameraHeading")}
                </strong>
                {canAttachPhotos ? (
                  <>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      <button type="button" className="btn btn-outline btn-sm" style={{ fontSize: "0.72rem" }} onClick={openCamera}>
                        <Camera size={13} /> {t("voiceReport.takePhoto")}
                      </button>
                      <button type="button" className="btn btn-outline btn-sm" style={{ fontSize: "0.72rem" }} onClick={() => uploadInputRef.current?.click()}>
                        <ImagePlus size={13} /> {t("voiceReport.uploadImage")}
                      </button>
                      <input
                        ref={uploadInputRef}
                        type="file"
                        accept="image/png,image/jpeg,image/webp"
                        multiple
                        style={{ display: "none" }}
                        onChange={(e) => handleFileSelected(e.target.files)}
                      />
                      <input
                        ref={mobileCameraInputRef}
                        type="file"
                        accept="image/*"
                        capture="environment"
                        style={{ display: "none" }}
                        onChange={(e) => handleFileSelected(e.target.files)}
                      />
                    </div>

                    {cameraOpen && (
                      <div style={{ marginTop: 8 }}>
                        <video ref={videoRef} autoPlay playsInline style={{ width: "100%", borderRadius: 8, background: "#000", maxHeight: 160 }} />
                        <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
                          <button type="button" className="btn btn-aqua btn-sm" onClick={capturePhotoFromStream}>
                            {t("voiceReport.capture")}
                          </button>
                          <button type="button" className="btn btn-ghost btn-sm" onClick={closeCamera}>
                            {t("common.cancel")}
                          </button>
                        </div>
                      </div>
                    )}

                    {cameraError && <div style={{ color: "#FCA5A5", fontSize: "0.71rem", marginTop: 6 }}>{cameraError}</div>}

                    {attachedImages.length > 0 && (
                      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
                        {attachedImages.map((img, idx) => (
                          <div key={idx} style={{ position: "relative", width: 72 }}>
                            <img src={img.previewUrl} alt={`Attachment ${idx + 1}`} style={{ width: 72, height: 56, objectFit: "cover", borderRadius: 6, border: "1px solid rgba(169,139,255,0.48)" }} />
                            <div style={{ display: "flex", gap: 2, marginTop: 3 }}>
                              <button type="button" className="btn btn-ghost btn-sm" style={{ padding: "1px 4px", fontSize: "0.62rem" }} onClick={() => { removeAttachedImage(idx); openCamera(); }}>
                                {t("voiceReport.retake")}
                              </button>
                              <button type="button" className="btn btn-ghost btn-sm" style={{ padding: "1px 4px", fontSize: "0.62rem", color: "#FCA5A5" }} onClick={() => removeAttachedImage(idx)}>
                                {t("voiceReport.removePhoto")}
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </>
                ) : (
                  <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>{t("voiceReport.citizenPhotoNote")}</div>
                )}
              </div>

              {submitError && <div className="form-error" style={{ marginBottom: 0 }}>{submitError}</div>}

              <button type="submit" className="btn btn-aqua btn-sm" disabled={submittingReport || !transcript.trim()}>
                {submittingReport ? t("voiceReport.submitting") : t("voiceReport.submitConfirm")}
              </button>
            </form>
          )
        ) : (
          /* Ask AI Tab */
          <>
            <div style={{ fontSize: "0.71rem", color: "var(--aqua)", flexShrink: 0 }}>
              {t("ai.contextLabel")}: {contextTags.length ? contextTags.join(" • ") : t(`nav.${contextData.currentView || "overview"}`)}
            </div>
            <div style={{ flex: 1, minHeight: 0, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8, paddingRight: 2 }}>
              {!messages.length ? (
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  <div className="activity-item" style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                    {t("ai.welcomeMsg")}
                  </div>
                  {Array.isArray(quickPrompts) &&
                    quickPrompts.map((q) => (
                      <button
                        key={q}
                        type="button"
                        className="btn btn-outline btn-sm"
                        style={{ justifyContent: "flex-start", textAlign: "left", fontSize: "0.73rem", padding: "6px 9px" }}
                        onClick={() => sendAskQuery(q)}
                      >
                        {q}
                      </button>
                    ))}
                </div>
              ) : (
                messages.map((m, idx) => (
                  <div
                    key={idx}
                    className={`activity-item ${m.role === "user" ? "ai-bubble-user" : "ai-bubble-bot"}`}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 3 }}>
                      <strong style={{ fontSize: "0.7rem", color: "var(--aqua)" }}>
                        {m.role === "user" ? "You" : "VRISHABHA AI"}
                      </strong>
                      {m.role === "assistant" && (
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          style={{ padding: "1px 4px" }}
                          onClick={() => speakText(m.text, m.language)}
                          aria-label={t("voiceReport.replayVoice")}
                        >
                          <Volume2 size={12} />
                        </button>
                      )}
                    </div>
                    <div style={{ fontSize: "0.79rem", whiteSpace: "pre-wrap" }}>{m.text}</div>
                  </div>
                ))
              )}
              <div ref={chatEndRef} />
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendAskQuery(askInput);
              }}
              style={{ display: "flex", gap: 6, marginTop: 6 }}
            >
              <input
                type="text"
                className="input-control"
                style={{ padding: "8px 10px", fontSize: "0.8rem" }}
                placeholder={t("ai.placeholder")}
                value={askInput}
                onChange={(e) => setAskInput(e.target.value)}
              />
              <button type="submit" className="btn btn-aqua btn-sm" disabled={sendingQuery || !askInput.trim()} aria-label={t("ai.send")}>
                <Send size={14} />
              </button>
            </form>
          </>
        )}
      </div>

      {/* Bottom 5-Language Quick Pills */}
      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 8, paddingTop: 6, borderTop: "1px solid rgba(255,255,255,0.08)" }}>
        {SUPPORTED_LANGS.map((l) => (
          <button
            key={l.code}
            type="button"
            className={`lang-pill-btn ${assistantLang === l.code ? "active" : ""}`}
            style={{ fontSize: "0.7rem", padding: "3px 6px" }}
            onClick={() => {
              setAssistantLang(l.code);
              i18n.changeLanguage(l.code);
            }}
          >
            {l.short}
          </button>
        ))}
      </div>
    </aside>
  );
}
