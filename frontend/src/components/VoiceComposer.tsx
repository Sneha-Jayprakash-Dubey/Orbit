import { useEffect, useRef, useState } from "react";
import {
  getRecognitionConstructor,
  cancelSpeechOutput,
  speakAfterVoiceDiscovery,
  type RecognitionLike,
} from "../services/voiceService";
import { voiceLanguages, voiceText, voiceUiText } from "../services/voiceCopy";

interface Props {
  busy: boolean;
  compact?: boolean;
  initialLanguage?: string;
  onLanguageChange?: (language: string) => Promise<void> | void;
  onSubmit: (transcript: string, language: string, locale: string, originalTranscript: string) => Promise<"READY" | "CLARIFICATION" | "FAILED" | "UNRECOGNIZED" | "SAVED">;
}

const recognitionLocales = voiceLanguages.map((item) => ({ label: item.nativeName, value: item.code, recognitionLocale: item.locale }));

const examples: Record<"en" | "hi" | "gu", Array<{ intent: string; command: string }>> = {
  en: [
    { intent: "Money came in", command: "We received 1000 rupees from Asha Stores today" },
    { intent: "Money paid out", command: "Paid 500 rupees to North Supply today" },
    { intent: "Goods sold", command: "Sold one kg of kaju katli for 1250 rupees today" },
    { intent: "Goods bought", command: "Bought goods worth 1250 rupees from North Supply today" },
    { intent: "Shop expense", command: "Spent 350 rupees on electricity today" },
  ],
  hi: [
    { intent: "\u092a\u0948\u0938\u0947 \u0906\u090f", command: "\u0906\u091c \u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930\u094d\u0938 \u0938\u0947 \u090f\u0915 \u0939\u091c\u093e\u0930 \u0930\u0941\u092a\u092f\u0947 \u092e\u093f\u0932\u0947" },
    { intent: "\u092a\u0948\u0938\u0947 \u0926\u093f\u090f", command: "\u0906\u091c \u0928\u094b\u091f \u0938\u092a\u094d\u0932\u093e\u0908 \u0915\u094b \u092a\u093e\u0901\u091a \u0938\u094c \u0930\u0941\u092a\u092f\u0947 \u0926\u093f\u090f" },
    { intent: "\u0938\u093e\u092e\u093e\u0928 \u092c\u0947\u091a\u093e", command: "\u0906\u091c \u090f\u0915 \u0915\u093f\u0932\u094b \u0915\u093e\u091c\u0942 \u0915\u0924\u0932\u0940 \u092c\u093e\u0930\u0939 \u0938\u094c \u092a\u091a\u093e\u0938 \u0930\u0941\u092a\u092f\u0947 \u092e\u0947\u0902 \u092c\u0947\u091a\u0940" },
    { intent: "\u0938\u093e\u092e\u093e\u0928 \u0916\u0930\u0940\u0926\u093e", command: "\u0906\u091c \u0928\u094b\u091f \u0938\u092a\u094d\u0932\u093e\u0908 \u0938\u0947 \u092c\u093e\u0930\u0939 \u0938\u094c \u092a\u091a\u093e\u0938 \u0930\u0941\u092a\u092f\u0947 \u0915\u093e \u0938\u093e\u092e\u093e\u0928 \u0916\u0930\u0940\u0926\u093e" },
    { intent: "\u0926\u0941\u0915\u093e\u0928 \u0915\u093e \u0916\u0930\u094d\u091a", command: "\u0906\u091c \u092c\u093f\u091c\u0932\u0940 \u092a\u0930 \u0924\u0940\u0928 \u0938\u094c \u092a\u091a\u093e\u0938 \u0930\u0941\u092a\u092f\u0947 \u0916\u0930\u094d\u091a \u0915\u093f\u090f" },
  ],
  gu: [
    { intent: "\u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0ab5\u0acd\u0aaf\u0abe", command: "\u0a86\u0a9c\u0ac7 \u0a86\u0ab6\u0abe \u0ab8\u0acd\u0a9f\u0acb\u0ab0\u0acd\u0ab8 \u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0 \u0a8f\u0a95 \u0ab9\u0a9c\u0abe\u0ab0 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe \u0aae\u0ab3\u0acd\u0aaf\u0abe" },
    { intent: "\u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0aaa\u0acd\u0aaf\u0abe", command: "\u0a86\u0a9c\u0ac7 \u0aa8\u0acb\u0a9f \u0ab8\u0aaa\u0acd\u0ab2\u0abe\u0a88\u0aa8\u0ac7 \u0aaa\u0abe\u0a82\u0a9a\u0ab8\u0acb \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe \u0a86\u0aaa\u0acd\u0aaf\u0abe" },
    { intent: "\u0ab8\u0abe\u0aae\u0abe\u0aa8 \u0ab5\u0ac7\u0a9a\u0acd\u0aaf\u0acb", command: "\u0a86\u0a9c\u0ac7 \u0a8f\u0a95 \u0a95\u0abf\u0ab2\u0acb \u0a95\u0abe\u0a9c\u0ac1 \u0a95\u0aa4\u0ab0\u0ac0 \u0aac\u0abe\u0ab0\u0ab8\u0acb \u0aaa\u0a9a\u0abe\u0ab8 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe\u0aae\u0abe\u0a82 \u0ab5\u0ac7\u0a9a\u0abe\u0a88 \u0a97\u0a88" },
    { intent: "\u0ab8\u0abe\u0aae\u0abe\u0aa8 \u0a96\u0ab0\u0ac0\u0aa6\u0acd\u0aaf\u0acb", command: "\u0a86\u0a9c\u0ac7 \u0aa8\u0acb\u0a9f \u0ab8\u0aaa\u0acd\u0ab2\u0abe\u0a88 \u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0 \u0aac\u0abe\u0ab0\u0ab8\u0acb \u0aaa\u0a9a\u0abe\u0ab8 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe\u0aa8\u0acb \u0aae\u0abe\u0ab2 \u0a96\u0ab0\u0ac0\u0aa6\u0acd\u0aaf\u0acb" },
    { intent: "\u0aa6\u0ac1\u0a95\u0abe\u0aa8\u0aa8\u0acb \u0a96\u0ab0\u0acd\u0a9a", command: "\u0a86\u0a9c\u0ac7 \u0ab5\u0ac0\u0a9c\u0ab3\u0ac0 \u0aae\u0abe\u0a9f\u0ac7 \u0aa4\u0acd\u0ab0\u0aa3\u0ab8\u0acb \u0aaa\u0a9a\u0abe\u0ab8 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe \u0a96\u0ab0\u0acd\u0a9a\u0acd\u0aaf\u0abe" },
  ],
};

export default function VoiceComposer({ busy, compact = false, initialLanguage = "en", onLanguageChange, onSubmit }: Props) {
  const [transcript, setTranscript] = useState("");
  const [recognizedTranscript, setRecognizedTranscript] = useState("");
  const [transcriptSource, setTranscriptSource] = useState<{ language: string; locale: string } | null>(null);
  const [recognitionAttempted, setRecognitionAttempted] = useState(false);
  const [status, setStatus] = useState(voiceText(initialLanguage, "instructions"));
  const [partialTranscript, setPartialTranscript] = useState("");
  const [listening, setListening] = useState(false);
  const [recognition, setRecognition] = useState<RecognitionLike | null>(null);
  const [language, setLanguage] = useState(initialLanguage);
  const previousInitialLanguage = useRef(initialLanguage);
  const processingTranscript = useRef(false);
  const recognitionCancelled = useRef(false);
  const recognitionSession = useRef(0);

  async function announce(text: string, locale: string) {
    const result = await speakAfterVoiceDiscovery(text, locale);
    if (result === "unavailable") {
      setStatus((current) => current.includes(voiceText(language, "voiceUnavailable"))
        ? current
        : `${current} ${voiceText(language, "voiceUnavailable")}`.trim());
    }
    return result;
  }

  useEffect(() => {
    if (previousInitialLanguage.current === initialLanguage) return;
    previousInitialLanguage.current = initialLanguage;
    setLanguage(initialLanguage);
    recognitionSession.current += 1;
    recognitionCancelled.current = true;
    recognition?.abort?.();
    cancelSpeechOutput();
    setRecognition(null);
    setListening(false);
    setPartialTranscript("");
    // A preference change starts a new recognition session but must not relabel
    // or erase text captured under the previous recognition locale.
    setStatus(voiceText(initialLanguage, "instructions"));
    recognitionCancelled.current = false;
  }, [initialLanguage]);

  useEffect(() => {
    const handleSpeechUnavailable = (event: Event) => {
      const custom = event as CustomEvent<string>;
      const message = voiceText(custom.detail || language, "voiceUnavailable");
      setStatus((current) => current.includes(message) ? current : `${current} ${message}`.trim());
    };
    window.addEventListener("orbit-voice-unavailable", handleSpeechUnavailable);
    return () => window.removeEventListener("orbit-voice-unavailable", handleSpeechUnavailable);
  }, [language]);

  useEffect(() => {
    const welcome = voiceText(language, "welcome");
    const locale = recognitionLocales.find((item) => item.value === language)?.recognitionLocale;
    if (welcome && locale) announce(welcome, locale);
  }, [language]);

  async function processTranscript(text: string, original = text, sourceLanguage = language, sourceLocale?: string) {
    if (!text.trim()) {
      setRecognitionAttempted(true);
      setStatus(voiceText(language, "noSpeech"));
      return;
    }
    if (processingTranscript.current) return;
    if (!recognizedTranscript && original.trim()) setRecognizedTranscript(original.trim());
    processingTranscript.current = true;
    setStatus(voiceText(language, "processing"));
    try {
      const option = recognitionLocales.find((item) => item.value === sourceLanguage);
      if (!option) { setStatus(voiceText(language, "unavailable")); return; }
      const submitLocale = sourceLocale ?? option.recognitionLocale;
      const outcome = await onSubmit(text.trim(), sourceLanguage, submitLocale, original.trim());
      if (outcome === "SAVED") {
        setStatus(voiceText(language, "saved"));
        setTranscript("");
        setRecognizedTranscript("");
        setTranscriptSource(null);
        setRecognitionAttempted(false);
      }
      else if (outcome === "READY") setStatus(voiceText(language, "ready"));
      else if (outcome === "CLARIFICATION") setStatus(voiceText(language, "clarification"));
      else if (outcome === "UNRECOGNIZED") setStatus(voiceText(sourceLanguage, "interpretationFailed"));
      else setStatus(voiceText(language, "unsupported"));
    } catch (error) {
      setStatus(error instanceof Error ? error.message : voiceText(language, "retry"));
    } finally {
      processingTranscript.current = false;
    }
  }
  function startListening() {
    if (listening) {
      stopListening();
      return;
    }
    const Constructor = getRecognitionConstructor();
    if (!Constructor) {
      setStatus(voiceText(language, "unavailable"));
      return;
    }
    const instance = new Constructor();
    const selectedLocale = recognitionLocales.find((option) => option.value === language)?.recognitionLocale;
    if (!selectedLocale) {
      setStatus(voiceText(language, "unavailable"));
      return;
    }
    instance.lang = selectedLocale;
    setTranscript("");
    setRecognizedTranscript("");
    setTranscriptSource({ language, locale: selectedLocale });
    setRecognitionAttempted(true);
    setPartialTranscript("");
    instance.interimResults = true;
    let heardFinal = false;
    let submittedFinal = false;
    let finalTranscript = "";
    let latestInterim = "";
    const sessionId = ++recognitionSession.current;
    recognitionCancelled.current = false;
    // Clear current playback and any speech waiting for voiceschanged before
    // opening the microphone, so ORBIT cannot hear its own prompts.
    cancelSpeechOutput();
    instance.onresult = (event) => {
      if (recognitionSession.current !== sessionId || recognitionCancelled.current) return;
      let finalText = "";
      let interimText = "";
      Array.from(event.results).forEach((result) => {
        const phrase = result[0]?.transcript ?? "";
        if (result.isFinal) finalText += phrase;
        else interimText += phrase;
      });
      latestInterim = interimText;
      setPartialTranscript(interimText);
      if (finalText.trim()) {
        heardFinal = true;
        finalTranscript = finalText;
        setRecognizedTranscript(finalText.trim());
        setTranscript(finalText.trim());
        setTranscriptSource({ language, locale: selectedLocale });
        setStatus(voiceText(language, "processing"));
      }
    };
    instance.onerror = (event) => {
      if (recognitionSession.current !== sessionId || recognitionCancelled.current) return;
      setListening(false);
      if (event.error === "aborted") return;
      const message = event.error === "not-allowed" || event.error === "service-not-allowed"
        ? voiceText(language, "permission")
        : event.error === "network" ? voiceText(language, "network")
          : event.error === "language-not-supported" ? voiceText(language, "unavailable")
            : voiceText(language, "retry");
      setStatus(message);
      announce(message, selectedLocale);
    };
    instance.onend = () => {
      if (recognitionSession.current !== sessionId) return;
      setListening(false);
      setRecognition(null);
      if (recognitionCancelled.current) {
        recognitionCancelled.current = false;
        setPartialTranscript("");
        return;
      }
      if (heardFinal && !submittedFinal) {
        submittedFinal = true;
        void processTranscript(finalTranscript.trim(), finalTranscript.trim(), language, selectedLocale);
        return;
      }
      if (!heardFinal) {
        const partial = latestInterim.trim();
        if (partial) {
          setRecognizedTranscript(partial);
          setTranscript(partial);
          setTranscriptSource({ language, locale: selectedLocale });
          setStatus(voiceText(language, "partialSpeech"));
        } else {
          setPartialTranscript("");
          setStatus(voiceText(language, "noSpeech"));
        }
      }
    };
    setRecognition(instance);
    try {
      instance.start();
      setListening(true);
      setStatus(voiceText(language, "listening"));
    } catch {
      setListening(false);
      const message = voiceText(language, "permission");
      setStatus(message);
      announce(message, selectedLocale);
    }
  }

  function stopListening() {
    recognitionCancelled.current = true;
    recognitionSession.current += 1;
    recognition?.stop();
    setListening(false);
    setPartialTranscript("");
    setStatus(voiceText(language, "cancelListening"));
  }

  function cancelListening() {
    recognitionCancelled.current = true;
    recognitionSession.current += 1;
    if (recognition?.abort) recognition.abort();
    else recognition?.stop();
    setListening(false);
    setStatus(voiceText(language, "cancelListening"));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!transcript.trim()) {
      setStatus(voiceText(language, "instructions"));
      return;
    }
    const source = transcriptSource ?? {
      language,
      locale: recognitionLocales.find((item) => item.value === language)?.recognitionLocale ?? "en-IN",
    };
    await processTranscript(transcript.trim(), recognizedTranscript || transcript.trim(), source.language, source.locale);
  }
  return (
    <section className={`composer card ${compact ? "compact" : "composer-hero"}`} aria-labelledby="composer-title">
      <div className="composer-heading">
        <div>
          <p className="eyebrow">{compact ? "UNIVERSAL ENTRY" : "ONE MIC · FIVE WAYS TO KEEP YOUR BOOKS CURRENT"}</p>
          <h2 id="composer-title">{compact ? "Say it or type it" : "What happened in your business?"}</h2>
          {!compact && <p className="composer-intro">Tell ORBIT once. Review every detail before anything is saved.</p>}
        </div>
        <span className="composer-scope">{compact ? "Voice or text" : "Sale · Purchase · Expense · Payments"}</span>
      </div>
      <form onSubmit={submit}>
        <div className="composer-body">
          <div className="voice-action">
            <button
              type="button"
              data-testid="voice-mic-control" className={`mic-control ${listening ? "is-listening" : ""}`}
              onClick={startListening}
              aria-label={listening ? voiceUiText(language, "stop") : voiceUiText(language, "start")}
              aria-pressed={listening}
              disabled={busy}
            >
              <span className="mic-rings" aria-hidden="true" />
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <rect x="9" y="3" width="6" height="12" rx="3" />
                <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3m-4 0h8" />
              </svg>
            </button>
            <strong className="voice-action-title">{listening ? voiceText(language, "listening") : voiceText(language, "instructions")}</strong>
            <span className="voice-action-hint">{listening ? "●" : "🎙️"}</span>
            <label className="speech-language" htmlFor="speech-language">{voiceUiText(language, "language")}
              <select id="speech-language" data-testid="speech-language" value={language} disabled={listening || busy}
                onChange={(event) => {
                  const nextLanguage = event.target.value;
                  recognitionCancelled.current = true;
                  recognitionSession.current += 1;
                  recognition?.abort?.();
                  cancelSpeechOutput();
                  setRecognition(null);
                  setListening(false);
                  setPartialTranscript("");
                  setLanguage(nextLanguage);
                  recognitionCancelled.current = false;
                  void Promise.resolve(onLanguageChange?.(nextLanguage)).then(() => {
                    if (onLanguageChange) {
                      const welcome = voiceText(nextLanguage, "welcome");
                      setStatus(welcome);
                      const nextLocale = recognitionLocales.find((item) => item.value === nextLanguage)?.recognitionLocale;
                      if (nextLocale) announce(welcome, nextLocale);
                    }
                  }).catch((error: unknown) => {
                    setStatus(error instanceof Error ? error.message : "Could not save the language preference.");
                  });
                }}>
                {recognitionLocales.map((option) => (
                  <option key={option.label} value={option.value}>{option.label}</option>
                ))}
              </select>
            </label>
            <button type="button" className="button secondary" onClick={() => {
              const option = recognitionLocales.find((item) => item.value === language);
              if (option) void announce(voiceText(language, "instructions"), option.recognitionLocale);
            }} aria-label={`Retry ${voiceLanguages.find((item) => item.code === language)?.englishName ?? "selected language"} spoken guidance`} title="Retry spoken guidance">🔊 {recognitionLocales.find((item) => item.value === language)?.label}</button>
            {listening && <button type="button" data-testid="voice-cancel-recognition" className="button secondary cancel-listening"
              onClick={cancelListening}>{voiceUiText(language, "stop")}</button>}
          </div>
          <div className="typed-entry">
            <label htmlFor="transcript">{voiceUiText(language, "type")}</label>
            <textarea
              id="transcript" data-testid="voice-command-input"
              value={transcript}
              onChange={(event) => {
                setTranscript(event.target.value);
                if (!transcriptSource) {
                  const current = recognitionLocales.find((item) => item.value === language);
                  if (current) setTranscriptSource({ language, locale: current.recognitionLocale });
                }
              }}
              placeholder="e.g. sold ₹1250 to Asha Stores on today"
              rows={compact ? 2 : 3}
              aria-describedby="composer-status composer-hint"
            />
            {partialTranscript && listening && <p className="hint" aria-live="polite">{partialTranscript}</p>}
            {(recognizedTranscript || recognitionAttempted) && (
              <div className="original-transcript" aria-label={voiceUiText(language, "original")}>
                <strong>{voiceUiText(language, "original")} {transcriptSource?.locale && `(${transcriptSource.locale})`}</strong>
                <p data-testid="original-transcript">{recognizedTranscript || voiceText(language, "noSpeech")}</p>
              </div>
            )}
            <button type="submit" data-testid="voice-review-command" className="button primary interpret-button" disabled={busy || !transcript.trim()}>
              {busy ? voiceUiText(language, "working") : voiceUiText(language, "review")}
              <span aria-hidden="true">→</span>
            </button>
          </div>
        </div>
        <p id="composer-status" className="status-message" role="status" aria-live="polite">{status}</p>
      </form>
      <div className="composer-foot">
        <p id="composer-hint" className="hint">The language picker configures browser recognition; accuracy depends on your browser and speech provider. ORBIT normalizes bounded command patterns in Gujarati, Hindi, and Indian English. This does not verify microphone accuracy. Review the original transcript. Browser recognition may use its network service; ORBIT receives transcript text only. Nothing is saved until you confirm.</p>
        {compact ? (
          <details className="command-examples">
            <summary>See example commands</summary>
            <div className="example-list">
              {examples[(language as "en" | "hi" | "gu")]?.map((example) => (
                <button
                  type="button"
                  className="example-chip"
                  key={example.command}
                  onClick={() => setTranscript(example.command)}
                >
                  <span>{example.intent}</span>{example.command}
                </button>
              ))}
            </div>
          </details>
        ) : (
          <div className="command-examples">
            <span className="examples-label">TRY AN EXAMPLE</span>
            <div className="example-list">
              {examples[(language as "en" | "hi" | "gu")]?.map((example) => (
                <button
                  type="button"
                  className="example-chip"
                  key={example.command}
                  onClick={() => setTranscript(example.command)}
                >
                  <span>{example.intent}</span>{example.command}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
