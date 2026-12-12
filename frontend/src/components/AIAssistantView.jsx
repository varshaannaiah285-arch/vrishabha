import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Bot, Mic, MicOff, Send, Trash2, Volume2, VolumeX, X } from "lucide-react";
import { SUPPORTED_LANGS } from "../i18n";
import { dashboardApi } from "../services/api";

export default function AIAssistantView({
  contextData = {},
  isDocked = true,
  isOpenMobile = false,
  onCloseMobile = null,
}) {
  const { t, i18n } = useTranslation();
  const [assistantLang, setAssistantLang] = useState(i18n.language || "en");
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);
  const [recording, setRecording] = useState(false);
  const [voiceNote, setVoiceNote] = useState("");
  const [pendingTranscript, setPendingTranscript] = useState(false);

  const recognitionRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const chatEndRef = useRef(null);

  useEffect(() => {
    setAssistantLang(i18n.language || "en");
  }, [i18n.language]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch {}
      }
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    };
  }, []);

  const currentLangMeta = SUPPORTED_LANGS.find((l) => l.code === assistantLang) || SUPPORTED_LANGS[0];
  const quickPrompts = t("ai.prompts", { returnObjects: true }) || [];

  function speakText(text, langCode) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    const meta = SUPPORTED_LANGS.find((l) => l.code === langCode) || SUPPORTED_LANGS[0];
    utter.lang = meta.locale;
    const voices = window.speechSynthesis.getVoices();
    const match = voices.find((v) => v.lang.toLowerCase().startsWith(langCode));
    if (match) utter.voice = match;
    window.speechSynthesis.speak(utter);
  }

  async function sendQuery(questionText) {
    const q = questionText.trim();
    if (!q) return;
    setMessages((prev) => [...prev, { role: "user", text: q, language: assistantLang }]);
    setInput("");
    setPendingTranscript(false);
    setSending(true);
    try {
      const res = await dashboardApi.queryAssistant({
        message: q,
        language: assistantLang,
        drain_id: contextData.selectedDrainId || undefined,
        report_id: contextData.selectedReportId || undefined,
        alert_id: contextData.selectedAlertId || undefined,
        current_view: contextData.currentView || undefined,
        active_scenario: contextData.activeScenario || undefined,
      });

      if (res.language && res.language !== assistantLang) {
        setAssistantLang(res.language);
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.reply,
          language: res.language,
        },
      ]);
      if (autoSpeak) {
        speakText(res.reply, res.language);
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: "assistant", text: err.message, language: assistantLang }]);
    } finally {
      setSending(false);
    }
  }

  async function startVoiceRecording() {
    setVoiceNote("");
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (SpeechRec) {
      try {
        if (navigator.mediaDevices?.getUserMedia) {
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          stream.getTracks().forEach((tr) => tr.stop());
        }
        const rec = new SpeechRec();
        rec.lang = currentLangMeta.locale;
        rec.interimResults = true;
        rec.continuous = false;

        rec.onresult = (event) => {
          const transcript = Array.from(event.results)
            .map((r) => r[0].transcript)
            .join(" ");
          setInput(transcript);
          setPendingTranscript(true);
          if (event.results[event.results.length - 1].isFinal) {
            setRecording(false);
            setVoiceNote(t("ai.editHint"));
          }
        };
        rec.onerror = (ev) => {
          setRecording(false);
          setVoiceNote(`Speech API unavailable (${ev.error}).`);
        };
        rec.onend = () => setRecording(false);

        recognitionRef.current = rec;
        rec.start();
        setRecording(true);
        setVoiceNote(`${t("ai.listening")} (${currentLangMeta.label})`);
        return;
      } catch (err) {
        setRecording(false);
        setVoiceNote(err.message);
        return;
      }
    }

    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceNote("Microphone not supported in this browser.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      mr.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        const fd = new FormData();
        fd.append("language", assistantLang);
        fd.append("audio", blob, "query.webm");
        try {
          const tr = await dashboardApi.transcribeAudio(fd);
          if (tr.available && tr.transcript) {
            setInput(tr.transcript);
            setPendingTranscript(true);
            setVoiceNote(t("ai.editHint"));
          } else {
            setVoiceNote(tr.message || "Speech-to-text unavailable.");
          }
        } catch (err) {
          setVoiceNote(err.message);
        }
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setRecording(true);
      setVoiceNote(`${t("ai.listening")} (${currentLangMeta.label})`);
    } catch (err) {
      setVoiceNote(err.message);
    }
  }

  function stopVoiceRecording() {
    if (recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch {}
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    setRecording(false);
  }

  const contextTags = [];
  if (contextData.selectedDrainId) contextTags.push(contextData.selectedDrainId);
  if (contextData.activeScenario) contextTags.push(t("nav.scenarioSimulation"));
  if (contextData.selectedReportId) contextTags.push(`#${contextData.selectedReportId}`);

  return (
    <aside className={`ai-dock ${isOpenMobile ? "open" : ""}`} aria-label={t("ai.heading")}>
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <div className="icon-box" style={{ width: 32, height: 32, marginBottom: 0 }}>
            <Bot size={17} />
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: "0.95rem" }}>{t("ai.heading")}</div>
            <div style={{ fontSize: "0.7rem", color: "var(--muted)" }}>{t("ai.sub")}</div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
          <select
            className="input-control"
            aria-label="Assistant Language"
            style={{ width: "auto", padding: "4px 7px", fontSize: "0.75rem" }}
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

      {/* Active Context & Controls Bar */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, marginBottom: 8, fontSize: "0.72rem" }}>
        <div style={{ color: "var(--aqua)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {t("ai.contextLabel")}: {contextTags.length ? contextTags.join(" • ") : t(`nav.${contextData.currentView || "overview"}`)}
        </div>
        <div style={{ display: "flex", gap: 4 }}>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            style={{ padding: "3px 6px", fontSize: "0.72rem" }}
            onClick={() => setAutoSpeak((v) => !v)}
            title={t("ai.autoSpeak")}
          >
            {autoSpeak ? <Volume2 size={13} color="#18D6D0" /> : <VolumeX size={13} />}
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            style={{ padding: "3px 6px", fontSize: "0.72rem" }}
            onClick={() => setMessages([])}
            title={t("ai.clear")}
          >
            <Trash2 size={13} />
          </button>
        </div>
      </div>

      {/* Conversation Area */}
      <div
        style={{
          flex: 1,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: 8,
          padding: 10,
          borderRadius: 12,
          background: "rgba(6, 31, 44, 0.55)",
          border: "1px solid rgba(24, 214, 208, 0.14)",
          marginBottom: 10,
        }}
      >
        {!messages.length ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div className="activity-item" style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
              {t("ai.welcomeMsg")}
            </div>
            {Array.isArray(quickPrompts) &&
              quickPrompts.map((q) => (
                <button
                  key={q}
                  type="button"
                  className="btn btn-outline btn-sm"
                  style={{ justifyContent: "flex-start", textAlign: "left", fontSize: "0.74rem", padding: "6px 9px" }}
                  onClick={() => sendQuery(q)}
                >
                  {q}
                </button>
              ))}
          </div>
        ) : (
          messages.map((m, idx) => (
            <div
              key={idx}
              className="activity-item"
              style={{
                alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                maxWidth: "92%",
                padding: "9px 11px",
                background: m.role === "user" ? "rgba(24, 214, 208, 0.16)" : "rgba(8, 47, 59, 0.9)",
              }}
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
                    aria-label={t("ai.autoSpeak")}
                  >
                    <Volume2 size={12} />
                  </button>
                )}
              </div>
              <div style={{ fontSize: "0.81rem", whiteSpace: "pre-wrap" }}>{m.text}</div>
            </div>
          ))
        )}
        <div ref={chatEndRef} />
      </div>

      {/* Waveform + Large Glowing Mic Button (Reference Style) */}
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, marginBottom: 10 }}>
        <div className={`voice-wave ${recording ? "active" : ""}`}>
          <span /><span /><span /><span /><span />
        </div>
        <button
          type="button"
          onClick={recording ? stopVoiceRecording : startVoiceRecording}
          aria-label={recording ? t("ai.stop") : t("ai.speak")}
          style={{
            width: 52,
            height: 52,
            borderRadius: "50%",
            border: recording ? "2px solid #F87171" : "2px solid #18D6D0",
            background: recording
              ? "linear-gradient(135deg, #F87171, #DC2626)"
              : "linear-gradient(135deg, #18D6D0, #168BC4)",
            color: "#04151E",
            display: "grid",
            placeItems: "center",
            cursor: "pointer",
            boxShadow: recording ? "0 0 22px rgba(248,113,113,0.55)" : "0 0 22px rgba(24,214,208,0.4)",
          }}
        >
          {recording ? <MicOff size={22} /> : <Mic size={22} />}
        </button>
        {voiceNote && (
          <div style={{ fontSize: "0.73rem", color: pendingTranscript ? "var(--aqua)" : "var(--muted)", textAlign: "center" }}>
            {voiceNote}
          </div>
        )}
      </div>

      {/* Text Input + Send */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuery(input);
        }}
        style={{ display: "flex", gap: 6 }}
      >
        <input
          type="text"
          className="input-control"
          style={{ padding: "8px 10px", fontSize: "0.82rem" }}
          placeholder={t("ai.placeholder")}
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <button type="submit" className="btn btn-aqua btn-sm" disabled={sending || !input.trim()} aria-label={t("ai.send")}>
          <Send size={14} />
        </button>
      </form>

      {/* Bottom 5-Language Quick Pills */}
      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 8 }}>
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
