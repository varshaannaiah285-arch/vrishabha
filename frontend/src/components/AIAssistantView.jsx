import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Bot,
  Camera,
  CheckCircle2,
  ImagePlus,
  Loader2,
  LocateFixed,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Square,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { SUPPORTED_LANGS } from "../i18n";
import { apiUrl, dashboardApi } from "../services/api";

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
  externalAction = null,
}) {
  const { t, i18n } = useTranslation();
  const canAttachPhotos = Boolean(user);

  const [activeMode, setActiveMode] = useState("report"); // "report" | "ask"
  const [assistantLang, setAssistantLang] = useState(i18n.language || "en");
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [speechError, setSpeechError] = useState("");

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
  const [audioPreviewUrl, setAudioPreviewUrl] = useState("");
  const [understanding, setUnderstanding] = useState(null);
  const [locationText, setLocationText] = useState("");
  const [selectedDrainId, setSelectedDrainId] = useState(contextData.selectedDrainId || "");
  const [gpsCoords, setGpsCoords] = useState(null); // { lat, lon } | null
  const [gpsAddress, setGpsAddress] = useState("");
  const [gpsLoading, setGpsLoading] = useState(false);
  const [gpsError, setGpsError] = useState("");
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
  const latestAudioBlobRef = useRef(null);
  const recEndedRef = useRef(false);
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
  const askTextareaRef = useRef(null);
  const voicesRef = useRef([]);

  useEffect(() => {
    dashboardApi
      .getAssistantLanguages()
      .then((res) => setSpeechBackendConfigured(Boolean(res?.speech_backend_configured)))
      .catch(() => {});

    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      const syncVoices = () => {
        voicesRef.current = window.speechSynthesis.getVoices() || [];
      };
      syncVoices();
      window.speechSynthesis.onvoiceschanged = syncVoices;
    }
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

  function stopSpeaking() {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
  }

  function speakText(text, langCode) {
    setSpeechError("");
    if (!text) return;
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setSpeechError("Voice playback is not supported in this browser.");
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      const meta = SUPPORTED_LANGS.find((l) => l.code === langCode) || SUPPORTED_LANGS[0];
      utter.lang = meta.locale;
      utter.rate = 0.98;
      const voices = voicesRef.current?.length ? voicesRef.current : window.speechSynthesis.getVoices();
      const match = voices.find((v) => v.lang.toLowerCase().startsWith(langCode));
      if (match) utter.voice = match;
      utter.onstart = () => setIsSpeaking(true);
      utter.onend = () => setIsSpeaking(false);
      utter.onerror = (ev) => {
        setIsSpeaking(false);
        if (ev?.error && ev.error !== "interrupted" && ev.error !== "canceled") {
          setSpeechError(`Voice playback issue (${ev.error}). Text response remains visible above.`);
        }
      };
      setIsSpeaking(true);
      window.speechSynthesis.speak(utter);
    } catch (err) {
      setIsSpeaking(false);
      setSpeechError(err?.message || "Could not play spoken response.");
    }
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

    // Always send captured audio Blob to FastAPI /api/assistant/transcribe when Web Speech returned no text
    if (!finalText && capturedAudioBlob && capturedAudioBlob.size > 0) {
      setProcessingSpeech(true);
      try {
        const fd = new FormData();
        fd.append("language", assistantLang);
        fd.append("audio", capturedAudioBlob, "voice.webm");
        const stt = await dashboardApi.transcribeAudio(fd);
        if (stt.available && stt.transcript) {
          finalText = stt.transcript.trim();
        } else {
          setVoiceNote("Audio recorded and playable below. Edit/type description below (set OPENAI_API_KEY, GEMINI_API_KEY, or GROQ_API_KEY for server Speech-to-Text).");
          if (stt.message && speechBackendConfigured) {
            setVoiceError(stt.message);
          } else {
            setVoiceError("");
          }
          if (activeMode === "ask") {
            askTextareaRef.current?.focus();
          }
          return;
        }
      } catch (err) {
        setVoiceError(err.message);
        return;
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
      askTextareaRef.current?.focus();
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

  async function startMediaRecorderCapture({ finalizeOnStop = true } = {}) {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      if (finalizeOnStop) setVoiceError("Audio capture is not supported in this browser.");
      return false;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      const preferredMime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : MediaRecorder.isTypeSupported("audio/webm")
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
        latestAudioBlobRef.current = blob;
        if (blob) {
          setAudioBlob(blob);
          setAudioPreviewUrl((prevUrl) => {
            if (prevUrl) URL.revokeObjectURL(prevUrl);
            return URL.createObjectURL(blob);
          });
        }
        if (finalizeOnStop || (recEndedRef.current && !finishedCaptureRef.current)) {
          finishRecording(blob, liveTranscriptRef.current);
        }
      };
      mediaRecorderRef.current = mr;
      mr.start(250);
      if (finalizeOnStop) {
        setRecording(true);
        setVoiceNote(`${t("voiceReport.recording")} (${currentLangMeta.label})`);
        if (!timerRef.current) {
          timerRef.current = setInterval(() => setRecSeconds((s) => s + 1), 1000);
        }
      }
      return true;
    } catch (err) {
      if (finalizeOnStop) {
        if (err?.name === "NotAllowedError" || err?.name === "PermissionDeniedError") {
          setVoiceError(formatSpeechError("not-allowed"));
        } else if (err?.name === "NotFoundError" || err?.name === "DevicesNotFoundError") {
          setVoiceError(formatSpeechError("audio-capture"));
        } else {
          setVoiceError(err?.message || "Could not access microphone.");
        }
      }
      return false;
    }
  }

  function startVoiceCapture() {
    setVoiceError("");
    setVoiceNote("");
    setSubmitError("");
    liveTranscriptRef.current = "";
    latestAudioBlobRef.current = null;
    recEndedRef.current = false;
    finishedCaptureRef.current = false;
    recErrorRef.current = "";
    setRecSeconds(0);

    if (!window.isSecureContext) {
      setVoiceError("Microphone access requires a secure HTTPS connection (or localhost for local development).");
      return;
    }

    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRec) {
      startMediaRecorderCapture({ finalizeOnStop: true });
      return;
    }

    // Start Chrome Web Speech API synchronously inside the click gesture, plus background MediaRecorder for real audio capture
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
        startMediaRecorderCapture({ finalizeOnStop: false }).catch(() => {});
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
        if ((code === "network" || code === "service-not-allowed") && speechBackendConfigured) {
          recErrorRef.current = "";
          try { rec.abort(); } catch {}
          finishedCaptureRef.current = false;
          setVoiceNote("Switching to server Speech-to-Text...");
          if (!mediaRecorderRef.current || mediaRecorderRef.current.state === "inactive") {
            await startMediaRecorderCapture({ finalizeOnStop: true });
          }
          return;
        }
        if (code !== "aborted") {
          recErrorRef.current = code;
          setVoiceError(formatSpeechError(code));
        }
      };

      rec.onend = () => {
        recEndedRef.current = true;
        if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
          try {
            mediaRecorderRef.current.stop();
            // Let mr.onstop call finishRecording once the recorded audio Blob is ready
            return;
          } catch {}
        }
        finishRecording(latestAudioBlobRef.current, liveTranscriptRef.current);
      };

      recognitionRef.current = rec;
      rec.start();
    } catch (err) {
      startMediaRecorderCapture({ finalizeOnStop: true }).then((ok) => {
        if (!ok) setVoiceError(err?.message || formatSpeechError("audio-capture"));
      });
    }
  }

  function stopVoiceCapture() {
    setProcessingSpeech(true);
    setRecording(false);
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
          mediaRecorderRef.current.stop();
          return;
        }
        finishRecording(null, liveTranscriptRef.current);
        return;
      }
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        try { mediaRecorderRef.current.stop(); } catch {}
      }
      stopSafetyTimerRef.current = setTimeout(() => {
        finishRecording(null, liveTranscriptRef.current);
      }, 1200);
      return;
    }

    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
      return;
    }

    finishRecording(null, liveTranscriptRef.current);
  }

  function handleRequestGps(allowLowAccuracyFallback = true) {
    setGpsError("");
    if (!navigator.geolocation) {
      setGpsStatusMsg("");
      setGpsError(t("voiceReport.gpsDenied"));
      return;
    }
    setGpsLoading(true);
    setGpsStatusMsg(t("voiceReport.gpsDetecting"));
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const coords = {
          lat: Number(pos.coords.latitude.toFixed(5)),
          lon: Number(pos.coords.longitude.toFixed(5)),
        };
        setGpsCoords(coords);
        setGpsStatusMsg(`${t("voiceReport.gpsCaptured")}: ${coords.lat}, ${coords.lon}`);
        let resolvedAddress = "";
        let autoMatchedDrain = "";
        try {
          const geo = await dashboardApi.reverseGeocode(coords.lat, coords.lon);
          if (geo?.short_label || geo?.address) {
            resolvedAddress = geo.short_label || geo.address;
            setGpsAddress(resolvedAddress);
            setLocationText(resolvedAddress);
          } else if (!locationText.trim()) {
            setLocationText(`GPS (${coords.lat}, ${coords.lon})`);
          }
          if (geo?.nearest_drain?.drain_id && !selectedDrainId) {
            autoMatchedDrain = geo.nearest_drain.drain_id;
            setSelectedDrainId(autoMatchedDrain);
          }
        } catch {
          if (!locationText.trim()) {
            setLocationText(`GPS (${coords.lat}, ${coords.lon})`);
          }
        } finally {
          setGpsLoading(false);
        }

        if (transcript.trim()) {
          await analyzeRecognisedTranscript(transcript, {
            lat: coords.lat,
            lon: coords.lon,
            locationText: resolvedAddress || locationText,
            drainId: autoMatchedDrain || selectedDrainId,
            speak: false,
          });
        }
      },
      (err) => {
        if (err?.code === 3 && allowLowAccuracyFallback) {
          navigator.geolocation.getCurrentPosition(
            async (pos) => {
              const coords = {
                lat: Number(pos.coords.latitude.toFixed(5)),
                lon: Number(pos.coords.longitude.toFixed(5)),
              };
              setGpsCoords(coords);
              setGpsStatusMsg(`${t("voiceReport.gpsCaptured")}: ${coords.lat}, ${coords.lon}`);
              try {
                const geo = await dashboardApi.reverseGeocode(coords.lat, coords.lon);
                const resolved = geo?.short_label || geo?.address || "";
                if (resolved) {
                  setGpsAddress(resolved);
                  setLocationText(resolved);
                } else if (!locationText.trim()) {
                  setLocationText(`GPS (${coords.lat}, ${coords.lon})`);
                }
                if (geo?.nearest_drain?.drain_id && !selectedDrainId) {
                  setSelectedDrainId(geo.nearest_drain.drain_id);
                }
              } catch {
                if (!locationText.trim()) setLocationText(`GPS (${coords.lat}, ${coords.lon})`);
              } finally {
                setGpsLoading(false);
              }
            },
            (fallbackErr) => {
              setGpsLoading(false);
              setGpsStatusMsg("");
              setGpsCoords(null);
              setGpsAddress("");
              if (fallbackErr?.code === 1) {
                setGpsError("Location permission was denied. Allow GPS access in browser settings, click Retry GPS, or type your street/area manually below.");
              } else {
                setGpsError("GPS location unavailable or timed out. Click Retry GPS or enter your street/area manually below.");
              }
            },
            { enableHighAccuracy: false, timeout: 7000, maximumAge: 60000 }
          );
          return;
        }
        setGpsLoading(false);
        setGpsStatusMsg("");
        setGpsCoords(null);
        setGpsAddress("");
        if (err?.code === 1) {
          setGpsError("Location permission was denied. Allow GPS access in browser settings, click Retry GPS, or type your street/area manually below.");
        } else if (err?.code === 2) {
          setGpsError("Device GPS position is currently unavailable. Retry GPS or type your street/area manually below.");
        } else if (err?.code === 3) {
          setGpsError("GPS location request timed out. Click Retry GPS or enter your address manually below.");
        } else {
          setGpsError(t("voiceReport.gpsDenied"));
        }
      },
      { enableHighAccuracy: true, timeout: 6000, maximumAge: 30000 }
    );
  }

  useEffect(() => {
    if (!externalAction?.seq) return;
    if (externalAction.type === "camera") {
      setActiveMode("report");
      openCamera();
    } else if (externalAction.type === "mic") {
      if (recording) stopVoiceCapture();
      else startVoiceCapture();
    }
  }, [externalAction?.seq]);

  async function openCamera() {
    setCameraError("");
    setActiveMode("report");
    if (!canAttachPhotos) {
      setCameraError(t("voiceReport.citizenPhotoNote"));
      return;
    }
    if (!window.isSecureContext) {
      setCameraError("Camera access requires a secure HTTPS connection (or localhost for local development).");
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Live browser camera preview is unavailable here. Use Upload Image to select a photo.");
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
    } catch (err) {
      if (err?.name === "NotAllowedError" || err?.name === "PermissionDeniedError") {
        setCameraError("Camera permission was denied. Allow Camera in browser settings or use Upload Image below.");
      } else if (err?.name === "NotFoundError" || err?.name === "DevicesNotFoundError") {
        setCameraError("No camera device detected. You can still upload a photo file using Upload Image.");
      } else {
        setCameraError(err?.message || "Could not start device camera. Use Upload Image as a fallback.");
      }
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
    setAudioPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return "";
    });
    setUnderstanding(null);
    setLocationText("");
    setGpsCoords(null);
    setGpsAddress("");
    setGpsError("");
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

      {/* Section 1: Mode Switcher (Voice Report vs Ask AI) + Spoken Controls */}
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

        <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: "0.7rem", color: "#5E3F99" }}>
          <span>{currentLangMeta.short}</span>
          {isSpeaking && (
            <button
              type="button"
              className="btn btn-outline btn-sm"
              style={{ padding: "2px 7px", fontSize: "0.66rem", color: "#DC2626", borderColor: "#FCA5A5" }}
              onClick={stopSpeaking}
              aria-label={t("ai.stopSpeaking")}
              title={t("ai.stopSpeaking")}
            >
              <Square size={10} /> {t("ai.stop")}
            </button>
          )}
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            style={{ padding: "2px 6px" }}
            onClick={() => {
              if (autoSpeak) stopSpeaking();
              setAutoSpeak((v) => !v);
            }}
            title={t("ai.autoSpeak")}
          >
            {autoSpeak ? <Volume2 size={13} color="#7653B5" /> : <VolumeX size={13} />}
          </button>
          {activeMode === "ask" && (
            <button type="button" className="btn btn-ghost btn-sm" style={{ padding: "2px 6px" }} onClick={() => setMessages([])} title={t("ai.clear")}>
              <Trash2 size={12} />
            </button>
          )}
        </div>
      </div>

      {/* Section 2: Microphone Recording & Camera Quick Capture Dock */}
      <div className="ai-mic-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", width: "100%", marginBottom: 4 }}>
          <span
            className="pill"
            style={{
              fontSize: "0.62rem",
              background: recording ? "#FEE2E2" : "#FFFFFF",
              color: recording ? "#B91C1C" : "#5E3F99",
              borderColor: recording ? "#FCA5A5" : "#C9B5F5",
            }}
          >
            {recording ? t("voiceReport.micActive") : t("voiceReport.micInactive")}
          </span>
          <div className={`voice-wave ${recording ? "active" : ""}`}>
            <span /><span /><span /><span /><span />
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, width: "100%" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0, flex: 1 }}>
            <button
              type="button"
              onClick={recording ? stopVoiceCapture : startVoiceCapture}
              aria-label={recording ? t("voiceReport.stopRec") : t("voiceReport.startRec")}
              title={recording ? t("voiceReport.stopRec") : t("voiceReport.startRec")}
              style={{
                width: 48,
                height: 48,
                borderRadius: "50%",
                flexShrink: 0,
                border: recording ? "2px solid #DC2626" : "2px solid #C9B5F5",
                background: recording
                  ? "linear-gradient(135deg, #EF4444, #DC2626)"
                  : "linear-gradient(135deg, #7653B5, #5B6EE1)",
                color: "#FFFFFF",
                display: "grid",
                placeItems: "center",
                cursor: "pointer",
                boxShadow: recording ? "0 0 18px rgba(220,38,38,0.4)" : "0 6px 16px rgba(118,83,181,0.3)",
              }}
            >
              {recording ? <MicOff size={20} /> : <Mic size={20} />}
            </button>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: "0.78rem", fontWeight: 700, color: recording ? "#DC2626" : "#25213A" }}>
                {recording ? t("voiceReport.stopRec") : t("voiceReport.startRec")}
              </div>
              <div style={{ fontSize: "0.7rem", color: "#68627B", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                {recording
                  ? `${t("voiceReport.duration")}: ${formatDuration(recSeconds)}`
                  : processingSpeech
                  ? t("voiceReport.processing")
                  : `${t("voiceReport.langActive")}: ${currentLangMeta.label}`}
              </div>
            </div>
          </div>

          {/* Right-Side Camera Quick Capture Button */}
          <button
            type="button"
            onClick={() => {
              setActiveMode("report");
              cameraOpen ? closeCamera() : openCamera();
            }}
            aria-label={t("voiceReport.takePhoto")}
            title={t("voiceReport.takePhoto")}
            style={{
              width: 44,
              height: 44,
              borderRadius: "12px",
              flexShrink: 0,
              border: cameraOpen ? "2px solid #7653B5" : "1px solid #C9B5F5",
              background: cameraOpen ? "#7653B5" : "#FFFFFF",
              color: cameraOpen ? "#FFFFFF" : "#5E3F99",
              display: "grid",
              placeItems: "center",
              cursor: "pointer",
              position: "relative",
              boxShadow: "0 4px 12px rgba(118, 83, 181, 0.14)",
            }}
          >
            <Camera size={19} />
            {attachedImages.length > 0 && (
              <span
                style={{
                  position: "absolute",
                  top: -5,
                  right: -5,
                  background: "#7653B5",
                  color: "#FFFFFF",
                  fontSize: "0.62rem",
                  fontWeight: 700,
                  borderRadius: "999px",
                  padding: "1px 5px",
                }}
              >
                {attachedImages.length}
              </span>
            )}
          </button>
        </div>

        {audioPreviewUrl && !recording && (
          <audio controls src={audioPreviewUrl} style={{ width: "100%", height: 32, marginTop: 4 }} />
        )}
        {voiceNote && <div style={{ fontSize: "0.71rem", color: "#5E3F99", textAlign: "center" }}>{voiceNote}</div>}
        {voiceError && (
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
            <div style={{ fontSize: "0.71rem", color: "#DC2626", textAlign: "center" }}>{voiceError}</div>
            <button type="button" className="btn btn-outline btn-sm" style={{ padding: "2px 8px", fontSize: "0.68rem" }} onClick={startVoiceCapture}>
              <RotateCcw size={11} /> {t("voiceReport.retryMic")}
            </button>
          </div>
        )}
        {speechError && <div style={{ fontSize: "0.7rem", color: "#B45309", textAlign: "center" }}>{speechError}</div>}
        {cameraError && activeMode === "ask" && <div style={{ fontSize: "0.71rem", color: "#DC2626", textAlign: "center" }}>{cameraError}</div>}
      </div>

      {/* Main Body: Voice Report Guided Flow OR Ask AI Chat */}
      <div style={{ flex: 1, minHeight: 0, overflowY: activeMode === "report" ? "auto" : "hidden", paddingRight: 2, display: "flex", flexDirection: "column", gap: 10 }}>
        {activeMode === "report" ? (
          savedReportResult ? (
            <div className="activity-item" style={{ border: "1px solid #C9B5F5", background: "#F6F2FF" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, color: "#5E3F99", fontWeight: 700, marginBottom: 6 }}>
                <CheckCircle2 size={16} /> {t("voiceReport.savedTitle")}
              </div>
              <div style={{ fontSize: "0.79rem", display: "grid", gap: 4 }}>
                <div><strong>{t("voiceReport.reportId")}:</strong> {savedReportResult.report.report_code}</div>
                <div><strong>{t("voiceReport.submittedAt")}:</strong> {new Date(savedReportResult.report.created_at).toLocaleString()}</div>
                <div><strong>{t("reports.colLocation")}:</strong> {savedReportResult.report.location_text}</div>
                <div><strong>{t("reports.category")}:</strong> {savedReportResult.report.issue_type.replaceAll("_", " ")}</div>
                <div>
                  <strong>{t("voiceReport.currentStatus")}:</strong>{" "}
                  <span className="pill" style={{ background: "#EAE1FF", color: "#5E3F99", borderColor: "#C9B5F5" }}>
                    {t(`common.reportStatus.${savedReportResult.report.status}`, savedReportResult.report.status)}
                  </span>
                </div>
                {savedReportResult.report.image_analysis?.observation && (
                  <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 4 }}>
                    {savedReportResult.report.image_analysis.observation}
                  </div>
                )}
                {(savedReportResult.report.image_urls?.length ? savedReportResult.report.image_urls : savedReportResult.report.photo_url ? [savedReportResult.report.photo_url] : []).map((url, idx) => (
                  <img
                    key={idx}
                    src={apiUrl(url)}
                    alt={`Uploaded evidence ${idx + 1}`}
                    style={{ marginTop: 6, maxHeight: 130, borderRadius: 8, width: "100%", objectFit: "cover", border: "1px solid #C9B5F5" }}
                  />
                ))}
                {savedReportResult.report.audio_url && (
                  <audio controls src={apiUrl(savedReportResult.report.audio_url)} style={{ width: "100%", height: 32, marginTop: 4 }} />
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
                {isSpeaking && (
                  <button type="button" className="btn btn-outline btn-sm" onClick={stopSpeaking}>
                    <Square size={12} /> {t("ai.stopSpeaking")}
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
            <form onSubmit={handleConfirmSubmitReport} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {/* Section 3: GPS Location Identification */}
              <div className="activity-item" style={{ padding: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, marginBottom: 6 }}>
                  <strong style={{ fontSize: "0.75rem", color: "#5E3F99" }}>3. {t("voiceReport.locationHeading")}</strong>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    style={{ padding: "3px 8px", fontSize: "0.7rem" }}
                    disabled={gpsLoading}
                    onClick={handleRequestGps}
                  >
                    {gpsLoading ? <Loader2 size={12} /> : <LocateFixed size={12} />}
                    {gpsLoading ? t("voiceReport.gpsDetecting") : t("voiceReport.useGps")}
                  </button>
                </div>
                {gpsStatusMsg && (
                  <div style={{ fontSize: "0.71rem", color: "#5E3F99", fontWeight: 600, marginBottom: 4 }}>
                    {gpsStatusMsg}
                    {gpsAddress ? ` • ${gpsAddress}` : ""}
                  </div>
                )}
                {gpsError && (
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6, marginBottom: 6 }}>
                    <span style={{ fontSize: "0.71rem", color: "#DC2626" }}>{gpsError}</span>
                    <button type="button" className="btn btn-outline btn-sm" style={{ padding: "2px 6px", fontSize: "0.66rem", flexShrink: 0 }} onClick={handleRequestGps}>
                      {t("voiceReport.retryGps")}
                    </button>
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

              {/* Section 4: Camera & Photo Evidence (Available for Citizens & Staff) */}
              <div className="activity-item" style={{ padding: 10 }}>
                <strong style={{ fontSize: "0.75rem", color: "#5E3F99", display: "block", marginBottom: 4 }}>
                  4. {t("voiceReport.cameraHeading")}
                </strong>
                <div style={{ fontSize: "0.69rem", color: "var(--muted)", marginBottom: 6 }}>{t("voiceReport.citizenPhotoNote")}</div>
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
                    onChange={(e) => {
                      handleFileSelected(e.target.files);
                      e.target.value = "";
                    }}
                  />
                  <input
                    ref={mobileCameraInputRef}
                    type="file"
                    accept="image/*"
                    capture="environment"
                    style={{ display: "none" }}
                    onChange={(e) => {
                      handleFileSelected(e.target.files);
                      e.target.value = "";
                    }}
                  />
                </div>

                {cameraOpen && (
                  <div style={{ marginTop: 8 }}>
                    <video ref={videoRef} autoPlay playsInline style={{ width: "100%", borderRadius: 8, background: "#000", maxHeight: 165 }} />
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

                {cameraError && <div style={{ color: "#B91C1C", fontSize: "0.71rem", marginTop: 6 }}>{cameraError}</div>}

                {attachedImages.length > 0 && (
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
                    {attachedImages.map((img, idx) => (
                      <div key={idx} style={{ position: "relative", width: 76 }}>
                        <img src={img.previewUrl} alt={`Attachment ${idx + 1}`} style={{ width: 76, height: 58, objectFit: "cover", borderRadius: 6, border: "1px solid #C9B5F5" }} />
                        <div style={{ display: "flex", gap: 2, marginTop: 3 }}>
                          <button type="button" className="btn btn-ghost btn-sm" style={{ padding: "1px 4px", fontSize: "0.62rem" }} onClick={() => { removeAttachedImage(idx); openCamera(); }}>
                            {t("voiceReport.retake")}
                          </button>
                          <button type="button" className="btn btn-ghost btn-sm" style={{ padding: "1px 4px", fontSize: "0.62rem", color: "#DC2626" }} onClick={() => removeAttachedImage(idx)}>
                            {t("voiceReport.removePhoto")}
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Section 5: Editable Report Description / Recognised Speech + Understanding */}
              <div className="activity-item" style={{ padding: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
                  <label htmlFor="voice-transcript-box" style={{ fontSize: "0.75rem", fontWeight: 700, color: "#5E3F99" }}>
                    5. {t("voiceReport.transcriptLabel")}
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
                  style={{ fontSize: "0.8rem", padding: "7px 9px", resize: "vertical" }}
                  placeholder={t("voiceReport.transcriptHint")}
                  value={transcript}
                  onChange={(e) => setTranscript(e.target.value)}
                />

                {understanding && (
                  <div style={{ marginTop: 8, paddingTop: 8, borderTop: "1px solid #DDD3F8" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4, gap: 6 }}>
                      <strong style={{ fontSize: "0.74rem", color: "#5E3F99" }}>{t("voiceReport.understoodHeading")}</strong>
                      <div style={{ display: "flex", gap: 4 }}>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          style={{ padding: "2px 7px", fontSize: "0.68rem" }}
                          onClick={() =>
                            speakText(
                              `${understanding.repeat_back_speech} ${understanding.next_steps_speech}`,
                              understanding.detected_language
                            )
                          }
                        >
                          <Volume2 size={11} /> {t("voiceReport.replayVoice")}
                        </button>
                        {isSpeaking && (
                          <button type="button" className="btn btn-outline btn-sm" style={{ padding: "2px 6px", fontSize: "0.68rem" }} onClick={stopSpeaking}>
                            <Square size={10} />
                          </button>
                        )}
                      </div>
                    </div>
                    <div style={{ fontSize: "0.77rem", marginBottom: 6 }}>{understanding.repeat_back_speech}</div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 6 }}>
                      <span className="pill" style={{ fontSize: "0.65rem" }}>{understanding.issue_label}</span>
                      <span className="pill" style={{ fontSize: "0.65rem" }}>{understanding.severity_label}</span>
                    </div>
                    <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>
                      <strong style={{ color: "#25213A" }}>{t("voiceReport.nextStepsHeading")}: </strong>
                      {understanding.next_steps_speech}
                    </div>
                  </div>
                )}
              </div>

              {/* Section 6: Confirm & Submit Report */}
              {submitError && <div className="form-error" style={{ marginBottom: 0 }}>{submitError}</div>}

              <button type="submit" className="btn btn-aqua btn-sm" disabled={submittingReport || !transcript.trim()}>
                {submittingReport ? t("voiceReport.submitting") : `6. ${t("voiceReport.submitConfirm")}`}
              </button>
            </form>
          )
        ) : (
          /* Ask AI Tab */
          <>
            <div style={{ fontSize: "0.71rem", color: "#5E3F99", flexShrink: 0 }}>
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
                      <strong style={{ fontSize: "0.7rem", color: "#5E3F99" }}>
                        {m.role === "user" ? "You" : "VRISHABHA AI"}
                      </strong>
                      {m.role === "assistant" && (
                        <div style={{ display: "flex", gap: 2 }}>
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            style={{ padding: "1px 5px" }}
                            onClick={() => speakText(m.text, m.language)}
                            aria-label={t("voiceReport.replayVoice")}
                            title={t("voiceReport.replayVoice")}
                          >
                            <Volume2 size={12} />
                          </button>
                          {isSpeaking && (
                            <button
                              type="button"
                              className="btn btn-ghost btn-sm"
                              style={{ padding: "1px 5px" }}
                              onClick={stopSpeaking}
                              aria-label={t("ai.stopSpeaking")}
                              title={t("ai.stopSpeaking")}
                            >
                              <Square size={11} />
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                    <div style={{ fontSize: "0.79rem", whiteSpace: "pre-wrap" }}>{m.text}</div>
                  </div>
                ))
              )}
              {sendingQuery && (
                <div className="activity-item ai-bubble-bot" style={{ fontSize: "0.76rem", color: "#5E3F99", display: "flex", alignItems: "center", gap: 6 }}>
                  <Loader2 size={13} /> {t("ai.sending")}
                </div>
              )}
              <div ref={chatEndRef} />
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendAskQuery(askInput);
              }}
              style={{ display: "flex", alignItems: "flex-end", gap: 6, marginTop: 6 }}
            >
              <textarea
                ref={askTextareaRef}
                rows={2}
                className="input-control"
                style={{ padding: "8px 10px", fontSize: "0.8rem", resize: "vertical", minHeight: 54, flex: 1 }}
                placeholder={t("ai.placeholder")}
                value={askInput}
                onChange={(e) => setAskInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    if (askInput.trim() && !sendingQuery) {
                      sendAskQuery(askInput);
                    }
                  }
                }}
              />
              <button
                type="submit"
                className="btn btn-aqua btn-sm"
                style={{ height: 42, padding: "0 12px" }}
                disabled={sendingQuery || !askInput.trim()}
                aria-label={t("ai.send")}
              >
                {sendingQuery ? <Loader2 size={14} /> : <Send size={14} />}
              </button>
            </form>
          </>
        )}
      </div>

      {/* Bottom 5-Language Quick Pills */}
      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 8, paddingTop: 6, borderTop: "1px solid #DDD3F8" }}>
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
