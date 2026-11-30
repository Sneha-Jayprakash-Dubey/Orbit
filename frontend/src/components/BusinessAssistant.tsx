import { useEffect, useRef, useState } from "react";
import { api } from "../services/apiClient";
import { formatRupees } from "../utils/exactDecimal";
import { getRecognitionConstructor, type RecognitionLike } from "../services/voiceService";

type Answer = {
  status?: string;
  answer?: { total_paise?: number; record_count?: number; metric?: string } | null;
  date_range?: { from: string; to: string };
  methodology?: string;
  records?: Array<{ id: string; type: string; business_date: string; amount_paise: number;
    outstanding_paise?: number; party_name?: string | null }>;
  clarification?: string;
};

const suggestions = {
  en: ["How much did I sell this month?", "How much did I spend today?",
    "Show all purchases from last month", "How much money did I receive today?"],
  hi: ["इस महीने मैंने कितनी बिक्री की?", "आज मैंने कितना खर्च किया?",
    "पिछले महीने की सभी खरीद दिखाएँ", "आज मुझे कितना पैसा मिला?"],
  gu: ["આ મહિને મારું વેચાણ કેટલું થયું?", "આજે મેં કેટલો ખર્ચ કર્યો?",
    "ગયા મહિનાની બધી ખરીદી બતાવો", "આજે મને કેટલા પૈસા મળ્યા?"],
} as const;
const copy = {
  en: { intro: "Ask about saved transactions. Answers include the date range and source records.", question: "Your question", placeholder: "How much did I sell this month?", ask: "Ask ORBIT", busy: "Checking records…", records: "saved records", sources: "Supporting records", none: "No matching saved records.", open: "Open transaction history", date: "Date range", outstanding: "outstanding" },
  hi: { intro: "सहेजे गए लेन-देन के बारे में पूछें। जवाब में तारीख़ और स्रोत रिकॉर्ड शामिल हैं।", question: "आपका सवाल", placeholder: "इस महीने मेरी बिक्री कितनी हुई?", ask: "ORBIT से पूछें", busy: "रिकॉर्ड जाँच रहे हैं…", records: "सहेजे गए रिकॉर्ड", sources: "सहायक रिकॉर्ड", none: "कोई मिलता-जुलता रिकॉर्ड नहीं मिला।", open: "लेन-देन इतिहास खोलें", date: "तारीख़ सीमा", outstanding: "बकाया" },
  gu: { intro: "સાચવેલા વ્યવહારો વિશે પૂછો. જવાબમાં તારીખ અને આધારરૂપ રેકોર્ડ સામેલ છે.", question: "તમારો પ્રશ્ન", placeholder: "આ મહિને મારું વેચાણ કેટલું થયું?", ask: "ORBIT ને પૂછો", busy: "રેકોર્ડ તપાસી રહ્યા છીએ…", records: "સાચવેલા રેકોર્ડ", sources: "આધારરૂપ રેકોર્ડ", none: "મેળ ખાતો રેકોર્ડ મળ્યો નથી.", open: "વ્યવહાર ઇતિહાસ ખોલો", date: "તારીખની મર્યાદા", outstanding: "બાકી" },
} as const;
const typeLabels: Record<string, Record<string, string>> = {
  SALE: { hi: "बिक्री", gu: "વેચાણ" }, PURCHASE: { hi: "खरीद", gu: "ખરીદી" },
  EXPENSE: { hi: "खर्च", gu: "ખર્ચ" }, CUSTOMER_RECEIPT: { hi: "ग्राहक से प्राप्ति", gu: "ગ્રાહક પાસેથી મળેલ" },
  SUPPLIER_PAYMENT: { hi: "आपूर्तिकर्ता को भुगतान", gu: "પુરવઠાકર્તાને ચુકવણી" },
};

interface Props { language?: string; recognitionLanguage?: string; onOpenHistory?: () => void; }

export default function BusinessAssistant({ language = "en", recognitionLanguage, onOpenHistory }: Props) {
  const lang = language === "hi" || language === "gu" ? language : "en";
  const labels = copy[lang];
  const exampleQuestions = suggestions[lang];
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [listening, setListening] = useState(false);
  const recognition = useRef<RecognitionLike | null>(null);
  const microphoneLocale = ({ en: "en-IN", hi: "hi-IN", gu: "gu-IN" } as const)[
    recognitionLanguage === "hi" || recognitionLanguage === "gu" ? recognitionLanguage : "en"
  ];
  const microphoneLabels = {
    en: { start: "Ask by voice", stop: "Stop listening", unsupported: "Voice input is not available in this browser. You can type your question.", failed: "Could not use the microphone. Check permission or type your question." },
    hi: { start: "बोलकर पूछें", stop: "सुनना बंद करें", unsupported: "इस ब्राउज़र में आवाज़ से पूछना उपलब्ध नहीं है। सवाल लिखें।", failed: "माइक्रोफ़ोन नहीं चल पाया। अनुमति जाँचें या सवाल लिखें।" },
    gu: { start: "બોલીને પૂછો", stop: "સાંભળવાનું બંધ કરો", unsupported: "આ બ્રાઉઝરમાં અવાજથી પૂછવું ઉપલબ્ધ નથી. પ્રશ્ન લખો.", failed: "માઇક્રોફોન ચાલુ થઈ શક્યો નથી. પરવાનગી તપાસો અથવા પ્રશ્ન લખો." },
  }[lang];
  useEffect(() => () => { recognition.current?.abort?.(); }, []);
  function toggleListening() {
    if (listening) {
      recognition.current?.stop();
      recognition.current = null;
      setListening(false);
      return;
    }
    const Recognition = getRecognitionConstructor();
    if (!Recognition) { setError(microphoneLabels.unsupported); return; }
    const instance = new Recognition();
    instance.lang = microphoneLocale;
    instance.interimResults = false;
    instance.onresult = (event) => {
      const transcript = Array.from(event.results).map((result) => result[0]?.transcript ?? "").join(" ").trim();
      if (transcript) { setQuestion(transcript); setError(""); }
    };
    instance.onerror = (event) => {
      recognition.current = null;
      setListening(false);
      setError(event.error === "not-allowed" || event.error === "service-not-allowed"
        ? microphoneLabels.failed : microphoneLabels.failed);
    };
    instance.onend = () => { recognition.current = null; setListening(false); };
    recognition.current = instance;
    setError("");
    try { instance.start(); setListening(true); }
    catch { recognition.current = null; setListening(false); setError(microphoneLabels.failed); }
  }
  async function ask(value = question) {
    setQuestion(value); setBusy(true); setError("");
    try { setAnswer(await api.askBusiness(value) as Answer); }
    catch (cause) { setAnswer(null); setError(cause instanceof Error ? cause.message : "Could not answer from saved records."); }
    finally { setBusy(false); }
  }
  return <section className="page-card business-assistant">
    <div className="surface-heading"><div><p className="eyebrow">READ-ONLY BUSINESS QUESTIONS</p><h2>Business Assistant</h2><p>{labels.intro}</p></div></div>
    <form className="assistant-question" onSubmit={(event) => { event.preventDefault(); void ask(); }}>
      <label htmlFor="business-question">{labels.question}</label>
      <textarea id="business-question" value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={500} placeholder={labels.placeholder} />
      <button type="button" className="button secondary assistant-mic" onClick={toggleListening} disabled={busy} aria-pressed={listening}>
        <span aria-hidden="true">🎙️</span> {listening ? microphoneLabels.stop : microphoneLabels.start}
      </button>
      <button className="button primary" disabled={busy || !question.trim()}>{busy ? labels.busy : labels.ask}</button>
    </form>
    <div className="assistant-suggestions" aria-label="Suggested questions">{exampleQuestions.map((item) =>
      <button key={item} className="button secondary" disabled={busy} onClick={() => void ask(item)}>{item}</button>)}</div>
    {error && <p role="alert" className="error-banner">{error}</p>}
    {answer && <div className="assistant-answer" aria-live="polite">
      {answer.status === "NEEDS_CLARIFICATION" ? <p>{answer.clarification}</p> : <>
        <h3>{answer.answer?.total_paise == null ? "No total available" : formatRupees(answer.answer.total_paise)}</h3>
        <p>{answer.answer?.record_count ?? 0} {labels.records} · {labels.date}: {answer.date_range?.from} to {answer.date_range?.to}</p>
        {answer.methodology && <small>{answer.methodology}</small>}
        <h4>{labels.sources}</h4>
        {(answer.records ?? []).length ? <ul>{answer.records?.map((record) => <li key={record.id}>
          {record.business_date} · {record.party_name ? `${record.party_name} · ` : ""}
          {typeLabels[record.type]?.[lang] ?? record.type.replaceAll("_", " ")} · {formatRupees(record.amount_paise)}
          {record.outstanding_paise != null ? ` · ${labels.outstanding} ${formatRupees(record.outstanding_paise)}` : ""} · {record.id.slice(0, 8)}
        </li>)}</ul> : <p>{labels.none}</p>}
        {onOpenHistory && <button type="button" className="button secondary" onClick={onOpenHistory}>{labels.open}</button>}
      </>}
    </div>}
  </section>;
}
